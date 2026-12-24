// G81 (FU-2997; P6.17 clause 4) — the scholar review panel lists the kept AI answers for a scholar on the roster and
// sends a review with the fingerprint shown. Rendered against made-up answers in the routes' own shapes (ask_scholar/
// api.py: GET /answers with as_scholar, GET /answers/{id}, POST /answers/{id}/review; test_g81 drives the same routes on
// the server). Every text is a made-up placeholder: no answer, verse or translation is written here.
// Capture: none; made-up shapes, each field the server's view() gives, checked by test_g81_qep3 against the route.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AIAnswersForReview } from './AIAnswersForReview';

const LIST = '/api/v1/qep/ask-scholar-ai/answers';
const ROW = { id: 'g81-answer', asked_at: '2026-12-24T09:00:00Z', type: 'explanation', version: 1, reviewed: false };
const KEPT = { ...ROW, question: 'g81 made-up question', by: 'g81 made-up composer', body_hash: 'g81-fingerprint-v1',
  sentences: [{ text: 'g81 placeholder sentence.', cites: ['S1'] }],
  sources: [{ id: 'S1', row: 'g81-row', text: 'g81 placeholder source', credit: 'g81 credit' }],
  versions: [{ version: 1, by: 'g81 made-up composer' }], reviews: [] as { said: string }[] };

function serve(list: { status: number; body: unknown }, refuse = '') {
  const sent: { url: string; method: string; body: any }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    sent.push({ url, method, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const a = url === LIST ? list
      : url === `${LIST}/g81-answer` ? { status: 200, body: KEPT }
        : url === `${LIST}/g81-answer/review` ? (refuse ? { status: 409, body: { detail: refuse } }
          : { status: 200, body: { ...KEPT, version: 2, body_hash: 'g81-fingerprint-v2', reviews: [{ said: 'Reviewed by G81 Scholar.' }] } })
          : { status: 404, body: { detail: 'not served here' } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}
const SCHOLARS = { status: 200, body: { answers: [ROW], as_scholar: true, basis: 'g81 basis sentence' } };
const opened = async () => {
  await waitFor(() => expect(screen.getByTestId('scholar-ai-answer-row')).toBeTruthy());
  fireEvent.click(screen.getByRole('button', { name: 'Read this answer' }));
  await waitFor(() => expect(screen.getByTestId('scholar-ai-answer')).toBeTruthy());
};

describe('AIAnswersForReview: a scholar spot-checks the kept AI answers (G81, FU-2997)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws nothing where the list is not a scholar\'s, or is held', async () => {
    for (const list of [{ status: 200, body: { answers: [ROW], as_scholar: false } }, { status: 200, body: { answers: [ROW] } },
                        { status: 423, body: { detail: 'held in this test' } }]) {
      const sent = serve(list);
      const { container, unmount } = render(<AIAnswersForReview chosen="g81" chosenName="G81 Scholar" />);
      await waitFor(() => expect(sent.length).toBe(1));
      await new Promise(r => setTimeout(r, 0));
      expect(container.textContent).toBe('');
      unmount();
    }
  });

  it('lists the answers, shows one whole, and sends "agrees" with the fingerprint shown', async () => {
    const sent = serve(SCHOLARS);
    render(<AIAnswersForReview chosen="g81-scholar" chosenName="G81 Scholar" />);
    await opened();
    expect(screen.getByTestId('scholar-ai-answers-basis').textContent).toBe('g81 basis sentence');
    expect(screen.getByTestId('scholar-ai-answer-sentences').textContent).toContain('g81 placeholder sentence.');
    expect(screen.getByTestId('scholar-ai-answer-by').textContent).toBe('Version 1, by g81 made-up composer');
    fireEvent.click(screen.getByTestId('scholar-ai-answer-decide'));
    expect(sent.some(s => s.method === 'POST')).toBe(false);        // recorded only on the decision card
    expect(screen.queryByTestId('ask-choose-corrected')).toBeNull();   // nothing typed: no correction is offered
    fireEvent.click(screen.getByTestId('ask-choose-agrees'));
    await waitFor(() => expect(screen.getByTestId('scholar-ai-answer-review').textContent).toBe('Reviewed by G81 Scholar.'));
    expect(sent.find(s => s.method === 'POST')).toEqual({ url: `${LIST}/g81-answer/review`, method: 'POST',
      body: { scholar_id: 'g81-scholar', seen_hash: 'g81-fingerprint-v1', verdict: 'agrees', note: '' } });
  });

  it('sends the scholar\'s typed sentences, whose boxes start empty, as a correction', async () => {
    const sent = serve(SCHOLARS);
    render(<AIAnswersForReview chosen="g81-scholar" chosenName="G81 Scholar" />);
    await opened();
    const box = screen.getByTestId('scholar-ai-answer-typed') as HTMLTextAreaElement;
    expect(box.value).toBe('');
    fireEvent.change(box, { target: { value: 'g81 typed one.\n\n g81 typed two. ' } });
    fireEvent.click(screen.getByTestId('scholar-ai-answer-decide'));
    fireEvent.click(screen.getByTestId('ask-choose-corrected'));
    await waitFor(() => expect(sent.some(s => s.method === 'POST')).toBe(true));
    expect(sent.find(s => s.method === 'POST')?.body).toEqual({ scholar_id: 'g81-scholar', seen_hash: 'g81-fingerprint-v1',
      verdict: 'corrected', note: '', sentences: ['g81 typed one.', 'g81 typed two.'] });
  });

  it('says a refused review by the server\'s reason, and records none with no scholar chosen', async () => {
    serve(SCHOLARS, 'g81 the answer changed');
    const { unmount } = render(<AIAnswersForReview chosen="g81-scholar" chosenName="" />);
    await opened();
    fireEvent.click(screen.getByTestId('scholar-ai-answer-decide'));
    fireEvent.click(screen.getByTestId('ask-choose-does_not_agree'));
    await waitFor(() => expect(screen.getByTestId('scholar-ai-answers-msg').textContent).toContain('g81 the answer changed'));
    unmount();
    serve(SCHOLARS);
    render(<AIAnswersForReview chosen="" chosenName="" />);
    await opened();
    expect((screen.getByTestId('scholar-ai-answer-decide') as HTMLButtonElement).disabled).toBe(true);
  });
});
