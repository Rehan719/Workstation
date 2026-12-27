// W1957 (P6.18 clause 3) - the study companion, rendered against made-up answers in the routes' shapes: a held answer
// draws only its sentence; a theme is sent as its question only, and each passage is drawn as its quote by reference
// (through W1956's renderer, here its withheld sentence), the named rendering quoted from its own route, and the approved
// explanation or the server's "no approved explanation yet"; a ruling question draws only where it goes.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { StudyCompanion } from './StudyCompanion';

const URL = '/api/v1/qep/study-companion';
const NEVER = 'made-up: the companion never writes a translation of its own';
const WHAT = 'made-up: the study companion is not a scholar and not a tafsir';
const NO_EXPLANATION = 'No approved explanation yet: made-up sentence.';
const WITHHELD = 'Arabic withheld: made-up renderer sentence';
const RENDERING = { edition: 'en.pickthall', row: 'pickthall-translation', said: 'made-up rendering note', label: 'made-up label' };
const passage = (verse: string, explanations: object[]) => ({
  reference: `${verse}:1-2`, verse, quote: `{{quran:${verse}:1-2}}`, quote_withheld: null, rendering: RENDERING,
  explanations, explanation_said: explanations.length ? 'made-up explained' : NO_EXPLANATION });
const THEME = { asked: 'a theme', ruling: null, said: 'made-up: passages selected', never: NEVER, passages: [
  passage('1:1', [{ lesson: 'L-0123456789ab', passage: '1:1', version: 1, body: 'made-up approved explanation',
    approved: 'Reviewed and approved by Made-up Scholar on 2026-12-05.' }]),
  passage('1:2', [])] };
const RULING = { asked: 'a theme', ruling: { to: 'Ask a Scholar', item: 'P6.17', hold: 'H22', built: false,
  said: 'made-up: a ruling question goes to Ask a Scholar', scholar_route: { heading: 'Made-up heading',
    steps: ['made-up step one', 'made-up step two'], this_platform: 'made-up: this platform is not a scholar' } }, passages: [], said: 'made-up: a ruling question goes to Ask a Scholar', never: NEVER };

function serve(held: boolean, posted: object) {
  const sent: { url: string; method: string; body: string | undefined }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = String(init?.method ?? 'GET');
    sent.push({ url, method, body: init?.body as string | undefined });
    let status = 200;
    let body: object = {};
    if (url === URL && method === 'GET') {
      [status, body] = held ? [423, { detail: 'Held: made-up held sentence.' }] : [200, { what: WHAT, never: NEVER, kept: 'nothing', most_question: 300 }];
    } else if (url === URL) {
      body = posted;
    } else if (url.startsWith('/api/v1/quran/quotes')) {
      const ref = decodeURIComponent(url.split('refs=')[1] ?? '');
      body = { quotes: [{ reference: ref, surah: 1, ayah: 1, first_word: 1, last_word: 2, arabic: null, withheld: WITHHELD }], source: null };
    } else if (url.startsWith('/api/v1/qep/translation/')) {
      body = { translation_text: `made-up rendering of ${url.split('/').slice(-2).join(':')}`, label: 'made-up label',
        translator: 'Made-up Translator', work: 'Made-up Work' };
    } else {
      status = 404; body = { detail: 'Not Found' };
    }
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return sent;
}

