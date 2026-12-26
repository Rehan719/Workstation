// W1911 (P6.6 clauses 1-2) - the companion on the Quran pages, rendered against made-up answers in the routes' shapes: a
// held answer draws only its sentence; the links its holds open are offered and the held ones said held; a ruling
// question draws only the refusal and the scholar's route; the search draws each passage's text as served with its
// credit; the voice control is off with its sentence unless an on-device engine is registered, and then "open surah 2"
// opens surah 2; it never listens while a recording is on the page; the avatar's appearance is a constant.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { CALM, QuranCompanion } from './QuranCompanion';
import { markListening } from '../lib/listening';
import { NO_ON_DEVICE, registerOnDeviceEngine } from '../lib/onDeviceSpeech';

const C = '/api/v1/qep/quran-companion';
const S = '/api/v1/qep/sourced-search';
const ABOUT = { says: 'made-up: I point to approved material', never: 'made-up: never composes', kept: 'nothing',
  links: [{ key: 'tracks', label: 'Made-up tracks', hold: 'H37', target: 'track-page', open: true },
    { key: 'lessons', label: 'Made-up lessons', hold: 'H35', target: 'authored-lessons', open: false }],
  search_so_far: { said: 'Made-up: only what is fetched is searched', english: 1234, arabic: 0, of: 6236 } };
const RULING = { said: 'made-up: this needs a scholar', ruling: { said: 'made-up: this needs a scholar. Ask a Scholar is not built yet',
  built: false, sent: false, scholar_route: { heading: 'Made-up heading', steps: ['made-up step'], this_platform: 'made-up platform' } }, links: [] };
const FOUND = { said: 'made-up: each passage holds the words', ruling: null, matched: 1, shown: 1, covers: 'made-up covers',
  so_far: 'Made-up: only the verses fetched so far are searched (12 of 6,236).',
  passages: [{ passage_id: 'en.pickthall/riwayah-not-declared/2:5', passage_label: 'en.pickthall/translation/2:5', surah_number: 2,
    ayah_number: 5, edition: 'en.pickthall', credit: 'made-up credit', rows: ['made-up-row'], translation_text: 'made-up rendering as served' }] };

function serve(held: boolean) {
  const sent: { url: string; method: string; body: string | undefined }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = String(init?.method ?? 'GET');
    sent.push({ url, method, body: init?.body as string | undefined });
    let status = 200;
    let body: object = {};
    if (url === C && method === 'GET') [status, body] = held ? [423, { detail: 'Held: made-up held sentence.' }] : [200, ABOUT];
    else if (url === C) body = RULING;
    else if (url === S) body = FOUND;
    else { status = 404; body = { detail: 'Not Found' }; }
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return sent;
}

afterEach(() => { vi.unstubAllGlobals(); registerOnDeviceEngine(null); markListening('w1911-rec', false); });

