// G50 (W1912; P6.6 clauses 3-4) - reflection for adults, rendered against made-up answers in the routes' shapes: a held
// answer draws only its sentence; the prompts and the Fitrah aid's aspects are drawn only as the server sends them (the
// empty list said as empty); the adult's writing is sent as their words only; the aid draws no number; a sign-out drops
// everything shown.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Reflection } from './Reflection';

const PROMPTS = { prompts: [{ prompt_id: 'p1', theme: 'worship', text: 'made-up approved prompt', approved: 'made-up approval' }],
  themes: ['worship', 'deeds'], said: 'made-up prompts said', delivered: 'made-up delivered line' };
const WRITING = { writing: [{ entry_id: 'w-0123456789abcdef', written_at: '2026-12-14T00:00:00Z', text: 'made-up kept words' }],
  private: 'made-up private sentence', kept_here: true, sign_in: null };
const EMPTY_FITRAH = { aspects: [], said: 'made-up: the aspect list is empty', empty: true, never: 'made-up never a score',
  forms: { self_report: 'made-up self', vision: 'made-up vision' }, yours: [], by_aspect: {}, kept_here: true, sign_in: null };
const FITRAH = { ...EMPTY_FITRAH, aspects: [{ aspect_id: 'a1', text: 'made-up aspect', scholar: 'A Made-up Scholar' }],
  said: 'made-up offered', empty: false,
  by_aspect: { a1: [{ entry_id: 'f-0123456789abcdef', written_at: '2026-12-14T00:00:00Z', words: 'made-up own words' }] } };

function serve(held: boolean, fitrah: object) {
  const sent: { url: string; method: string; body?: string }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = String(init?.method ?? 'GET');
    sent.push({ url, method, body: init?.body as string | undefined });
    let status = 200;
    let body: object = {};
    if (held && method === 'GET') { status = 423; body = { detail: 'Held: made-up held sentence.' }; }
    else if (url.startsWith('/api/v1/qep/reflection/prompts')) body = PROMPTS;
    else if (url === '/api/v1/qep/reflection/writing' && method === 'GET') body = WRITING;
    else if (url === '/api/v1/qep/reflection/fitrah' && method === 'GET') body = fitrah;
    else body = { said: 'made-up kept' };
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return sent;
}

describe('Reflection (G50, W1912)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws only the held sentence when held', async () => {
    serve(true, EMPTY_FITRAH);
    render(<Reflection signedIn />);
    await waitFor(() => expect(screen.getByTestId('reflection-prompts-held').textContent).toContain('made-up held sentence'));
    expect(screen.getByTestId('reflection-fitrah-held').textContent).toContain('made-up held sentence');
    expect(screen.queryByTestId('reflection-prompt')).toBeNull();
  });

  it('says the empty aspect list as empty and offers no form to write on', async () => {
    serve(false, EMPTY_FITRAH);
    render(<Reflection signedIn />);
    await waitFor(() => expect(screen.getByTestId('reflection-fitrah-said').textContent).toBe('made-up: the aspect list is empty'));
    expect(screen.queryByTestId('fitrah-words')).toBeNull();
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('reflection-fitrah-never').textContent).toBe('made-up never a score'));
  });

  it('sends the adult\'s words only, answering the chosen prompt by its id, and draws no number on the aid', async () => {
    const sent = serve(false, FITRAH);
    render(<Reflection signedIn />);
    await waitFor(() => expect(screen.getByTestId('reflection-prompt').textContent).toContain('made-up approved prompt'));
    expect(screen.getByTestId('reflection-delivered').textContent).toBe('made-up delivered line');
    fireEvent.click(screen.getByText('Write on this'));
    fireEvent.change(screen.getByTestId('reflection-text'), { target: { value: 'made-up new words' } });
    fireEvent.click(screen.getByTestId('reflection-keep'));
    await waitFor(() => expect(sent.some(s => s.method === 'POST')).toBe(true));
    const post = sent.find(s => s.method === 'POST' && s.url === '/api/v1/qep/reflection/writing');
    expect(JSON.parse(post?.body ?? '{}')).toEqual({ text: 'made-up new words', prompt_id: 'p1' });
    const aid = screen.getByTestId('reflection-fitrah').textContent ?? '';
    expect(aid).toContain('made-up own words');
    expect(aid.replace(/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z/g, '')).not.toMatch(/\d/);
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('reflection-msg').textContent).toBe('made-up kept'));
  });

  it('drops everything shown on a sign-out', async () => {
    serve(false, FITRAH);
    const { rerender } = render(<Reflection signedIn />);
    await waitFor(() => expect(screen.getByTestId('reflection-entry').textContent).toContain('made-up kept words'));
    rerender(<Reflection signedIn={false} />);
    expect(screen.queryByTestId('qep-reflection')).toBeNull();
    rerender(<Reflection signedIn />);
    expect(screen.queryByText('made-up kept words')).toBeNull();
  });
});
