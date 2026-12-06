// W1976g (F06, part 7) - the hub's verse panel (its card, coach-verse-card) holds no text of its own (W572): the citation is the reference, the
// name and the source the route returned, the verse is the route's, and when the source cannot be reached no verse is
// shown and the panel says it keeps no copy to fall back on. Rendered against the route's own answers on a fresh store
// (QEPReligionHub.fixture.json, captured by w1079_capture.py: the route's 503 while its source cannot be reached, and its
// answer with the platform's Quran cache planted with a made-up placeholder: Latin words, a made-up surah name). The
// hub's other cards are stand-ins here, as in QEPReligionHub.test.tsx.
import { render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './QEPReligionHub.fixture.json';

vi.mock('../../components/QEPStudio', () => ({ QEPStudio: () => <p>studio stand-in</p> }));
vi.mock('../../components/qep/QEPIntelligence', () => ({ default: () => <p>intelligence stand-in</p> }));
vi.mock('../../components/QepDonorStatement', () => ({ default: () => <p>donor statement stand-in</p> }));
vi.mock('../../components/qep/ScholarReviewPanel', () => ({ default: () => <p>scholar review stand-in</p> }));

import { QEPReligionHub } from './QEPReligionHub';

type Answer = { status: number; body: any };

function serve(a: Answer) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = url === '/api/v1/qep/ayah/2/1' ? a : { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body } as unknown as Response;
  }));
}
const mount = () => render(<MemoryRouter initialEntries={['/qep']}><QEPReligionHub /></MemoryRouter>);

describe('QEPReligionHub: the verse panel holds no text of its own (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('the citation is the reference, name and source the route returned, and the panel says where the text came from', async () => {
    const V = captured.verse.body;
    serve(captured.verse);
    mount();
    await waitFor(() => expect(within(screen.getByTestId('coach-verse-card')).getAllByText(V.source).length).toBeGreaterThan(0));
    const cite = screen.getByTestId('coach-verse-card');
    expect(within(cite).getAllByText((_, el) => el?.textContent === `${V.ref} · ${V.surah_name}`).length).toBeGreaterThan(0);
    expect(screen.getByText(V.text_arabic)).toBeTruthy();
    expect(screen.getByTestId('coach-not-scored').textContent).toContain(
      `The text above was retrieved from ${V.source} at ${V.ref}: it is not stored in this page and is never generated.`);
    expect(screen.queryByTestId('coach-no-verse')).toBeNull();
  });

  it('a source that cannot be reached shows no verse, says why, and says the panel keeps no copy to fall back on', async () => {
    serve(captured.unavailable);
    mount();
    await waitFor(() => expect(screen.getByTestId('coach-no-verse').textContent).toBe(
      `No verse is shown: the sourced text could not be retrieved — Failed (HTTP 503): ${captured.unavailable.body.detail}`));
    expect(within(screen.getByTestId('coach-verse-card')).getByText('verse unavailable')).toBeTruthy();
    expect(screen.getByTestId('coach-not-scored').textContent).toContain(
      'This page keeps no copy of the Qur’an to fall back on, so when the source cannot be reached it shows no verse at all.');
    expect(screen.queryByText(captured.verse.body.text_arabic)).toBeNull();
  });
});
