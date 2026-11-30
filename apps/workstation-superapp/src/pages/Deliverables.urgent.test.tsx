// W1760 (P5.13) — a Care tool's document asked for on the Deliverables page is refused by the server and sent to that
// tool's form on the Care page; a care score or a safeguarding ask is refused with the 999 line first, and the page keeps
// that line first, before its own words (what failed, the status). Mounted against the deliverables routes' own answers
// (Deliverables.fixture.json, W989's capture) and the two doors' refusals (Deliverables.urgent.fixture.json, captured by
// scripts/round_tools/captures/w1760_capture.py from the routes on a fresh store).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Deliverables.fixture.json';
import refusals from './Deliverables.urgent.fixture.json';
import { Deliverables, URGENT_FIRST } from './Deliverables';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const one = captured.one;
const URL = {
  list: '/api/v1/deliverables', types: '/api/v1/deliverables/types', formats: '/api/v1/deliverables/output-formats',
  one: `/api/v1/deliverables/${one.id}`, refine: '/api/v1/refine', produce: '/api/v1/deliverables/produce',
};

let sent: { url: string; body: any }[] = [];
function serve(over: Record<string, Reply> = {}) {
  sent = [];
  const base: Record<string, Reply> = {
    [URL.list]: ok(captured.list), [URL.types]: ok(captured.types), [URL.formats]: ok(captured.formats),
    [URL.one]: ok(one),
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { body?: string }) => {
    sent.push({ url, body: init?.body ? JSON.parse(init.body) : undefined });
    const r = (url in over ? over[url] : base[url]) ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
}
const shown = () => screen.getByTestId('deliverables-error').textContent ?? '';
const count = (text: string, part: string) => text.split(part).length - 1;

describe('Deliverables keeps the 999 line first on a Care refusal (W1760)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('a safeguarding referral asked for in a refine: the 999 line first, once, then what failed and the sentence', async () => {
    const r = refusals.refine_safeguarding_refused;
    expect(r.body.detail.startsWith(URGENT_FIRST)).toBe(true);
    serve({ [URL.refine]: { status: r.status, body: r.body } });
    render(<Deliverables />);
    fireEvent.click(await screen.findByRole('button', { name: new RegExp(one.title) }));
    await screen.findByText(`${one.type} · v${one.versions.length}`);
    fireEvent.change(screen.getByPlaceholderText(/^Refine this deliverable/), {
      target: { value: 'Turn this into a safeguarding referral' } });
    fireEvent.click(screen.getByRole('button', { name: /Refine → new version/ }));
    await waitFor(() => expect(shown().startsWith(URGENT_FIRST)).toBe(true));
    expect(shown()).toBe(`${URGENT_FIRST} The refine was not done: Failed (HTTP ${r.status}): `
      + r.body.detail.slice(URGENT_FIRST.length).trim());
    expect(count(shown(), URGENT_FIRST)).toBe(1);
    expect(shown()).toContain('(/care?tab=safeguarding)');
  });

  it('a NEWS2 score asked for in a brief: the 999 line first, then what failed and the sentence', async () => {
    const r = refusals.produce_score_refused;
    serve({ [URL.produce]: { status: r.status, body: r.body } });
    render(<Deliverables />);
    fireEvent.change(await screen.findByPlaceholderText(/^Brief/), { target: { value: 'Work out a NEWS2 score for my dad' } });
    fireEvent.click(screen.getByRole('button', { name: /Produce/ }));
    await waitFor(() => expect(shown().startsWith(URGENT_FIRST)).toBe(true));
    expect(shown()).toBe(`${URGENT_FIRST} Failed (HTTP ${r.status}): ${r.body.detail.slice(URGENT_FIRST.length).trim()}`);
    expect(shown()).toContain('(/care?tab=risk)');
    expect(sent.filter(s => s.url === URL.produce)).toHaveLength(1);
  });

  it('an SBAR handover asked for in a brief: refused with the sentence as it is, no 999 line added', async () => {
    const r = refusals.produce_handover_refused;
    expect(r.body.detail.startsWith(URGENT_FIRST)).toBe(false);
    serve({ [URL.produce]: { status: r.status, body: r.body } });
    render(<Deliverables />);
    fireEvent.change(await screen.findByPlaceholderText(/^Brief/), { target: { value: 'Write an SBAR handover for bed 3' } });
    fireEvent.click(screen.getByRole('button', { name: /Produce/ }));
    await waitFor(() => expect(shown()).toBe(`Failed (HTTP ${r.status}): ${r.body.detail}`));
    expect(shown()).toContain('(/care?tab=clinical)');
  });
});
