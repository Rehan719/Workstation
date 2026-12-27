// W1976g (F06, part 7) - the tafsir tab draws what the route returned for a passage longer than it serves (W456): the
// reference, where the Arabic was to come from, the range cap and the floor's note, each in the route's words, rendered
// with the real hub and tool against the route's own answer on a fresh store with no model installed
// (ReligionHub.tafsir.fixture.json, captured by w1976g_tafsir_capture.py: surah 2, verses 1 to 20, as the form sends
// them). Captures reach no outside host, so the route's Arabic source was unreachable: it sent no Arabic and said so,
// and the tab says none is shown (the Arabic is never composed).
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import captured from './ReligionHub.tafsir.fixture.json';
import { ReligionHub } from './ReligionHub';

const c = captured as unknown as Record<string, { status: number; body: any; request?: Record<string, string> }>;

function serve() {
  const posted: { url: string; body: unknown }[] = [];
  vi.spyOn(axios, 'get').mockImplementation(async () => ({ status: c.schools.status, data: c.schools.body }) as never);
  vi.spyOn(axios, 'post').mockImplementation(async (url: string, body: unknown) => {
    posted.push({ url, body });
    if (url !== '/api/v1/religion/quran-tafsir') {
      throw Object.assign(new Error('not served'), { isAxiosError: true, response: { status: 404, data: { detail: `not served: ${url}` } } });
    }
    return { status: c.tafsir.status, data: c.tafsir.body } as never;
  });
  vi.stubGlobal('fetch', vi.fn(async (url: string) => (
    { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) })));
  return posted;
}

describe('ReligionHub: the tafsir tab draws the reference, the source, and the range cap, and the refusal (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('a passage past the range cap: the reference served, the Arabic source line, the range note and that no commentary is written, in the route\'s words', async () => {
    const posted = serve();
    render(<MemoryRouter initialEntries={['/religion?tab=tafsir']}><AdaptiveUIProvider><ReligionHub /></AdaptiveUIProvider></MemoryRouter>);
    const ask = c.tafsir.request!;
    fireEvent.change(screen.getByLabelText(/Surah \(1–114\)/), { target: { value: ask.surah } });
    fireEvent.change(screen.getByLabelText(/Ayah \(start\)/), { target: { value: ask.ayah_start } });
    fireEvent.change(screen.getByLabelText(/Ayah \(end/), { target: { value: ask.ayah_end } });
    fireEvent.click(screen.getByRole('button', { name: /Show the passage/ }));
    const t = c.tafsir.body;
    await waitFor(() => expect(within(screen.getByTestId('tafsir-extra')).getByText(t.reference)).toBeTruthy());
    const extra = within(screen.getByTestId('tafsir-extra'));
    expect(extra.getByText(`Range: ${t.range_note}`)).toBeTruthy();
    expect(t.range_note).toContain('not the requested end 20');
    expect(extra.getByText(`Arabic: ${t.arabic_source}`)).toBeTruthy();
    expect(t.arabic_text).toBeNull();
    expect(extra.getByText(/the Arabic is never AI-generated, so none is shown\.$/)).toBeTruthy();
    //  G184 (W3543), CHANGED ON PURPOSE: no floor note, since nothing is composed on any path (the Owner, 27 December 2026)
    expect(t.floor_note).toBeUndefined();
    expect(screen.getByTestId('tool-result-text').textContent).toContain('no AI here explains or interprets a verse');
    expect(posted.map(p => p.url)).toEqual(['/api/v1/religion/quran-tafsir']);
    expect(posted[0].body).toMatchObject({ surah: ask.surah, ayah_start: ask.ayah_start, ayah_end: ask.ayah_end });
  });
});
