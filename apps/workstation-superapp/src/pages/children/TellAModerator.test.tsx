// G70 (FU-2894) - child mode's tell-someone to a moderator, rendered against the route's answers in its shape
// (agentic_core/religious_domain/moderation.py report_by_child: {told, said, case}; held H58: 423 in the server's words).
// The child's words go to that one route only, and the answer is said as the server says it. Made-up stand-ins only.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { TellAModerator } from './ChildMode';

const ROUTE = '/api/v1/child-mode/moderation/tell-someone';

function serve(status: number, body: unknown) {
  const calls: { url: string; method: string; body?: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, method: (init?.method ?? 'GET').toUpperCase(), body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const r = url === ROUTE ? { status, body } : { status: 404, body: { detail: 'none' } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body } as unknown as Response;
  }));
  return calls;
}

describe('TellAModerator (G70, FU-2894)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it("sends the child's words to the moderation route and says the server's answer", async () => {
    const calls = serve(200, { told: true, said: 'G70 stand-in: a grown-up will read this.', case: 'mc-1' });
    render(<TellAModerator />);
    fireEvent.click(screen.getByTestId('tell-a-moderator-open'));
    fireEvent.change(screen.getByTestId('tell-a-moderator-words'), { target: { value: 'a made-up thing I saw' } });
    fireEvent.click(screen.getByTestId('tell-a-moderator-send'));
    await waitFor(() => expect(screen.getByTestId('tell-a-moderator-said').textContent).toBe('G70 stand-in: a grown-up will read this.'));
    expect(calls).toEqual([{ url: ROUTE, method: 'POST', body: { words: 'a made-up thing I saw' } }]);
  });

  it("says the hold in the server's words", async () => {
    serve(423, { detail: 'G70 stand-in: moderation is held (H58). Nothing was written.' });
    render(<TellAModerator />);
    fireEvent.click(screen.getByTestId('tell-a-moderator-open'));
    fireEvent.click(screen.getByTestId('tell-a-moderator-send'));
    await waitFor(() => expect(screen.getByTestId('tell-a-moderator-said').textContent).toBe('G70 stand-in: moderation is held (H58). Nothing was written.'));
  });
});
