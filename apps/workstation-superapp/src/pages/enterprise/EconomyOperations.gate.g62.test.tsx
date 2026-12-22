// G62 (FU-2429) - the economy page's words for the gate's refusals. W3201 made a transfer whose constitutional gate
// cannot answer a refusal (a 503 that debits nothing, marked X-Transfer-Refused-By: gate) and retired two statuses
// the page still drew: 'ungated_bypass_logged' (no transfer now runs ungated) and 'allowed_action_retried' (the retry
// runs inside the gate and answers the gate's own status with retried_inside_gate). The answers here are made up in
// the routes' shapes (agentic_core/api/economy.py: the 503's headers and the posted transfer's governance); the
// captured fixture's posted transfer is reused for the transfer's own fields.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './EconomyOperations.transfers.fixture.json';
import { TransferPanel } from './EconomyOperations';

type Answer = { status: number; body: any; headers?: Record<string, string> };
const c = captured as unknown as Record<string, any> & { entities: { vsb_id: string; name: string }[] };
const [A, B] = c.entities.map(e => e.vsb_id);
const SENTENCE = 'Refused: the constitutional gate could not be reached (G62MadeUpError), so this transfer did not run. '
  + 'This attempt debited nothing; any approval it spent was given back — try again once the gate answers.';

function serve(transfer: Answer) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = String(init?.method ?? 'GET').toUpperCase();
    let a: Answer | undefined;
    if (method === 'POST' && url === '/api/v1/economy/transfer') a = transfer;
    else if (url.startsWith('/api/v1/economy/transfers/open')) a = c.open_after;
    else if (url.startsWith('/api/v1/economy/transfers/intake-sources')) a = c.intake_sender;
    a = a ?? { status: 404, body: { detail: `not served in this test: ${method} ${url}` } };
    const h = Object.fromEntries(Object.entries(a.headers ?? {}).map(([k, v]) => [k.toLowerCase(), v]));
    return { ok: a.status < 400, status: a.status, statusText: '', headers: { get: (k: string) => h[k.toLowerCase()] ?? null },
      json: async () => a!.body };
  }));
}

async function send() {
  fireEvent.change(screen.getByLabelText('transfer receiver'), { target: { value: B } });
  fireEvent.change(screen.getByLabelText('transfer amount'), { target: { value: '5' } });
  const go = screen.getByRole('button', { name: /^Transfer/ });
  await waitFor(() => expect((go as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(go);
}

describe('G62 - the economy page says the gate\'s refusals in their own words', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('a transfer the gate could not judge is said as the gate\'s refusal, in the route\'s sentence, not stranded', async () => {
    serve({ status: 503, body: { detail: SENTENCE },
      headers: { 'X-Transfer-Id': 'xfer-g62made', 'X-Transfer-Debited': 'false', 'X-Transfer-Refused-By': 'gate' } });
    render(<TransferPanel fromVsb={A} entities={c.entities} />);
    await send();
    const box = await screen.findByTestId('transfer-gate-refused');
    expect(box.textContent?.trim()).toBe(`Refused by the constitutional gate${SENTENCE}`);
    expect(screen.queryByTestId('transfer-stranded')).toBeNull();
  });

  it('another 503 (a stranded debit) is not said as the gate\'s', async () => {
    serve(c.stranded);
    render(<TransferPanel fromVsb={A} entities={c.entities} />);
    await send();
    await waitFor(() => expect(screen.getByText(c.stranded.body.detail, { exact: false })).toBeTruthy());
    expect(screen.queryByTestId('transfer-gate-refused')).toBeNull();
  });

  it('a transfer retried inside the gate is said so, and the retired statuses draw nothing', async () => {
    const posted = c.third_transfer.body;
    for (const [gov, said] of [
      [{ status: 'allowed', retried_inside_gate: true, first_attempt_error: 'G62MadeUpError: x' }, true],
      [{ status: 'ungated_bypass_logged' }, false],
      [{ status: 'allowed_action_retried' }, false],
    ] as const) {
      serve({ status: 200, body: { ...posted, governance: gov } });
      const { unmount } = render(<TransferPanel fromVsb={A} entities={c.entities} />);
      await send();
      await screen.findByText(/Transfer posted/);
      expect(!!screen.queryByTestId('transfer-retried-inside-gate')).toBe(said);
      expect(screen.queryByText(/ran ungated/)).toBeNull();
      expect(screen.queryByText(/outside the gate/)).toBeNull();
      unmount();
      vi.unstubAllGlobals();
    }
  });
});
