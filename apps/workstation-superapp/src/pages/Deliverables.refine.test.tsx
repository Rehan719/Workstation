// W1708 (FU-2006) — the Deliverables page keeps a refine's rewrite WITH WHAT IT WAS.
//
// POST /api/v1/refine says, beside its tier of review (ai_provenance.review), the checks it went through (`checks`), and
// refuses a care plan asked for in a refine, before anything is composed, with a sentence that sends the person to the
// Care page. The page saves a refine's rewrite as the deliverable's next version only with that tier and those checks,
// sent with the text and kept with the version, and shows them on the version; an answer that says neither is not
// saved; a refused refine saves nothing and is said with the route's sentence. Mounted against the deliverables routes'
// own answers (Deliverables.fixture.json, W989's capture: its refine and version answers carry the checks and the kept
// record as the routes give them now, and refine_care_refused is the refine route's answer to a care-plan ask).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Deliverables.fixture.json';
import { Deliverables } from './Deliverables';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });

const one = captured.one;
const URL = {
  list: '/api/v1/deliverables', types: '/api/v1/deliverables/types', formats: '/api/v1/deliverables/output-formats',
  one: `/api/v1/deliverables/${one.id}`, refine: '/api/v1/refine', version: `/api/v1/deliverables/${one.id}/regenerate`,
};
const kept = captured.version.ai_provenance.refine;
const NOT_SAID = 'The refine did not say its tier of review and the checks it went through, so its text was not saved as a new version.';

let sent: { url: string; body: any }[] = [];
function serve(over: Record<string, Reply> = {}) {
  sent = [];
  const base: Record<string, Reply> = {
    [URL.list]: ok(captured.list), [URL.types]: ok(captured.types), [URL.formats]: ok(captured.formats),
    [URL.one]: ok(one), [URL.refine]: ok(captured.refine), [URL.version]: ok(captured.version),
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { body?: string }) => {
    sent.push({ url, body: init?.body ? JSON.parse(init.body) : undefined });
    const r = (url in over ? over[url] : base[url]) ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
}
const posted = (url: string) => sent.filter(s => s.url === url && s.body !== undefined);

async function refineWith(instruction: string) {
  render(<Deliverables />);
  fireEvent.click(await screen.findByRole('button', { name: new RegExp(one.title) }));
  await screen.findByText(`${one.type} · v${one.versions.length}`);
  fireEvent.change(screen.getByPlaceholderText(/^Refine this deliverable/), { target: { value: instruction } });
  fireEvent.click(screen.getByRole('button', { name: /Refine → new version/ }));
}

describe('Deliverables keeps a refine\'s rewrite with its tier of review and its checks (W1708)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('saves the rewrite with the refine\'s tier and checks, and the version says them', async () => {
    serve();
    await refineWith('Make the aims one sentence each.');
    await screen.findByText(`${captured.version.type} · v${captured.version.versions.length}`);
    const saved = posted(URL.version);
    expect(saved).toHaveLength(1);
    expect(saved[0].body.content).toBe(captured.refine.refined);
    expect(saved[0].body.refine).toEqual({ refine_id: captured.refine.refine_id,
      review: captured.refine.ai_provenance.review, checks: captured.refine.checks });
    expect(captured.refine.checks.length).toBeGreaterThan(0);
    expect(screen.getByTestId('deliverable-refine-said').textContent).toContain(
      `Its tier of review: ${kept.review.label} (${kept.review.basis}).`);
    expect(screen.getAllByTestId('deliverable-refine-check').map(e => e.textContent)).toEqual(
      kept.checks.map((c: { said: string }) => c.said));
    expect(screen.queryByTestId('deliverables-error')).toBeNull();
  });

  it('an older version that no refine wrote says nothing of a refine', async () => {
    serve();
    await refineWith('Make the aims one sentence each.');
    await screen.findByTestId('deliverable-refine-said');
    fireEvent.click(screen.getByRole('button', { name: /^v1$/ }));
    await waitFor(() => expect(screen.queryByTestId('deliverable-refine-said')).toBeNull());
    fireEvent.click(screen.getByRole('button', { name: /\(latest\)/ }));
    expect(await screen.findByTestId('deliverable-refine-said')).toBeTruthy();
  });

  it('a refine whose answer does not say its checks, or its tier, is not saved, and the page says why', async () => {
    serve({ [URL.refine]: ok({ ...captured.refine, checks: undefined }) });
    await refineWith('Make the aims one sentence each.');
    await waitFor(() => expect(screen.getByTestId('deliverables-error').textContent).toBe(NOT_SAID));
    expect(posted(URL.version)).toHaveLength(0);
  });

  it('a refine with checks and no tier of review is not saved either', async () => {
    serve({ [URL.refine]: ok({ ...captured.refine, ai_provenance: { ...captured.refine.ai_provenance, review: undefined } }) });
    await refineWith('Make the aims one sentence each.');
    await waitFor(() => expect(screen.getByTestId('deliverables-error').textContent).toBe(NOT_SAID));
    expect(posted(URL.version)).toHaveLength(0);
  });

  it('a care plan asked for in a refine is refused there with the route\'s sentence, and nothing is saved', async () => {
    const refusal = captured.refine_care_refused;
    serve({ [URL.refine]: { status: refusal.status, body: refusal.body } });
    await refineWith('Rewrite this as a care plan for my mum');
    await waitFor(() => expect(screen.getByTestId('deliverables-error').textContent).toBe(
      `The refine was not done: Failed (HTTP ${refusal.status}): ${refusal.body.detail}`));
    expect(refusal.body.detail).toContain('(/care?tab=care-plan)');
    expect(posted(URL.refine)[0].body.instruction).toBe('Rewrite this as a care plan for my mum');
    expect(posted(URL.version)).toHaveLength(0);
  });
});
