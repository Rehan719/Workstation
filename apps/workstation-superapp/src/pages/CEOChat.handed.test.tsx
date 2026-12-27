// W1976e review (F06, part 5; test_w627_) - the AI CEO chat's grounding chip, rendered against the route's own answer
// for a scope whose plan holds one objective (CEOChat.handed.fixture.json, captured by w1976e_ceo_capture.py: a made-up
// enterprise established on a fresh store with no model installed, one made-up objective put in its plan, and a
// made-up question asked on that scope). The answer is handed that objective and does not name it, so the chip says
// "handed ... 1 objective" apart from "the answer names 0 and 0"; CEOChat.fixture.json's scope holds nothing, so its
// counts are all 0 and cannot tell the two apart. Nothing here is edited or refused: the stream is the route's whole.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './CEOChat.handed.fixture.json';
import { CEOChat } from './CEOChat';

const CHAT = '/api/v138/ceo/chat';

//  the captured stream, played back in two pieces cut mid-frame, as a network delivers it
function streamOf(text: string): ReadableStream<Uint8Array> {
  const bytes = new TextEncoder().encode(text);
  const cut = Math.floor(bytes.length / 2);
  return new ReadableStream({ start(c) { c.enqueue(bytes.slice(0, cut)); c.enqueue(bytes.slice(cut)); c.close(); } });
}

describe('CEOChat, a scope whose plan holds an objective, rendered against its route', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('counts the objective it was handed apart from what the answer names, and the recital apart from both', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => (url === CHAT
      ? { ok: true, status: 200, body: streamOf(captured.stream), json: async () => ({}) }
      : { ok: false, status: 404, body: null, json: async () => ({ detail: `not served here: ${url}` }) })));
    render(<MemoryRouter><CEOChat /></MemoryRouter>);
    fireEvent.change(screen.getByPlaceholderText('Ask the AI CEO — priorities, the plan, the C-Suite…'), { target: { value: captured.ask } });
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }));
    await waitFor(() => expect(screen.getAllByText('structured floor — not model analysis').length).toBeGreaterThan(0));
    const done = captured.stream.split('\n').filter(l => l.startsWith('data: ')).map(l => JSON.parse(l.slice(6))).at(-1);
    const g = done.grounding;
    //  what the capture holds: one objective handed, none named, the objective recited after the notice
    expect([g.directives, g.objectives, g.cited.directives, g.cited.objectives]).toEqual([0, 1, 0, 0]);
    expect(g.recited.objectives).toBe(1);
    await waitFor(() => expect(screen.getByTestId('ceo-grounding-cited').textContent).toBe(
      `handed 0 directives · 1 objective · the answer names 0 and 0 · recited as stored, not answered from: 0 and 1`
      + ` · the plan's items recited: ${g.recited.plan_items} · scope ${captured.scope}`));
    expect(screen.queryByTestId('ceo-withheld')).toBeNull();
  });

  it('says what the answer was made without, when the server says so', async () => {
    const said = 'Made up: this was answered without the platform\'s own plan.';
    const stream = captured.stream.replace('"grounding": {', `"grounding": {"withheld": ${JSON.stringify(said)}, `);
    expect(stream).not.toBe(captured.stream);
    vi.stubGlobal('fetch', vi.fn(async (url: string) => (url === CHAT
      ? { ok: true, status: 200, body: streamOf(stream), json: async () => ({}) }
      : { ok: false, status: 404, body: null, json: async () => ({ detail: `not served here: ${url}` }) })));
    render(<MemoryRouter><CEOChat /></MemoryRouter>);
    fireEvent.change(screen.getByPlaceholderText('Ask the AI CEO — priorities, the plan, the C-Suite…'), { target: { value: captured.ask } });
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }));
    await waitFor(() => expect(screen.getByTestId('ceo-withheld').textContent).toBe(said));
  });
});
