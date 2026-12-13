// G30 (W1805, P5.9 clause 5) - what has been asked for, rendered against the funding route's own answers
// (EntityBooksView.fixture.json, captured by scripts/round_tools/captures/g30_books_capture.py): each record with its
// source's address and the date it was read, its state, interest as declared and permissibility NOT ASSESSED; only the
// next states are offered, "received" never; an Owner's act sends its date; a refusal in the server's words.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './EntityBooksView.fixture.json';
import { FundingPanel } from './FundingPanel';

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

describe("FundingPanel, rendered against the funding route's own answers", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws each record as the server says it, and offers only the next state, never received', async () => {
    serve(captured.funding);
    render(<FundingPanel vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('funding-said').textContent).toBe(captured.funding.said));
    expect(screen.getByTestId('funding-received-said').textContent).toBe(captured.funding.received_said);
    const rec = captured.funding.records[0];
    expect(screen.getByTestId('funding-state').textContent).toBe(rec.state);
    expect(screen.getByTestId('funding-permissibility').textContent).toBe(rec.permissibility);
    expect(screen.getByTestId('funding-record').textContent).toContain(`${rec.source.address}, read on ${rec.source.read_on}`);
    const offered = screen.queryAllByTestId(/^funding-move-/).map(b => b.getAttribute('data-testid'));
    expect(offered).toEqual((captured.funding.next[rec.state as 'need_identified']).map(s => `funding-move-${s}`));
    expect(screen.queryByTestId('funding-move-received')).toBeNull();
  });

  it('sends a new record as typed, and a refusal is drawn in the server\'s words', async () => {
    const sent = serve(captured.funding, [{ status: 200, body: {} }, { status: 409, body: captured.refused_received }]);
    render(<FundingPanel vsbId={captured.vsb_id} />);
    const r = captured.create_request;
    fireEvent.change(await screen.findByTestId('funding-need'), { target: { value: r.need } });
    fireEvent.change(screen.getByTestId('funding-source-name'), { target: { value: r.source.name } });
    fireEvent.change(screen.getByTestId('funding-source-address'), { target: { value: r.source.address } });
    fireEvent.change(screen.getByTestId('funding-source-read_on'), { target: { value: r.source.read_on } });
    fireEvent.click(screen.getByTestId('funding-create'));
    await waitFor(() => expect(sent.length).toBe(1));
    expect(sent[0]).toEqual({ url: `/api/v1/economy/${captured.vsb_id}/funding`, body: r });
    fireEvent.click(screen.getAllByTestId(/^funding-move-/)[0]);
    await waitFor(() => expect(screen.getByTestId('funding-refused').textContent).toContain(
      captured.refused_received.detail.message));
  });
});