describe('StudyCompanion: quotes by reference, the named rendering, approved explanations only (W1957)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  //  after W2702 - a delivered feature's answer carries its one plain line, and the page draws it above the rest
  it('draws the delivered line the server sends', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: '', json: async () => (
      { what: WHAT, never: NEVER, kept: 'nothing', most_question: 300, delivered: 'Delivered for review: a scholar reviews this before it is released to the public.' }) }) as unknown as Response));
    render(<StudyCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('study-companion-delivered').textContent).toBe('Delivered for review: a scholar reviews this before it is released to the public.'));
    expect(screen.getByTestId('study-companion-what').textContent).toBe(WHAT);
  });

  it('draws only the held sentence for an account the hold does not open for', async () => {
    serve(true, THEME);
    render(<StudyCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('study-companion-held').textContent).toBe('Held: made-up held sentence.'));
    expect(screen.queryByTestId('study-companion-question')).toBeNull();
  });

  it('sends the theme only and draws each passage by reference, its rendering and its approved explanation', async () => {
    const sent = serve(false, THEME);
    render(<StudyCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('study-companion-never').textContent).toBe(NEVER));
    //  review 2 (W1957): what the companion is (not a scholar, not a tafsir) is drawn where the learner asks
    expect(screen.getByTestId('study-companion-what').textContent).toBe(WHAT);
    fireEvent.change(screen.getByTestId('study-companion-question'), { target: { value: 'patience in hardship' } });
    fireEvent.click(screen.getByTestId('study-companion-ask'));
    await waitFor(() => expect(screen.getAllByTestId('study-companion-item').length).toBe(2));
    const post = sent.find(s => s.url === URL && s.method === 'POST');
    expect(JSON.parse(String(post?.body))).toEqual({ question: 'patience in hardship' });
    await waitFor(() => expect(screen.getAllByTestId('qep-quote-withheld').map(n => n.textContent)).toEqual([
      `[surah 1, ayah 1 (words 1 to 2): ${WITHHELD}]`, `[surah 1, ayah 2 (words 1 to 2): ${WITHHELD}]`]));
    await waitFor(() => expect(screen.getAllByTestId('study-companion-rendering-text').map(n => n.textContent)).toEqual([
      'made-up rendering of 1:1', 'made-up rendering of 1:2']));
    expect(screen.getAllByTestId('study-companion-rendering-credit')[0].textContent).toBe('Made-up Translator, Made-up Work - made-up label');
    expect(screen.getByTestId('explanation-approved').textContent).toContain('made-up approved explanation');
    expect(screen.getByTestId('study-companion-no-explanation').textContent).toBe(NO_EXPLANATION);
    expect(sent.filter(s => s.url.startsWith('/api/v1/qep/translation/')).map(s => s.url).sort()).toEqual([
      '/api/v1/qep/translation/1/1', '/api/v1/qep/translation/1/2']);
  });

  it('draws only where a ruling question goes, and no passage', async () => {
    serve(false, RULING);
    render(<StudyCompanion signedIn />);
    await waitFor(() => expect(screen.getByTestId('study-companion-never').textContent).toBe(NEVER));
    fireEvent.change(screen.getByTestId('study-companion-question'), { target: { value: 'made-up ruling question' } });
    fireEvent.click(screen.getByTestId('study-companion-ask'));
    await waitFor(() => expect(screen.getByTestId('study-companion-ruling').textContent).toContain('made-up: a ruling question goes to Ask a Scholar'));
    expect(screen.queryByTestId('study-companion-item')).toBeNull();
    //  review 2 (W1957): the sentence is drawn once, and the way to a qualified scholar it points to is drawn with it
    expect(screen.getByTestId('study-companion-answer').textContent?.split('a ruling question goes to Ask a Scholar').length).toBe(2);
    expect(screen.queryByTestId('study-companion-said')).toBeNull();
    expect(screen.getByTestId('study-companion-scholar-route').textContent).toBe(
      'Made-up headingmade-up step onemade-up step twomade-up: this platform is not a scholar');
  });

  it('draws nothing when signed out', () => {
    serve(false, THEME);
    const { container } = render(<StudyCompanion signedIn={false} />);
    expect(container.innerHTML).toBe('');
  });

  it('G168 says why a passage\'s words are not quoted, and a refused question in the server\'s words', async () => {
    const why = 'made-up: this passage is not quoted, as its text could not be checked';
    serve(false, { ...THEME, passages: [{ ...passage('1:2', []), quote: null, quote_withheld: why }] });
    render(<StudyCompanion signedIn />);
    fireEvent.change(await screen.findByTestId('study-companion-question'), { target: { value: 'made-up theme' } });
    fireEvent.click(screen.getByTestId('study-companion-ask'));
    await waitFor(() => expect(screen.getByTestId('study-companion-quote-withheld').textContent).toBe(why));
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 503, statusText: '',
      json: async () => ({ detail: 'made-up: the companion could not be asked' }) }) as unknown as Response));
    fireEvent.click(screen.getByTestId('study-companion-ask'));
    await waitFor(() => expect(screen.getByTestId('study-companion-msg').textContent).toBe('made-up: the companion could not be asked'));
  });

  it('G168 what the selection found is said above the passages', async () => {
    serve(false, THEME);
    render(<StudyCompanion signedIn />);
    fireEvent.change(await screen.findByTestId('study-companion-question'), { target: { value: 'patience' } });
    fireEvent.click(screen.getByTestId('study-companion-ask'));
    await waitFor(() => expect(screen.getByTestId('study-companion-said').textContent).toBe('made-up: passages selected'));
  });
});
