// W1813 (P5.21 clause 4) - the PrivateReflection screen, rendered against its route's own answers. Held, the screen draws the gate's
// sentence from the route's 423 and nothing else; open (in a test process only), the tool in the route's own words.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ChildrenScreens.fixture.json';
import { PrivateReflection } from './PrivateReflection';

type Answer = { url: string; status: number; body: unknown };

//  each route as it answered (ChildrenScreens.fixture.json, captured by w1728_capture.py: held with sign-in on, the
//  pack approved and no Owner release; open with the gate opened in that test process only; the verse text made-up
//  tokens), served by its address; anything else is 404
function serve(answers: Answer[]) {
  const sent: { url: string; method: string; body?: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, method: init?.method ?? 'GET', body: init?.body });
    const a = answers.find(x => x.url === url) ?? { url, status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}

const HELD = captured.held.reflection;
const OPEN = captured.open.reflection;
const mount = () => render(<MemoryRouter initialEntries={['/children/private-reflection']}><PrivateReflection /></MemoryRouter>);

describe('the PrivateReflection screen, held behind the gate and in its route\'s words when open', () => {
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

  it('open, draws the tool as a child would meet it, in the route\'s own words', async () => {
    serve([OPEN]);
    mount();
    const s = OPEN.body.screen;
    await waitFor(() => expect(screen.getByTestId('children-tool-name').textContent).toBe(s.name));
    expect(screen.getByTestId('children-tool-run-by').textContent).toBe(s.run_by);
    expect([...screen.getByTestId('children-tool-steps').querySelectorAll('li')].map(li => li.textContent)).toEqual(s.steps);
    expect(screen.getByTestId('children-tool-arabic-from').textContent).toBe(s.arabic_from);
    expect(screen.queryByTestId('children-tool-held')).toBeNull();
  });

  it('shows the approved prompt in its exact words, and sends nothing the child writes', async () => {
    const sent = serve([OPEN]);
    mount();
    const w = OPEN.body.screen.wording;
    await waitFor(() => expect(screen.getByTestId('reflection-prompt').textContent).toBe(OPEN.body.prompts[0].text));
    fireEvent.change(screen.getByLabelText(w[0]), { target: { value: 'w1813 made up: what a child might write' } });
    expect(screen.getByText(w[1])).toBeTruthy();
    expect(sent).toEqual([{ url: OPEN.url, method: 'GET', body: undefined }]);
  });

  it('G168 with no approved prompt, says why none is shown and puts nothing in its place', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    serve([{ ...OPEN, body: { ...OPEN.body, prompts: [], not_shown: 1 } }]);
    mount();
    await waitFor(() => expect(screen.getByTestId('reflection-none').textContent).toBe(OPEN.body.not_shown_basis));
    expect(screen.queryByTestId('reflection-prompt')).toBeNull();
  });
});
