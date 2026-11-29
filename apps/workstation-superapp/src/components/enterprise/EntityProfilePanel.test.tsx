// W1803 (P5.9 clause 1) - an entity's financial profile, rendered against the profile route's own answers
// (EntityProfilePanel.fixture.json, captured on a fresh store with a made-up entity): each field not declared or
// declared by the Owner and not verified with its date, the status read from the roster (simulated, registered, not
// known), the template said as one, and a refused field in the server's words.
// Capture (W1769): EntityProfilePanel.fixture.json - its capture script is not kept; how it was captured: W1803
// (merged round M28; lane L, P5.9 clause 1): EntityProfilePanel.fixture.json captured from the profile route's own
// answers on a fresh store with a made-up entity: the profile with nothing declared, fields declared and read back,
// the status as the roster says, and a refused field in the server's words. Its capture script is not kept in the
// tree: the lane captured it on the Owner's own computer and the script was not carried into the tree at
// integration.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './EntityProfilePanel.fixture.json';
import { EntityProfilePanel } from './EntityProfilePanel';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });

function serve(reads: Reply[], writes: Reply[] = []) {
  const sent: { url: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const put = init?.method === 'PUT';
    if (put) sent.push({ url, body: JSON.parse(String(init?.body ?? 'null')) });
    const r = put ? (writes.shift() ?? ok({})) : (reads.length > 1 ? reads.shift()! : reads[0]);
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return sent;
}

describe("EntityProfilePanel, rendered against the profile route's own answers", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws every field not declared, the status from the roster and the template as a template', async () => {
    serve([ok(captured.empty)]);
    render(<EntityProfilePanel vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('entity-profile-status').textContent).toBe(
      `Status: ${captured.empty.status.status} — ${captured.empty.status.basis}.`));
    for (const k of Object.keys(captured.empty.fields)) {
      expect(screen.getByTestId(`entity-profile-field-${k}`).textContent).toContain(captured.empty.fields[k as 'legal_form'].said);
    }
    expect(screen.getByTestId('entity-profile-form').textContent).toContain(captured.empty.economic_form.said);
    expect(screen.getByTestId('entity-profile-form').textContent).toContain(captured.empty.economic_form.no_company_formed);
    expect(screen.getByTestId('entity-profile-not-held').textContent).toBe(captured.empty.not_held);
  });

  it('sends the value typed for the field chosen, and draws it declared by the Owner and not verified, with its date', async () => {
    const sent = serve([ok(captured.empty)], [ok(captured.declared)]);
    render(<EntityProfilePanel vsbId={captured.vsb_id} />);
    const [k, v] = Object.entries(captured.declare_request)[0];
    fireEvent.change(await screen.findByTestId('entity-profile-field'), { target: { value: k } });
    fireEvent.change(screen.getByTestId('entity-profile-value'), { target: { value: v } });
    fireEvent.click(screen.getByTestId('entity-profile-declare'));
    const f = captured.declared.fields.legal_form;
    await waitFor(() => expect(screen.getByText('Legal form:').closest('li')!.textContent).toBe(
      `Legal form: ${f.value} — ${f.said}, ${f.declared_at}`));
    expect(sent).toEqual([{ url: `/api/v1/economy/${captured.vsb_id}/profile`, body: captured.declare_request }]);
  });

  it('draws a registered entity and one whose roster could not be read, each as the server says', async () => {
    serve([ok(captured.registered)]);
    const { unmount } = render(<EntityProfilePanel vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('entity-profile-status').textContent).toBe(
      `Status: registered — ${captured.registered.status.basis}.`));
    expect(screen.getByTestId('entity-profile-form').textContent).toContain(`cooperative: ${captured.registered.economic_form.said}`);
    unmount();
    vi.unstubAllGlobals();
    serve([ok(captured.not_known)]);
    render(<EntityProfilePanel vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('entity-profile-status').textContent).toBe(
      `Status: not known — ${captured.not_known.status.basis}.`));
  });

  it('a refused field is said in the server\'s words', async () => {
    serve([ok(captured.empty)], [{ status: 422, body: captured.refused_bank }]);
    render(<EntityProfilePanel vsbId={captured.vsb_id} />);
    fireEvent.change(await screen.findByTestId('entity-profile-value'), { target: { value: 'w1803' } });
    fireEvent.click(screen.getByTestId('entity-profile-declare'));
    await waitFor(() => expect(screen.getByTestId('entity-profile-refused').textContent).toBe(
      `Failed (HTTP 422): ${captured.refused_bank.detail.message}`));
  });
});
