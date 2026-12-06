// W1976f (F06, part 6) - the religion hub's research tools on the deterministic floor say what they withheld, rendered
// with the real hub and tools against the routes' own answers on a fresh store with no model installed
// (ReligionHub.floor.fixture.json, captured by w1976f_religion_capture.py: the schools route, and the jurisprudence
// research, the hadith study and the tafsir notes, each asked with a made-up question as the forms send them). The
// floor's note and the sections withheld are the route's words (W498); the tafsir says what it withheld (W671).
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import captured from './ReligionHub.floor.fixture.json';
import { ReligionHub } from './ReligionHub';

type Answer = { status: number; body: any; request?: Record<string, string> };
const c = captured as unknown as Record<string, Answer>;
const BY: Record<string, Answer> = {
  '/api/v1/religion/fatwa-research': c.fiqh, '/api/v1/religion/hadith-study': c.hadith, '/api/v1/religion/quran-tafsir': c.tafsir,
};

function serve() {
  const posted: string[] = [];
  vi.spyOn(axios, 'get').mockImplementation(async () => ({ status: c.schools.status, data: c.schools.body }) as never);
  vi.spyOn(axios, 'post').mockImplementation(async (url: string) => {
    posted.push(url);
    const a = BY[url];
    if (!a) throw Object.assign(new Error('not served'), { isAxiosError: true, response: { status: 404, data: { detail: `not served: ${url}` } } });
    return { status: a.status, data: a.body } as never;
  });
  vi.stubGlobal('fetch', vi.fn(async (url: string) => (
    { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) })));
  return posted;
}
const mount = (tab: string) => render(<MemoryRouter initialEntries={[`/religion?tab=${tab}`]}><AdaptiveUIProvider><ReligionHub /></AdaptiveUIProvider></MemoryRouter>);
const withheld = (r: any) => `${r.floor_note ? `${r.floor_note}` : ''}`;

describe('ReligionHub: the research tools on the floor say what they withheld (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('the jurisprudence research and the hadith study each say the floor withheld their scholarly sections', async () => {
    const posted = serve();
    const { unmount } = mount('dialogue');
    fireEvent.change(screen.getByPlaceholderText(/What are the conditions for combining prayers/), { target: { value: c.fiqh.request!.question } });
    fireEvent.click(screen.getByRole('button', { name: /Research question/ }));
    const f = c.fiqh.body;
    await waitFor(() => expect(within(screen.getByTestId('fiqh-extra')).getByText(`Withheld on the floor: ${f.sections_withheld.join(' · ')}`)).toBeTruthy());
    expect(f.floor_note).toBeTruthy();
    expect(within(screen.getByTestId('fiqh-extra')).getByText(withheld(f))).toBeTruthy();
    unmount();
    mount('hadith');
    fireEvent.change(screen.getByPlaceholderText(/Actions are but by intentions/), { target: { value: c.hadith.request!.hadith } });
    fireEvent.click(screen.getByRole('button', { name: /Study hadith/ }));
    const h = c.hadith.body;
    await waitFor(() => expect(within(screen.getByTestId('hadith-extra')).getByText(`Withheld on the floor: ${h.sections_withheld.join(' · ')}`)).toBeTruthy());
    expect(within(screen.getByTestId('hadith-extra')).getByText(withheld(h))).toBeTruthy();
    expect(posted).toEqual(['/api/v1/religion/fatwa-research', '/api/v1/religion/hadith-study']);
  });

  it('the tafsir notes say what the floor withheld, with no Arabic composed', async () => {
    serve();
    mount('tafsir');
    fireEvent.click(screen.getByRole('button', { name: /Generate tafsir/ }));
    const t = c.tafsir.body;
    await waitFor(() => expect(screen.getByTestId('tafsir-withheld').textContent).toBe(
      t.floor_note ? `Withheld on the floor: ${t.sections_withheld.join(' · ')}` : `Removed from this reply: ${t.sections_withheld.join(' · ')}`));
    expect(t.arabic_text).toBeNull();
  });
});
