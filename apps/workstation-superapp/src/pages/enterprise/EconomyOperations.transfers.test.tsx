// W1976f (F06, part 6) - the transfer panel, rendered against the transfer routes' own answers on a fresh store
// (EconomyOperations.transfers.fixture.json, captured by w1976f_transfers_capture.py: three made-up living entities,
// two senders funded by a cycle each; the third's transfer posted and the third then deregistered; a transfer whose
// receiver queue was busy, debited and not credited, and then completed through its own route; a transfer above the
// materiality line, held; and the sender's ledger torn). Each answer is the route's, in the order the panel asks:
// where the credits came from, with every credit from a sender not now registered flagged (W820, W1000); a debited
// transfer said stranded and completed once (W466); a held transfer sent to the Owner's decision in the Sovereign
// Sanctum (W464); and a check the ledger could not answer said, with a way to check again (W466).
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './EconomyOperations.transfers.fixture.json';
import { TransferPanel } from './EconomyOperations';

type Answer = { status: number; body: any; headers?: Record<string, string>; request?: any };
const c = captured as unknown as Record<string, Answer> & { entities: { vsb_id: string; name: string }[] };
const [A, B] = c.entities.map(e => e.vsb_id);
const OPEN = (v: string) => `/api/v1/economy/transfers/open?from_vsb=${v}`;
const INTAKE = (v: string) => `/api/v1/economy/transfers/intake-sources?vsb_id=${v}`;

//  each GET as captured; the check for debited transfers answers `open` until the panel has asked again (a completion
//  posted, or Check again pressed), then `after`; the transfer and the completion answer as they did
function serve(o: { open: Answer; after: Answer; transfer?: Answer }) {
  const sent: { url: string; body: unknown }[] = [];
  let moved = false;
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = String(init?.method ?? 'GET').toUpperCase();
    let a: Answer | undefined;
    if (method === 'POST') {
      sent.push({ url, body: JSON.parse(String(init?.body)) });
      if (url === '/api/v1/economy/transfer') a = o.transfer;
      else if (url.endsWith('/complete')) { a = c.complete; moved = true; }
    } else if (url === OPEN(A)) a = moved ? o.after : o.open;
    else if (url === INTAKE(A)) a = c.intake_sender;
    else if (url === INTAKE(B)) a = c.intake_receiver;
    a = a ?? { status: 404, body: { detail: `not served in this test: ${method} ${url}` } };
    const h = Object.fromEntries(Object.entries(a.headers ?? {}).map(([k, v]) => [k.toLowerCase(), v]));
    return { ok: a.status < 400, status: a.status, statusText: '', headers: { get: (k: string) => h[k.toLowerCase()] ?? null },
      json: async () => a!.body };
  }));
  return sent;
}

async function send(t: Answer) {
  fireEvent.change(screen.getByLabelText('transfer receiver'), { target: { value: t.request.to_vsb } });
  fireEvent.change(screen.getByLabelText('transfer amount'), { target: { value: String(t.request.amount) } });
  const go = screen.getByRole('button', { name: /^Transfer/ });
  await waitFor(() => expect((go as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(go);
}

describe('TransferPanel: stranded, completed, held and flagged transfers (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('says where the sender\'s credits came from, and a transfer the receiver never got is stranded and completed once', async () => {
    const sent = serve({ open: c.open, after: c.open_after, transfer: c.stranded });
    render(<TransferPanel fromVsb={A} entities={c.entities} />);
    await waitFor(() => expect(within(screen.getByTestId('transfer-intake-sources')).getByText(c.intake_sender.body.basis)).toBeTruthy());
    const xid = c.stranded.headers!['x-transfer-id'];
    const leg = c.open.body.open.find((l: any) => l.transfer_id === xid);
    await waitFor(() => expect(screen.getAllByTestId('transfer-stranded')).toHaveLength(1));
    expect(screen.getByTestId('transfer-stranded').textContent).toContain(`Transfer ${xid} (${leg.amount_wst.toLocaleString()} WST → ${leg.to_vsb}) debited ${A} but`);
    fireEvent.click(screen.getByTestId('transfer-complete'));
    await waitFor(() => expect(screen.getByTestId('transfer-complete-result').textContent).toBe(
      `Completed · ${xid} — ${c.complete.body.note}`));
    await waitFor(() => expect(screen.queryByTestId('transfer-stranded')).toBeNull());
    expect(sent).toEqual([{ url: `/api/v1/economy/transfers/${xid}/complete`, body: { from_vsb: A } }]);
  });

  it('a check the ledger could not answer says so, and offers to check again', async () => {
    const sent = serve({ open: c.open_unread, after: c.open_unread });
    render(<TransferPanel fromVsb={A} entities={c.entities} />);
    expect(c.open_unread.body.ledger_unreadable).toBe(true);
    await waitFor(() => expect(screen.getByTestId('transfer-open-error').textContent).toBe(
      'The ledger could not be read to check for debited transfers awaiting completion.Check again'));
    const asked = (vi.mocked(fetch).mock.calls as unknown[][]).filter(([u]) => u === OPEN(A)).length;
    fireEvent.click(screen.getByTestId('transfer-open-retry'));
    await waitFor(() => expect((vi.mocked(fetch).mock.calls as unknown[][]).filter(([u]) => u === OPEN(A)).length).toBe(asked + 1));
    expect(screen.getByTestId('transfer-open-retry').textContent).toBe('Check again');
    expect((screen.getByRole('button', { name: /^Transfer/ }) as HTMLButtonElement).disabled).toBe(true);
    expect(sent).toEqual([]);
  });

  it('a transfer above the materiality line is held and sent to the Owner\'s own decision in the Sovereign Sanctum', async () => {
    serve({ open: c.open_after, after: c.open_after, transfer: c.held });
    render(<TransferPanel fromVsb={A} entities={c.entities} />);
    await send(c.held);
    const g = c.held.body.governance;
    expect([c.held.body.transfer, g.status]).toEqual([null, 'held_for_change_control']);
    await waitFor(() => expect(screen.getByTestId('transfer-held-sanctum').textContent).toBe(
      `Change request: ${g.cca_id} — a material transfer is decided only by your explicit decision: decide it in the `
      + 'Governance hub\'s Sovereign Sanctum, then transfer again.'));
  });

  it('every credit from a sender that is not now a registered living entity is flagged on the receiver\'s panel', async () => {
    serve({ open: c.open_after, after: c.open_after });
    render(<TransferPanel fromVsb={B} entities={c.entities} />);
    const flagged = c.intake_receiver.body.credits.filter((x: any) => x.flag);
    await waitFor(() => expect(screen.getAllByTestId('transfer-intake-flagged')).toHaveLength(flagged.length));
    expect(screen.getAllByTestId('transfer-intake-flagged').map(e => e.textContent)).toEqual(
      flagged.map((x: any) => `${x.amount_wst} WST from ${x.sender}: ${x.flag}`));
    expect(flagged.length).toBe(c.intake_receiver.body.from_unregistered_now);
  });
});
