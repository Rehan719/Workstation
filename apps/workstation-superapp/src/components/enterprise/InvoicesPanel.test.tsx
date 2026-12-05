// W1804 (P5.9 clause 2) - an entity's invoices and bills, rendered against the invoice routes' own answers
// (InvoicesPanel.fixture.json, captured on a fresh store with two made-up registered entities, sign-in off): the
// issuer approves its draft, the payer settles its bill (held at Change Control, then settled), each invoice reads its
// state as the server says, the sign-in-off sentence is drawn, and the fields typed are the ones sent.
// Capture (W1769): InvoicesPanel.fixture.json - its capture script is not kept; how it was captured: W1804 (merged
// round M28; lane L, P5.9 clause 2): InvoicesPanel.fixture.json captured from the invoice routes' own answers on a
// fresh store with two made-up registered entities, sign-in off: an invoice raised, approved, its settlement held
// at Change Control, approved there and settled, and the listing after. Its capture script is not kept in the tree:
// the lane captured it on the Owner's own computer and the script was not carried into the tree at integration.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './InvoicesPanel.fixture.json';
import { InvoicesPanel } from './InvoicesPanel';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });

function serve(reads: Reply[], writes: Reply[] = []) {
  const sent: { url: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const post = init?.method === 'POST';
    if (post) sent.push({ url, body: init?.body ? JSON.parse(String(init.body)) : null });
    const r = post ? (writes.shift() ?? ok({})) : (reads.length > 1 ? reads.shift()! : reads[0]);
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return sent;
}

const id = captured.raised.invoice_id;

describe("InvoicesPanel, rendered against the invoice routes' own answers", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('the issuer approves its draft, and the approval and the sign-in-off sentence are said as the server says', async () => {
    const sent = serve([ok(captured.issuer_draft), ok(captured.issuer_draft)], [ok(captured.approved)]);
    render(<InvoicesPanel vsbId={captured.issuer} />);
    await waitFor(() => expect(screen.getByTestId(`invoice-reads-${id}`).textContent).toBe(
      `Reads: draft — ${captured.issuer_draft.invoices[0].reads_basis}`));
    expect(screen.queryByTestId(`invoice-settle-${id}`)).toBeNull();
    fireEvent.click(screen.getByTestId(`invoice-approve-${id}`));
    await waitFor(() => expect(screen.getByTestId('invoice-said').textContent).toBe(captured.approved.note));
    expect(screen.getByTestId('invoice-approver-said').textContent).toBe(captured.approved.approver_said);
    expect(sent).toEqual([{ url: `/api/v1/economy/invoices/${id}/approve`, body: null }]);
  });

  it('the payer settles its bill: held at Change Control first, read as held', async () => {
    const sent = serve([ok(captured.payer_approved), ok(captured.payer_held)], [ok(captured.held)]);
    render(<InvoicesPanel vsbId={captured.payer} />);
    fireEvent.click(await screen.findByTestId(`invoice-settle-${id}`));
    await waitFor(() => expect(screen.getByTestId('invoice-said').textContent).toBe(captured.held.note));
    await waitFor(() => expect(screen.getByTestId(`invoice-reads-${id}`).textContent).toBe(
      `Reads: settlement_held — ${captured.payer_held.invoices[0].reads_basis}`));
    expect(sent).toEqual([{ url: `/api/v1/economy/invoices/${id}/settle`, body: null }]);
  });

  it('a settled bill reads settled from its posting, and offers no second settlement', async () => {
    serve([ok(captured.payer_settled)]);
    render(<InvoicesPanel vsbId={captured.payer} />);
    await waitFor(() => expect(screen.getByTestId(`invoice-reads-${id}`).textContent).toBe(
      `Reads: settled — ${captured.payer_settled.invoices[0].reads_basis}`));
    expect(screen.queryByTestId(`invoice-settle-${id}`)).toBeNull();
    expect(screen.getByTestId('invoices-settled-from').textContent).toBe(
      `${captured.payer_settled.settled_from}. VAT: ${captured.payer_settled.vat}.`);
  });

  it('raising sends the fields typed, and a party not on the roster is refused in the server\'s words', async () => {
    const req = captured.third_party_request;
    const sent = serve([ok(captured.issuer_draft)], [{ status: 409, body: captured.third_party }]);
    render(<InvoicesPanel vsbId={captured.issuer} />);
    fireEvent.change(await screen.findByTestId('invoice-payer'), { target: { value: req.payer_vsb } });
    fireEvent.change(screen.getByTestId('invoice-number'), { target: { value: req.number } });
    fireEvent.change(screen.getByTestId('invoice-description'), { target: { value: req.lines[0].description } });
    fireEvent.change(screen.getByTestId('invoice-amount'), { target: { value: String(req.lines[0].amount_wst) } });
    fireEvent.click(screen.getByTestId('invoice-raise'));
    await waitFor(() => expect(screen.getByTestId('invoice-refused').textContent).toBe(
      `Failed (HTTP 409): ${captured.third_party.detail}`));
    expect(sent).toEqual([{ url: '/api/v1/economy/invoices', body: req }]);
  });
});
