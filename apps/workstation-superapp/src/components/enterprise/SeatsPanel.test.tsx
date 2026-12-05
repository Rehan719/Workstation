// W1800 (merged round M11; P5.8 clause 1) - an entity's seats, rendered against the seats route's own answers
// (SeatsPanel.fixture.json, captured by S/w1800_capture.py on a fresh store with made-up accounts): a vacant seat reads
// "vacant", a platform resource says it is one, a person's seat shows the label and "not verified", the boundary
// sentence is drawn, and a refusal or a held read is said in the server's own words.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './SeatsPanel.fixture.json';
import { SeatsPanel } from './SeatsPanel';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });

function serve(reads: Reply[], writes: Reply[] = []) {
  const sent: { url: string; method: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    if (method !== 'GET') sent.push({ url, method, body: JSON.parse(String(init?.body ?? 'null')) });
    const r = method !== 'GET' ? (writes.shift() ?? ok({})) : (reads.length > 1 ? reads.shift()! : reads[0]);
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return sent;
}

describe("SeatsPanel, rendered against the seats route's own answers", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws a vacant seat as vacant, a platform resource as one, and the boundary sentence', async () => {
    serve([ok(captured.signed_out)]);
    render(<SeatsPanel vsbId={captured.vsb_id} />);
    const vacant = captured.signed_out.seats.find(s => s.fill.kind === 'none')!;
    const platform = captured.signed_out.seats.find(s => s.fill.kind === 'platform_resource')!;
    await waitFor(() => expect(screen.getByTestId(`seat-${vacant.seat_id}`).textContent).toContain('vacant'));
    expect(screen.getByTestId(`seat-${vacant.seat_id}`).textContent).not.toContain('platform resource');
    expect(screen.getByTestId(`seat-${platform.seat_id}`).textContent).toContain(platform.fill.said);
    expect(screen.getByTestId('seats-boundary').textContent).toBe(captured.signed_out.boundary);
    expect(screen.getByTestId('seats-vacant-count').textContent).toContain(`${captured.signed_out.vacant} of`);
  });

  it("shows a person's seat with its label and 'not verified'", async () => {
    serve([ok(captured.filled)]);
    render(<SeatsPanel vsbId={captured.vsb_id} />);
    const person = captured.filled.seats.find(s => s.fill.kind === 'person')!;
    await waitFor(() => expect(screen.getByTestId(`seat-${person.seat_id}`).textContent).toContain(person.fill.label!));
    expect(screen.getByTestId(`seat-${person.seat_id}`).textContent).toContain('entered by a person, not verified');
  });

  it("says the server's refusal when a person is put in a seat with sign-in off, and sends the label only", async () => {
    const sent = serve([ok(captured.signed_out)], [{ status: 409, body: { detail: captured.refused_signed_out } }]);
    render(<SeatsPanel vsbId={captured.vsb_id} />);
    await screen.findByTestId('seats-boundary');
    fireEvent.change(screen.getByLabelText('Seat'), { target: { value: 'dir_finance' } });
    fireEvent.change(screen.getByLabelText('Display label'), { target: { value: 'Made-up Person One' } });
    fireEvent.click(screen.getByText('Put a person in this seat'));
    await waitFor(() => expect(screen.getByTestId('seats-refused').textContent).toContain(captured.refused_signed_out));
    expect(sent).toEqual([{ url: `/api/v1/people/${captured.vsb_id}/seats/dir_finance/fill`, method: 'PUT',
      body: { kind: 'person', label: 'Made-up Person One' } }]);
  });

  it('says a held read in the hold\'s own words and draws no seats', async () => {
    serve([{ status: 423, body: { detail: captured.held } }]);
    render(<SeatsPanel vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('seats-unread').textContent).toContain(captured.held));
    expect(screen.queryByTestId('seats-boundary')).toBeNull();
  });
});
