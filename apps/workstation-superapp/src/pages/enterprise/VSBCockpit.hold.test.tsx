// W1976e (F06, part 5) - a cycle the cockpit runs that is HELD says so where the latest cycle would be (W503, FU-059: a
// 200 whose cycle is null, with the governance answer saying why, once rendered as nothing at all). The cockpit is
// mounted on its economy tab against what its routes answered on a fresh store (VSBCockpit.hold.fixture.json, captured
// by w1976e_cockpit_capture.py): a made-up entity established through Genesis, opened as the cockpit opens it; a cycle
// run by the cockpit's own button on a revenue above the economy's materiality line, as the route answered it (held for
// a person's decision at Change Control); and the ledger the cockpit reads again after it. Virtual WST.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './VSBCockpit.hold.fixture.json';
import { VSBCockpit } from './VSBCockpit';

type Answer = { status: number; body: any; request?: { vsb_id: string; revenue: number } };
const answers = captured.answers as unknown as Record<string, Answer>;
const cycle = captured.cycle as unknown as Answer;
const after = captured.ledger_after as unknown as Answer;
const VID = captured.vsb_id;
const axiosRefusal = (status: number, data: unknown) =>
  Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });

function serve() {
  const asked: unknown[] = [];
  let ran = false;
  vi.spyOn(axios, 'get').mockImplementation(async (url: string, config?: { params?: unknown; validateStatus?: unknown }) => {
    const key = config?.params ? `${url}?${new URLSearchParams(config.params as Record<string, string>).toString()}` : url;
    const a = (ran && key === `/api/v1/economy/ledger/${VID}` ? after : undefined) ?? answers[key]
      ?? { status: 404, body: { detail: `not served here: ${key}` } };
    if (a.status >= 400 && !config?.validateStatus) throw axiosRefusal(a.status, a.body);
    return { status: a.status, data: a.body };
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string, body?: unknown) => {
    if (url !== '/api/v1/economy/cycle') throw axiosRefusal(404, { detail: `not served here: ${url}` });
    asked.push(body);
    ran = true;
    return { status: cycle.status, data: cycle.body };
  });
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: false, status: 404, statusText: 'Not Found', json: async () => ({ detail: `not served here: ${url}` }) })));
  return asked;
}

describe('VSBCockpit, a cycle that was held', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('a held cycle says no cycle ran, the hold and the server\'s reason, and that nothing was distributed', async () => {
    const asked = serve();
    render(<MemoryRouter initialEntries={['/cockpit?tab=economy']}><VSBCockpit /></MemoryRouter>);
    fireEvent.change(await screen.findByLabelText('Revenue for this economic cycle in virtual WST'),
      { target: { value: String(cycle.request!.revenue) } });
    fireEvent.click(screen.getByRole('button', { name: /Run economic cycle/ }));
    const gov = cycle.body.governance;
    expect([cycle.status, cycle.body.cycle, gov.status]).toEqual([200, null, 'held_for_change_control']);
    await waitFor(() => expect(screen.getByTestId('cockpit-cycle-hold').textContent).toBe(
      `No cycle ranThe cycle was held: ${gov.status} — ${gov.note}`
      + 'Nothing was distributed and nothing was posted to the books. Recognised revenue stays pending.'));
    expect(screen.queryByText('Latest metabolic cycle')).toBeNull();
    expect(asked).toEqual([cycle.request]);
  });
});
