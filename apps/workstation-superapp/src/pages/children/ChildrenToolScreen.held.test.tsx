// W1976 (found-row round F06, part 3; test_w1813_'s scan) - every children's tool is held on a screen that says why.
// The shared screen every children's tool draws through (ChildrenToolScreen, read by useTool) is rendered against the
// route's own held answer (ChildrenScreens.fixture.json, captured by w1728_capture.py; the 423 the pack's gate answers
// while no dated release record names it). Held, the screen draws the gate's own sentence and nothing of the tool.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ChildrenScreens.fixture.json';
import { ChildrenToolScreen, Screened, useTool } from './ChildrenToolScreen';

type Answer = { url: string; status: number; body: unknown };

function serve(answers: Answer[]) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const a = answers.find(x => x.url === url) ?? { url, status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
}

function Tool({ url }: { url: string }) {
  const [read] = useTool<Screened>(url);
  return <ChildrenToolScreen read={read}>{() => <p data-testid="children-tool-open">open</p>}</ChildrenToolScreen>;
}

describe('ChildrenToolScreen, held, rendered against the gate\'s own answer', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('a held tool is drawn as held, saying the gate\'s sentence and nothing of the tool', async () => {
    const held = captured.held.challenge;
    expect(held.status).toBe(423);      // the state this answer is in
    serve([held]);
    render(<Tool url={held.url} />);
    await waitFor(() => expect(screen.getByTestId('children-tool-held').textContent).toBe(held.body.detail));
    expect(screen.getByTestId('children-tool-held-said').textContent).toBe(held.body.detail);
    //  REVIEW (2026-12-05): nothing but the gate's sentence is on the page - no wording, step or control of the tool
    expect(document.body.textContent).toBe(held.body.detail);
    expect(screen.queryAllByRole('button')).toHaveLength(0);
    expect(screen.queryByTestId('children-tool-open')).toBeNull();
    expect(screen.queryByTestId('children-tool-refused')).toBeNull();
  });

  it('G168 a tool refused for another reason says that reason, in an alert, and draws nothing of the tool', async () => {
    const held = captured.held.challenge;
    serve([{ ...held, status: 403, body: { detail: 'made-up: not for this account' } }]);
    render(<Tool url={held.url} />);
    await waitFor(() => expect(screen.getByTestId('children-tool-refused').textContent).toBe('Failed (HTTP 403): made-up: not for this account'));
    expect(screen.queryByTestId('children-tool-open')).toBeNull();
  });
});
