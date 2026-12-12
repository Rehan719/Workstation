// W1738 (merged round M23; FU-399 part 112, P3.30) — the Cockpit's review-gates panel, rendered against the routes'
// own answers.
//
// test_t2b and test_w663 hold this panel by reading the page's source (the scans stay). Here the real cockpit is
// mounted on its Chief tab against what each route answered for an entity established through Genesis with its design
// stage gated (VSBCockpit.gates.fixture.json, captured by S/w1738_capture.py, never typed): what a pending gate holds
// is the server's list in its words, the gate's status is the server's, approving it says the server's answer and
// draws the gates read again, and a refused gates read is said as refused with the server's reason.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './VSBCockpit.gates.fixture.json';
import { VSBCockpit } from './VSBCockpit';

type Answer = { status: number; body: unknown };
const answers = captured.answers as Record<string, Answer>;
const VID = captured.vsb_id;
const GATES = `/api/v1/vsb/${VID}/review-gates`;
const axiosRefusal = (status: number, data: unknown) =>
  Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });

function serve(o: { refused?: boolean } = {}) {
  let decided = false;
  vi.spyOn(axios, 'get').mockImplementation(async (url: string, config?: { params?: unknown; validateStatus?: unknown }) => {
    const key = config?.params ? `${url}?${new URLSearchParams(config.params as Record<string, string>).toString()}` : url;
    const a = key === GATES && o.refused ? captured.gates_refused
      : key === GATES && decided ? captured.gates_after
      : answers[key] ?? { status: 404, body: { detail: `not served here: ${key}` } };
    if (a.status >= 400 && !config?.validateStatus) throw axiosRefusal(a.status, a.body);
    return { status: a.status, data: a.body };
  });
  const post = vi.spyOn(axios, 'post').mockImplementation(async (url: string) => {
    if (url === `${GATES}/design/decision`) { decided = true; return { status: captured.decided.status, data: captured.decided.body }; }
    throw axiosRefusal(404, { detail: `not served here: ${url}` });
  });
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: false, status: 404, statusText: 'Not Found', json: async () => ({ detail: `not served here: ${url}` }) })));
  return { post };
}

const mount = () => render(<MemoryRouter initialEntries={['/cockpit?tab=chief']}><VSBCockpit /></MemoryRouter>);
const gates = answers[GATES].body as { holds: string[]; holds_basis?: string; statuses: { stage: string; gated: boolean; status: string }[] };

describe('the Cockpit\'s review gates say what a gate holds and its status in the server\'s words (M23: W1738)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('a pending gate: what it holds is the server\'s list, with its basis, and its status is the server\'s', async () => {
    serve();
    mount();
    await waitFor(() => expect(screen.getByTestId('cockpit-gate-holds').textContent).toContain(gates.holds.map(String).join(' · ')));
    expect(gates.holds.length).toBeGreaterThan(3);
    if (gates.holds_basis) expect(screen.getByTestId('cockpit-gate-holds').textContent).toContain(gates.holds_basis);
    expect(screen.getByTestId('cockpit-review-gates').textContent).not.toContain('the list was not returned with this response');
    const pending = gates.statuses.filter(g => g.gated);
    expect(pending.map(g => g.status)).toEqual(['pending']);
    expect(screen.getAllByTestId('cockpit-gate-status').map(e => e.textContent)).toEqual(
      pending.map(g => `${g.status} — blocks every mover listed above`));
  });

  it('approving it says the server\'s answer and draws the gates read again', async () => {
    const { post } = serve();
    mount();
    fireEvent.click(await screen.findByTestId('cockpit-gate-approve'));
    //  W1798 (G14): the gate is decided on the decision card, which recommends nothing
    expect(screen.getByTestId('ask-none-recommended')).toBeTruthy();
    expect(post).not.toHaveBeenCalledWith(`${GATES}/design/decision`, expect.anything());
    fireEvent.click(screen.getByTestId('ask-choose-approve'));
    const d = captured.decided.body as { status: string; entity_status?: string };
    await waitFor(() => expect(screen.getByTestId('cockpit-gate-message').textContent).toBe(
      `design: ${d.status}. The entity now reads "${d.entity_status ?? 'status not returned'}".`));
    expect(post).toHaveBeenCalledWith(`${GATES}/design/decision`, { decision: 'approve' });
    const after = captured.gates_after.body as { statuses: { gated: boolean; status: string }[] };
    expect(after.statuses.filter(g => g.gated).map(g => g.status)).toEqual(['approved']);
    await waitFor(() => expect(screen.getAllByTestId('cockpit-gate-status').map(e => e.textContent)).toEqual(['approved']));
    expect(screen.queryByTestId('cockpit-gate-approve')).toBeNull();
  });

  it('a refused gates read is said as refused, with the server\'s reason, and no panel is drawn', async () => {
    serve({ refused: true });
    mount();
    const why = String((captured.gates_refused.body as { detail: string }).detail);
    await waitFor(() => expect(screen.getByTestId('cockpit-gate-message').textContent).toBe(`Review gates could not be read: ${why}`));
    expect(screen.queryByTestId('cockpit-review-gates')).toBeNull();
  });
});
