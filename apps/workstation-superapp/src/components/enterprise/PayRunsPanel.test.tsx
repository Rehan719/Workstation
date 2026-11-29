// W1801 (merged round M11; P5.8 clause 2) - an entity's virtual pay runs, rendered against the pay-runs route's own
// answers (PayRunsPanel.fixture.json, captured by S/w1800_capture.py on a fresh store with made-up accounts): the three
// sentences (pays nobody; nothing statutory computed; a real payroll needs a provider and an accountant) and the hold
// are drawn from the answer, the amounts sent are the ones typed, and a refusal is said in the server's words.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './PayRunsPanel.fixture.json';
import { PayRunsPanel } from './PayRunsPanel';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });

function serve(reads: Reply[], writes: Reply[] = []) {
  const sent: { url: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const post = init?.method === 'POST';
    if (post) sent.push({ url, body: JSON.parse(String(init?.body ?? 'null')) });
    const r = post ? (writes.shift() ?? ok({})) : (reads.length > 1 ? reads.shift()! : reads[0]);
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return sent;
}

describe("PayRunsPanel, rendered against the pay-runs route's own answers", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws the three sentences from the answer, and no form when no person holds a seat', async () => {
    serve([ok(captured.no_seats)]);
    render(<PayRunsPanel vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('pay-runs-said').textContent).toContain(captured.no_seats.said[0]));
    for (const s of captured.no_seats.said) expect(screen.getByTestId('pay-runs-said').textContent).toContain(s);
    expect(screen.getByTestId('pay-runs-no-seats')).toBeTruthy();
  });

  it('sends the amounts typed, then draws the run held at Change Control with its note', async () => {
    const sent = serve([ok(captured.with_seats), ok(captured.after_compose)], [ok(captured.composed)]);
    render(<PayRunsPanel vsbId={captured.vsb_id} />);
    for (const ln of captured.compose_request.lines) {
      const seat = captured.with_seats.payable_seats.find(s => s.seat_id === ln.seat_id)!;
      const input = await screen.findByLabelText(`Amount in WST for ${seat.title}`);
      fireEvent.change(input, { target: { value: String(ln.amount_wst) } });
    }
    fireEvent.click(screen.getByText('Compose a pay run'));
    const id = `pay-run-${captured.composed.run_id}`;
    await waitFor(() => expect(screen.getByTestId(id).textContent).toContain(captured.composed.note));
    expect(screen.getByTestId(id).textContent).toContain('held');
    expect(screen.getByTestId(id).textContent).toContain(captured.composed.cca_id);
    expect(sent).toEqual([{ url: `/api/v1/people/${captured.vsb_id}/pay-runs`, body: captured.compose_request }]);
  });

  it("says a run the reserve cannot cover in the server's words", async () => {
    serve([ok(captured.with_seats)], [{ status: 409, body: { detail: captured.refused_cover } }]);
    render(<PayRunsPanel vsbId={captured.vsb_id} />);
    const seat = captured.with_seats.payable_seats[0];
    fireEvent.change(await screen.findByLabelText(`Amount in WST for ${seat.title}`), { target: { value: '401' } });
    fireEvent.click(screen.getByText('Compose a pay run'));
    await waitFor(() => expect(screen.getByTestId('pay-runs-refused').textContent).toContain(captured.refused_cover));
  });

  it('draws a released run with its note, and the approver sentence with sign-in off', async () => {
    serve([ok(captured.signed_out)]);
    render(<PayRunsPanel vsbId={captured.vsb_id} />);
    const run = captured.signed_out.runs[0];
    await waitFor(() => expect(screen.getByTestId(`pay-run-${run.run_id}`).textContent).toContain(run.note));
    expect(screen.getByTestId(`pay-run-${run.run_id}`).textContent).toContain('released');
    expect(screen.getByTestId('pay-runs-approver').textContent).toBe(captured.signed_out.approver);
    expect(screen.queryByText('Ask for its release')).toBeNull();
  });
});
