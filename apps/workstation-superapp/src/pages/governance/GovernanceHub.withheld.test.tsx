// W1706 — the Governance Hub's event log with sign-in on, rendered against the ledger routes' own answers to each reader.
//
// With sign-in on, W1694 answers GET /api/v1/gaas/ueg/events with a person's own entities' events only (events_basis
// says so) and its summary counts the whole ledger; an administrator reads every event. The audit tab said "No
// constitutional events recorded yet." over a ledger that held events. This mounts the real hub against what the
// verification, the events and the proposals answered each reader on one store (../Withheld.fixture.json, captured by
// w1706_capture.py: one made-up action gated by the administrator, whose events name no entity; made-up accounts, no
// token kept). An empty log over a ledger that holds events is said as none listed for the reader, in the route's
// words; the administrator's log is listed and says whose it is.
// Capture (W1769): Withheld.fixture.json - captured again by g168_capture.py; how it was first captured: Capture
// Withheld.fixture.json from the app's own routes, on a fresh isolated store with sign-in ON and self-serve signup
// on, in this process only (usage: w1706_capture.py TREE OUT). Nothing is written into the tree but OUT. Its script
// (w1706_capture.py) is not kept in the tree: it gives a switch a value in its own process (sign-in or sign-up turned
// on or off), which no tracked file may do; the tree's tests set one only through monkeypatch.
import { render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from '../Withheld.fixture.json';
import { GovernanceHub } from './GovernanceHub';

type Answer = { status: number; body: unknown };
const VERIFY = '/api/v1/gaas/ueg/verify';
const EVENTS = '/api/v1/gaas/ueg/events?limit=40';
const PROPOSALS = '/api/v1/projects/governance/proposals';
const NONE_RECORDED = 'No constitutional events recorded yet.';

function serve(verify: Answer, events: Answer) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = url === VERIFY ? verify : url === EVENTS ? events
      : { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body } as unknown as Response;
  }));
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    if (url !== PROPOSALS) throw new Error(`not served in this test: ${url}`);
    return { data: captured.proposals.body, status: captured.proposals.status };
  });
}

const mount = () => render(<MemoryRouter><GovernanceHub /></MemoryRouter>);

describe('GovernanceHub (audit) with sign-in on, rendered against the answers each reader is given', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('says a person\'s empty log over a ledger that holds events as none listed for them, in the route\'s words', async () => {
    serve(captured.verify_person, captured.events_person);
    mount();
    const e = captured.events_person.body;
    expect(e.events).toEqual([]);
    expect(e.summary.total_events).toBeGreaterThan(0);
    await waitFor(() => expect(screen.getByTestId('audit-events-none').textContent).toBe(
      `The ledger holds ${e.summary.total_events} constitutional event(s), none of them listed for you. Listed for you: ${e.events_basis}.`));
    expect(screen.queryByText(NONE_RECORDED)).toBeNull();
  });

  it('the administrator\'s log lists every event and says whose it is', async () => {
    serve(captured.verify_admin, captured.events_admin);
    mount();
    const e = captured.events_admin.body;
    expect(e.events.length).toBe(e.summary.total_events);
    await waitFor(() => expect(screen.getByTestId('audit-events-listed').textContent).toBe(
      `Listed for you: ${e.events_basis}.`));
    expect(screen.queryByTestId('audit-events-none')).toBeNull();
    const last = e.events[e.events.length - 1];
    expect(screen.getByText(`${String(last.data?.type ?? 'event')} · ${last.id}`)).toBeTruthy();
  });
});
