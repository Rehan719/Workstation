// W1905 (P6.3 clause 6) - "explain this passage", rendered against made-up answers in the route's shape: the request
// is sent with its passage only; "requested" draws the server's sentence and no explanation; an answered request draws
// the approved text with the scholar's line; a refusal (no opt-in) is said in the server's words.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ExplainRequest } from './ExplainRequest';

const URL = '/api/v1/qep/explanation-requests';
const REQUESTED = 'Requested: made-up sentence, shown once a scholar approves one.';
function serve(a: { status: number; body: object }) {
  const sent: { url: string; method: string; body: string | undefined }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, method: String(init?.method ?? 'GET'), body: init?.body as string | undefined });
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}

describe('ExplainRequest: an explanation only once a scholar approved it (W1905)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('sends the passage only and draws "requested" with no explanation', async () => {
    const sent = serve({ status: 200, body: { request: { id: 'R-0123456789ab', passage: '2:255', state: 'requested',
      said: REQUESTED, explanations: [] } } });
    render(<ExplainRequest passage="2:255" />);
    fireEvent.click(screen.getByTestId('explain-request-ask'));
    await waitFor(() => expect(screen.getByTestId('explain-request-said').textContent).toBe(REQUESTED));
    expect(screen.queryByTestId('explanation-approved')).toBeNull();
    expect(sent[0].url).toBe(URL);
    expect(JSON.parse(String(sent[0].body))).toEqual({ passage: '2:255' });
  });

  it('draws an answered request in the approved text with the scholar line', async () => {
    serve({ status: 200, body: { request: { id: 'R-0123456789ab', passage: '2:255', state: 'answered', said: 'made-up answered',
      explanations: [{ lesson: 'L-0123456789ab', passage: '2:255', version: 2, body: 'made-up approved explanation',
        approved: 'Reviewed and approved by Made-up Scholar on 2026-12-04.' }] } } });
    render(<ExplainRequest passage="2:255" />);
    fireEvent.click(screen.getByTestId('explain-request-ask'));
    await waitFor(() => expect(screen.getByTestId('explanation-approved').textContent).toContain('made-up approved explanation'));
    expect(screen.getByTestId('explanation-approved-by').textContent).toBe(
      '2:255 · Reviewed and approved by Made-up Scholar on 2026-12-04.');
  });

  it('says the server refusal and draws nothing kept', async () => {
    serve({ status: 409, body: { detail: 'Nothing was kept: made-up opt-in refusal' } });
    render(<ExplainRequest passage="2:255" />);
    fireEvent.click(screen.getByTestId('explain-request-ask'));
    await waitFor(() => expect(screen.getByTestId('explain-request-msg').textContent).toBe('Nothing was kept: made-up opt-in refusal'));
    expect(screen.queryByTestId('explain-request-said')).toBeNull();
  });
});
