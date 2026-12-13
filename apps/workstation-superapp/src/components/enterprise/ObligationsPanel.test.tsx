// G30 (W1805, P5.9 clause 4) - what is owed, and when, rendered against the obligations route's own answers
// (EntityBooksView.fixture.json, captured by scripts/round_tools/captures/g30_books_capture.py): the Owner's entries
// with their sources and labels, the approved unsettled bill, the fixed sentence, an amount sent in whole pence read
// from its text, and a refusal in the server's words.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './EntityBooksView.fixture.json';
import { ObligationsPanel, pence } from './ObligationsPanel';

type Reply = { status: number; body: unknown };
function serve(read: unknown, writes: Reply[] = []) {
  const sent: { url: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === 'POST') {
      sent.push({ url, body: JSON.parse(String(init.body ?? 'null')) });
      const r = writes.shift() ?? { status: 200, body: {} };
      return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
    }
    return { ok: true, status: 200, statusText: '', json: async () => read };
  }));
  return sent;
}

describe("ObligationsPanel, rendered against the obligations route's own answers", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws each entry with its source, its date read and its label, the bill, and the fixed sentence', async () => {
    serve(captured.obligations);
    render(<ObligationsPanel vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('obligations-said').textContent).toBe(captured.obligations.said));
    const rows = screen.getAllByTestId('obligation-entry');
    expect(rows.length).toBe(captured.obligations.entries.length);
    captured.obligations.entries.forEach((e, i) => {
      expect(rows[i].textContent).toContain(`${e.due_on}: ${e.what}`);
      expect(rows[i].textContent).toContain(`${e.amount_shown} (${e.label})`);
      expect(rows[i].textContent).toContain(`read on ${e.source_read_on}`);
    });
    const bills = screen.getAllByTestId('obligation-bill');
    expect(bills.length).toBe(captured.obligations.bills.length);
    expect(bills[0].textContent).toContain(captured.obligations.bills[0].due_said);
  });

  it('sends an amount typed in pounds as whole pence, read from its text', async () => {
    const sent = serve(captured.obligations, [{ status: 200, body: captured.entered }]);
    render(<ObligationsPanel vsbId={captured.vsb_id} />);
    const r = captured.enter_request;
    for (const [k, v] of Object.entries({ what: r.what, to_whom: r.to_whom, due_on: r.due_on, source: r.source,
      source_read_on: r.source_read_on, amount: '1,250.50' })) {
      fireEvent.change(await screen.findByTestId(`obligation-${k}`), { target: { value: v } });
    }
    fireEvent.click(screen.getByTestId('obligation-enter'));
    await waitFor(() => expect(sent.length).toBe(1));
    expect(sent[0]).toEqual({ url: `/api/v1/economy/${captured.vsb_id}/obligations`, body: r });
    expect(pence('0.1')).toBe(10);
    expect(pence('12.345')).toBeNull();
    expect(pence('1e3')).toBeNull();
  });

  it("draws a refusal in the server's words", async () => {
    serve(captured.obligations, [{ status: 422, body: captured.refused_field }]);
    render(<ObligationsPanel vsbId={captured.vsb_id} />);
    fireEvent.change(await screen.findByTestId('obligation-what'), { target: { value: 'x' } });
    fireEvent.click(screen.getByTestId('obligation-enter'));
    await waitFor(() => expect(screen.getByTestId('obligation-refused').textContent).toContain(
      captured.refused_field.detail.message));
  });
});