describe('QuranCompanion (W1911)', () => {
  it('draws only the held sentence when held', async () => {
    serve(true);
    render(<QuranCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('quran-companion-held').textContent).toBe('Held: made-up held sentence.'));
    expect(screen.queryByTestId('quran-companion-links')).toBeNull();
  });

  it('offers the open links, says the held ones, and refuses a ruling with the route', async () => {
    const sent = serve(false);
    render(<QuranCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('quran-companion-links').textContent).toContain('Made-up tracks'));
    expect(screen.getByTestId('quran-companion-links').textContent).toContain('Made-up lessons: held for this account');
    fireEvent.change(screen.getByTestId('quran-companion-question'), { target: { value: 'is it allowed' } });
    fireEvent.click(screen.getByTestId('quran-companion-ask'));
    await waitFor(() => expect(screen.getByTestId('quran-companion-ruling').textContent).toContain('Ask a Scholar is not built yet'));
    expect(screen.getByTestId('quran-companion-scholar-route').textContent).toContain('made-up step');
    expect(sent.filter(x => x.method === 'POST').map(x => x.body)).toEqual([JSON.stringify({ question: 'is it allowed' })]);
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('quran-companion-never').textContent).toBe('made-up: never composes'));
  });

  it('draws each passage as served, with its credit', async () => {
    serve(false);
    render(<QuranCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('quran-companion-query')).toBeTruthy());
    fireEvent.change(screen.getByTestId('quran-companion-query'), { target: { value: 'patient' } });
    fireEvent.click(screen.getByTestId('quran-companion-find'));
    await waitFor(() => expect(screen.getByTestId('quran-companion-hit').textContent).toContain('made-up rendering as served'));
    expect(screen.getByTestId('quran-companion-hit').textContent).toContain('made-up credit (rows: made-up-row)');
    //  W1957b: a translation's passage is labelled "translation" (its id is unchanged), and how much is searched is said
    expect(screen.getByTestId('quran-companion-hit').textContent).toContain('en.pickthall/translation/2:5 - made-up credit');
    expect(screen.getByTestId('quran-companion-hit').textContent).not.toContain('riwayah-not-declared');
    expect(screen.getByTestId('quran-companion-found-so-far').textContent).toBe('Made-up: only the verses fetched so far are searched (12 of 6,236).');
  });

  it('says how much of the text the search holds before anything is searched (W1957b)', async () => {
    serve(false);
    render(<QuranCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('quran-companion-so-far').textContent).toBe(
      'Made-up: only what is fetched is searched (1,234 of 6,236 in the English rendering, 0 of 6,236 in the Arabic).'));
  });

  it('keeps the voice control off with its sentence without an on-device engine', async () => {
    serve(false);
    vi.stubGlobal('webkitSpeechRecognition', function SR() {});
    render(<QuranCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('quran-companion-voice-said').textContent).toContain(NO_ON_DEVICE));
    expect((screen.getByTestId('quran-companion-voice') as HTMLButtonElement).disabled).toBe(true);
  });

  it('opens surah 2 by voice with an on-device engine, and never listens while recording', async () => {
    serve(false);
    const listened: string[] = [];
    registerOnDeviceEngine({ kind: 'host', name: 'a made-up engine', onDevice: true,
      listen: (lang, heard, done) => { listened.push(lang); heard('open surah 2'); done(); return () => {}; } });
    const opened: number[] = [];
    render(<QuranCompanion signedIn onOpenSurah={n => opened.push(n)} />);
    await waitFor(() => expect((screen.getByTestId('quran-companion-voice') as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(screen.getByTestId('quran-companion-voice'));
    await waitFor(() => expect(opened).toEqual([2]));
    markListening('w1911-rec', true);
    await waitFor(() => expect((screen.getByTestId('quran-companion-voice') as HTMLButtonElement).disabled).toBe(true));
    fireEvent.click(screen.getByTestId('quran-companion-voice'));
    expect(listened.length).toBe(1);
  });

  //  review 2 (W1911): an engine that holds on to its callbacks, so a test can hand words back after a stop
  function held() {
    const st = { heard: null as null | ((t: string) => void), stops: 0, listens: 0 };
    registerOnDeviceEngine({ kind: 'host', name: 'a made-up engine', onDevice: true,
      listen: (_lang, heard) => { st.listens += 1; st.heard = heard; return () => { st.stops += 1; }; } });
    return st;
  }
  const searches = (sent: { url: string; method: string }[]) => sent.filter(x => x.url === S && x.method === 'POST');

  it('stops listening on sign-out, drops words heard after it, and keeps nothing typed or found for the next person', async () => {
    const sent = serve(false);
    const st = held();
    const { rerender } = render(<QuranCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('quran-companion-query')).toBeTruthy());
    fireEvent.change(screen.getByTestId('quran-companion-query'), { target: { value: 'patient' } });
    fireEvent.click(screen.getByTestId('quran-companion-find'));
    await waitFor(() => expect(screen.getByTestId('quran-companion-hit')).toBeTruthy());
    fireEvent.click(screen.getByTestId('quran-companion-voice'));
    expect(st.listens).toBe(1);
    rerender(<QuranCompanion signedIn={false} />);
    expect(st.stops).toBe(1);
    st.heard?.('search words said before the sign-out');
    rerender(<QuranCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('quran-companion-query')).toBeTruthy());
    expect((screen.getByTestId('quran-companion-query') as HTMLInputElement).value).toBe('');
    expect(screen.queryByTestId('quran-companion-hit')).toBeNull();
    expect(searches(sent).length).toBe(1);
  });

  it('stops listening when the tab is hidden or the page is left, and drops words heard after', async () => {
    const sent = serve(false);
    const st = held();
    render(<QuranCompanion signedIn />);
    await waitFor(() => expect((screen.getByTestId('quran-companion-voice') as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(screen.getByTestId('quran-companion-voice'));
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' });
    try { document.dispatchEvent(new Event('visibilitychange')); } finally { delete (document as any).visibilityState; }
    expect(st.stops).toBe(1);
    st.heard?.('search words said in a hidden tab');
    await waitFor(() => expect((screen.getByTestId('quran-companion-voice') as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(screen.getByTestId('quran-companion-voice'));
    window.dispatchEvent(new Event('popstate'));
    expect(st.stops).toBe(2);
    st.heard?.('search words said as the page was left');
    expect(searches(sent).length).toBe(0);
  });

  it('reads the engine report again at the click: an engine gone since the page drew is never asked', async () => {
    serve(false);
    const st = held();
    render(<QuranCompanion signedIn />);
    await waitFor(() => expect((screen.getByTestId('quran-companion-voice') as HTMLButtonElement).disabled).toBe(false));
    registerOnDeviceEngine({ kind: 'browser', name: 'a made-up browser engine', onDevice: true, listen: () => { st.listens += 1; return () => {}; } });
    fireEvent.click(screen.getByTestId('quran-companion-voice'));
    expect(st.listens).toBe(0);
    await waitFor(() => expect(screen.getByTestId('quran-companion-voice-said').textContent).toBe(NO_ON_DEVICE));
  });

  it('draws the avatar in its fixed calm appearance', () => {
    expect(CALM).toEqual({ state: 'idle', amplitude: 0, size: 40 });
  });

  it('G168 a question the server refuses is said in its words, and no answer is drawn', async () => {
    serve(false);
    render(<QuranCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('quran-companion-never')).toBeTruthy());
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 429, statusText: '',
      json: async () => ({ detail: 'made-up: too many questions, ask again in a minute' }) }) as unknown as Response));
    fireEvent.change(screen.getByTestId('quran-companion-question'), { target: { value: 'made-up question' } });
    fireEvent.click(screen.getByTestId('quran-companion-ask'));
    await waitFor(() => expect(screen.getByTestId('quran-companion-error').textContent).toBe('made-up: too many questions, ask again in a minute'));
  });
});
