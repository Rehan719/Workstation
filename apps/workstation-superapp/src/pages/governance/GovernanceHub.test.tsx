// W990 (FU-399 part 22) — the Governance Hub's audit tab, rendered against the ledger and proposal routes' own answers.
//
// The audit tab shows the constitutional ledger (its chain recomputed, its newest events, each with what it is) and
// the stage proposals awaiting a vote. This mounts the real page against the answers its three reads gave on a fresh
// store (GovernanceHub.fixture.json, captured by w990_capture.py: one change filed, so the ledger holds its event; no
// proposal), and has the server refuse each read. One refused read does not hide the other, and an unread list of
// proposals is not a list of none.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './GovernanceHub.fixture.json';
import { GovernanceHub } from './GovernanceHub';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const refused = (status: number, detail: string): Reply => ({ status, body: { detail } });

const VERIFY = '/api/v1/gaas/ueg/verify';
const EVENTS = '/api/v1/gaas/ueg/events?limit=40';
const PROPOSALS = '/api/v1/projects/governance/proposals';

function serve(over: Record<string, Reply> = {}) {
  const base: Record<string, Reply> = { [VERIFY]: ok(captured.verify), [EVENTS]: ok(captured.events) };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = (url in over ? over[url] : base[url]) ?? refused(404, `not served in this test: ${url}`);
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  //  the proposals are read through axios, which answers a refusal by throwing its own error
  const p = over[PROPOSALS] ?? ok(captured.proposals);
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    if (url !== PROPOSALS) throw new Error(`not served in this test: ${url}`);
    if (p.status >= 400) {
      throw Object.assign(new Error(`Request failed with status code ${p.status}`),
        { isAxiosError: true, response: { status: p.status, data: p.body } });
    }
    return { data: p.body, status: p.status };
  });
}

const mount = () => render(<MemoryRouter><GovernanceHub /></MemoryRouter>);
//  a stat card: its label, then its figure
const stat = (label: string) => screen.getByText(label).parentElement?.querySelector('p.text-xl')?.textContent;
const failures = () => screen.queryAllByTestId('read-failure').map(e => e.textContent);
const ev = captured.events.events[0];
const eventRow = `${String(ev.data?.type ?? 'event')} · ${ev.id}`;
//  W1705 - the answer GET /api/v1/gaas/ueg/events gives a signed-in person (test_w1705 holds these keys on
//  the route): their own events, each with its basis, counted over the same set beside the whole ledger's summary
const NARROWED_BASIS = 'the events that name an entity of yours, and those the server stamped as asked for by you; the count is of all of these, and the summary counts the whole ledger';
const EVENT_BASIS = 'you asked for it, as the server stamped your account';
const narrowed = (listed: typeof captured.events.events) => ({
  ...captured.events,
  events: listed.map(e => ({ ...e, event_basis: EVENT_BASIS })),
  summary: { ...captured.events.summary, total_events: 61 },
  events_total: listed.length,
  events_basis: NARROWED_BASIS,
});

describe('GovernanceHub (audit), rendered against the ledger and proposal routes\' own answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('the ledger and the proposals are the routes\' own', async () => {
    serve();
    mount();
    expect(await screen.findByText(eventRow)).toBeTruthy();
    expect(stat('UEG Events')).toBe(String(captured.verify.events));
    expect(stat('Chain Integrity')).toBe(captured.verify.anchor_checked ? 'VALID' : 'HASHES OK');
    expect(await screen.findByText('No proposals yet.')).toBeTruthy();
    expect(failures()).toEqual([]);
  });

  it('a refused verification is said by what it was reading, and the event log is still shown', async () => {
    serve({ [VERIFY]: refused(503, 'the ledger file is locked') });
    mount();
    await waitFor(() => expect(failures()).toContain(
      'Could not read the ledger\'s verification — Failed (HTTP 503): the ledger file is locked'));
    expect(await screen.findByText(eventRow)).toBeTruthy();
    expect(stat('UEG Events')).toBe('—');
    expect(screen.queryByText(/^Event log unavailable/)).toBeNull();
  });

  it('a refused event log is said, and the verification is still shown', async () => {
    serve({ [EVENTS]: refused(502, 'the event index did not answer') });
    mount();
    await waitFor(() => expect(failures()).toContain(
      'Could not read the event log — Failed (HTTP 502): the event index did not answer'));
    expect(await screen.findByText('Event log unavailable — it could not be read, so this is not a log of none.')).toBeTruthy();
    await waitFor(() => expect(stat('UEG Events')).toBe(String(captured.verify.events)));
  });

  it('with sign-in off an event says no basis; in a person\'s narrowed log each event says its own', async () => {
    serve();
    const a = mount();
    expect(await screen.findByText(eventRow)).toBeTruthy();
    expect(screen.queryAllByTestId('event-basis')).toEqual([]);
    a.unmount();

    serve({ [EVENTS]: ok(narrowed(captured.events.events)) });
    mount();
    expect(await screen.findByText(eventRow)).toBeTruthy();
    expect(screen.getAllByTestId('event-basis').map(p => p.textContent)).toEqual(
      captured.events.events.map(() => EVENT_BASIS));
  });

  it('a refused read of the proposals is not shown as none', async () => {
    serve({ [PROPOSALS]: refused(503, 'the proposals store could not be read') });
    mount();
    await waitFor(() => expect(screen.getByTestId('proposals-unread').textContent?.trim()).toBe(
      'The proposals could not be read (Failed (HTTP 503): the proposals store could not be read), so this is not a list of none.'));
    expect(screen.queryByText('No proposals yet.')).toBeNull();
  });

  it('G168 the chain figure says what the check found, and an audit that could not run says why', async () => {
    serve();
    mount();
    await screen.findByText(eventRow);
    expect(screen.getByTestId('chain-verified-figure').textContent).toBe(captured.verify.anchor_checked ? '100%' : 'hashes only');
    serve({ [VERIFY]: refused(503, 'made-up: the ledger is locked') });
    fireEvent.click(screen.getByRole('button', { name: /Run Manual Audit/ }));
    await waitFor(() => expect(screen.getByTestId('audit-error').textContent).toBe('Failed (HTTP 503): made-up: the ledger is locked'));
  });

  it('G168 a held change says its amount and why it is held before anyone decides it, and a refused decision is said', async () => {
    serve({ '/api/v1/cca/queue': ok({ queue: [{ cca_id: 'cca-made-up', title: 'A made-up change', status: 'submitted', impact_tier: 'CRITICAL',
      change_type: 'economy', hold_reason: 'material_amount', est_distributable_wst: 120, follows_rejection: 'cca-earlier' }] }) });
    render(<MemoryRouter initialEntries={['/governance?tab=sanctum']}><GovernanceHub /></MemoryRouter>);
    if (!screen.queryByTestId('sanctum-hold-detail')) fireEvent.click(await screen.findByText('The Sanctum'));
    await waitFor(() => expect(screen.getByTestId('sanctum-hold-detail').textContent).toBe(
      'Amount: 120 WST (virtual) — approving releases one action of at most this amount; rejecting refuses exactly this action'
      + ' · Held: material amount · Follows the rejection of cca-earlier'));
    fireEvent.click(screen.getByRole('button', { name: 'Sovereign Approve' }));
    await waitFor(() => expect(screen.getByTestId('sanctum-error').textContent).toContain('not served in this test: /api/v1/cca/cca-made-up/review'));
  });
});
