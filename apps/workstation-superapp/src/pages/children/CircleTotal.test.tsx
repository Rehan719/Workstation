// W1815 (merged round M36; P5.21 clause 4, tool 6) - the CircleTotal screen, rendered against its route's own answers
// (CircleTotal.fixture.json, captured by scripts/round_tools/captures/w1814_capture.py: held with sign-in on, the pack
// approved and no Owner release; open with the gate opened in that test process only, a made-up circle of three
// numbered children). Held, the screen draws the gate's sentence and nothing else; open, the circle's own total in the
// route's sentences beside its earlier weeks, and nothing of any one child.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './CircleTotal.fixture.json';
import { CircleTotal } from './CircleTotal';

type Answer = { url: string; status: number; body: unknown };

function serve(answers: Answer[]) {
  const sent: { url: string; method: string }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, method: init?.method ?? 'GET' });
    const a = answers.find(x => x.url === url) ?? { url, status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}

const HELD = captured.held;
const OPEN = captured.open;
const mount = () => render(<MemoryRouter initialEntries={['/children/circle-total']}><CircleTotal /></MemoryRouter>);

describe('the CircleTotal screen, held behind the gate and in its route\'s words when open', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('held, draws only the gate\'s sentence, as the route\'s 423 said it', async () => {
    const sent = serve([HELD]);
    mount();
    await waitFor(() => expect(screen.getByTestId('children-tool-held-said').textContent).toBe(HELD.body.detail));
    expect(HELD.status).toBe(423);
    expect(document.body.textContent).toBe(HELD.body.detail);
    expect(screen.queryByTestId('children-tool-open')).toBeNull();
    expect(screen.queryAllByRole('button')).toHaveLength(0);
    expect(sent.map(s => s.url)).toEqual([HELD.url]);
  });

  it('open, says the circle\'s own total in the route\'s sentences, beside the circle\'s earlier weeks', async () => {
    const sent = serve([OPEN]);
    mount();
    const b = OPEN.body;
    await waitFor(() => expect(screen.getAllByTestId('circle-total-sentence').map(p => p.textContent)).toEqual(
      b.screen.sentences));
    expect(screen.getByTestId('children-tool-run-by').textContent).toBe(b.screen.run_by);
    expect(screen.getByTestId('circle-total-earlier-weeks').querySelectorAll('li')).toHaveLength(b.earlier_weeks.length);
    expect(b.this_week).toBe(2);
    expect(JSON.stringify(b)).not.toMatch(/"(child|rank|name_of|score)"/);
    expect(sent.map(x => x.method)).toEqual(['GET']);
  });
});
