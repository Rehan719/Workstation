// G54 (W1954, W1955; P6.17) - AI Ask-a-Scholar, rendered against made-up answers in the route's shapes: a held answer
// draws only its sentence; a question is sent as its one field; a shown answer draws each sentence with its citations,
// the sources in full and the one label; an answer without its label draws no sentence; a blocked draft draws why and
// none of its text; a person's own case draws only the way to a local scholar.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AskAScholarAI } from './AskAScholarAI';

const URL = '/api/v1/qep/ask-scholar-ai';
const ABOUT = { what: 'made-up: what it does', never: 'made-up: never a ruling', spot_check: 'made-up spot check',
  corpus: [{ kind: 'explanation', row: 'made-up-row', used: true, said: 'made-up corpus line' }],
  calibration: { theme: { name: 'made-up type', shown: false, said: 'made-up: not shown' } }, most_question: 400 };
const LABEL = { label: 'made-up label line', spot_check: 'made-up spot check', never: 'made-up never',
  scope: { version: 1, assessed: ['made-up type'], not_assessed_said: 'made-up not assessed' },
  confidence: { said: 'made-up confidence', rules: [{ rule: 'theme', label: 'made-up type', calibrated: true, said: 'made-up figures' }] },
  sources: [{ id: 'E1', said: 'made-up credit' }] };
const SHOWN = { shown: true, blocked: false, refused: null, said: 'made-up: shown', answer_id: 'AA-0', ai_label: LABEL,
  sentences: [{ text: 'made-up first sentence.', cites: ['E1'] }],
  sources: [{ id: 'E1', kind: 'explanation', row: 'made-up-row', verse: '1:1', text: 'made-up source text', credit: 'made-up credit' }] };

function serve(held: boolean, posted: object) {
  const sent: { url: string; method: string; body: string | undefined }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = String(init?.method ?? 'GET');
    sent.push({ url, method, body: init?.body as string | undefined });
    let status = 200;
    let body: object = {};
    if (url === URL && method === 'GET') {
      [status, body] = held ? [423, { detail: 'Held: made-up held sentence.' }] : [200, ABOUT];
    } else if (url === URL) {
      body = posted;
    } else {
      status = 404; body = { detail: 'Not Found' };
    }
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return sent;
}

async function asked(posted: object) {
  const sent = serve(false, posted);
  render(<AskAScholarAI signedIn />);
  await waitFor(() => expect(screen.getByTestId('ask-scholar-ai-what').textContent).toBe(ABOUT.what));
  fireEvent.change(screen.getByTestId('ask-scholar-ai-question'), { target: { value: 'made-up question' } });
  fireEvent.click(screen.getByTestId('ask-scholar-ai-ask'));
  await waitFor(() => expect(screen.getByTestId('ask-scholar-ai-said')).toBeTruthy());
  return sent;
}

describe('AskAScholarAI: labelled, every sentence cited, sources shown (G54)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws only the held sentence for an account the hold does not open for', async () => {
    serve(true, SHOWN);
    render(<AskAScholarAI signedIn />);
    await waitFor(() => expect(screen.getByTestId('ask-scholar-ai-held').textContent).toBe('Held: made-up held sentence.'));
    expect(screen.queryByTestId('ask-scholar-ai-question')).toBeNull();
  });

  it('sends the question only and draws each sentence with its citations, the sources and the label', async () => {
    const sent = await asked(SHOWN);
    const post = sent.find(s => s.url === URL && s.method === 'POST');
    expect(JSON.parse(String(post?.body))).toEqual({ question: 'made-up question' });
    expect(screen.getByTestId('ask-scholar-ai-sentences').textContent).toContain('made-up first sentence.');
    expect(screen.getByTestId('ask-scholar-ai-sentences').textContent).toContain('[E1]');
    expect(screen.getByTestId('ask-scholar-ai-sources').textContent).toContain('made-up source text');
    expect(screen.getByTestId('ai-label-text').textContent).toBe('made-up label line');
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('ask-scholar-ai-never').textContent).toBe('made-up: never a ruling'));
  });

  it('draws no sentence for an answer that came without its label', async () => {
    await asked({ ...SHOWN, ai_label: undefined });
    expect(screen.queryByTestId('ask-scholar-ai-sentences')).toBeNull();
    expect(screen.getByTestId('ai-label-missing')).toBeTruthy();
  });

  it('draws why a draft was blocked and none of its text', async () => {
    await asked({ ...SHOWN, shown: false, blocked: true, said: 'made-up: blocked', why: ['made-up reason'], sentences: [], sources: [] });
    expect(screen.getByTestId('ask-scholar-ai-why').textContent).toBe('made-up reason');
    expect(screen.queryByTestId('ask-scholar-ai-sentences')).toBeNull();
  });

  it('draws only the way to a local scholar for a person\'s own case', async () => {
    await asked({ shown: false, blocked: false, refused: 'own_case', said: 'made-up: refused', sentences: [], sources: [],
      answer_id: null, scholar_route: { heading: 'made-up heading', steps: ['made-up step'], this_platform: 'made-up platform' } });
    expect(screen.getByTestId('ask-scholar-ai-said').textContent).toBe('made-up: refused');
    expect(screen.getByTestId('ask-scholar-ai-scholar-route').textContent).toContain('made-up step');
    expect(screen.queryByTestId('ask-scholar-ai-sentences')).toBeNull();
  });

  it('G168 a question the server refuses is said in its words, and no answer is drawn', async () => {
    serve(false, SHOWN);
    render(<AskAScholarAI signedIn />);
    await screen.findByTestId('ask-scholar-ai-question');
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 503, statusText: '',
      json: async () => ({ detail: 'made-up: the question could not be read, so nothing was asked' }) }) as unknown as Response));
    fireEvent.change(screen.getByTestId('ask-scholar-ai-question'), { target: { value: 'made-up question' } });
    fireEvent.click(screen.getByTestId('ask-scholar-ai-ask'));
    await waitFor(() => expect(screen.getByTestId('ask-scholar-ai-msg').textContent).toBe('made-up: the question could not be read, so nothing was asked'));
    expect(screen.queryByTestId('ask-scholar-ai-said')).toBeNull();
  });
});
