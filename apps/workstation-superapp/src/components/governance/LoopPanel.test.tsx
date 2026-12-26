// W2007 (P7.12 clauses 1 and 3) - the loop's panel on the Governance Hub, rendered against the routes' own answers
// (LoopPanel.fixture.json, captured by scripts/round_tools/captures/w2007_capture.py on a fresh store, sign-in off:
// the loop running, the ledger with a made-up record the Owner's command would enter and with none, the job queue with
// one loop job queued and one job failed "no runner registered", the stop and the loop after it).
// Each figure says where it comes from (measured, entered by the Owner on its day, or not available with the server's
// reason, never a zero); the stop posts once and the panel then reads stopped; there is no resume button; a session
// that is not an administrator's is shown nothing and reads nothing of the loop.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './LoopPanel.fixture.json';
import { JOBS, LEDGER, LOOP, LOOP_STOP, LoopPanel } from './LoopPanel';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const refused = (status: number, detail: string): Reply => ({ status, body: { detail } });
const ME = '/api/v1/auth/me';
const AUTH_OFF = ok({ auth_enabled: false });

function serve(over: Record<string, Reply> = {}) {
  const asked: Array<[string, string]> = [];
  let stopped = false;
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { method?: string }) => {
    asked.push([init?.method ?? 'GET', url]);
    if (url === LOOP_STOP) stopped = true;
    const base: Record<string, Reply> = {
      [ME]: AUTH_OFF, [LOOP]: ok(stopped ? captured.loop_stopped : captured.loop), [LEDGER]: ok(captured.ledger),
      [JOBS]: ok(captured.jobs), [LOOP_STOP]: ok(captured.stop),
    };
    const r = (url in over ? over[url] : base[url]) ?? refused(404, `not served in this test: ${url}`);
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return asked;
}

const text = (id: string) => screen.getByTestId(id).textContent ?? '';

describe('LoopPanel, rendered against the loop, ledger and job routes\' own answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('each figure is labelled measured, entered by the Owner on its day, or not available', async () => {
    serve();
    render(<LoopPanel />);
    await waitFor(() => expect(text('loop-state')).toContain('Running'));
    expect(text('loop-state')).toContain('measured');
    await waitFor(() => expect(text('loop-ledger-period')).toContain(captured.ledger.period.from));
    expect(text('loop-ledger-period')).toContain('measured');
    await waitFor(() => expect(text('loop-jobs')).toContain('queued 1'));
    expect(text('loop-jobs')).toContain('failed 1');
    expect(text('loop-jobs')).toContain('measured');
    const day = captured.ledger.entered_by_the_owner.entered_on;
    expect(text('loop-record')).toContain(`entered by the Owner on ${day}`);
    expect(text('loop-record')).toContain('purchased balance zero: yes');
    expect(text('loop-ci-minutes')).toContain(captured.ledger.entered_by_the_owner.ci_minutes);
    expect(text('loop-ci-minutes')).toContain(`entered by the Owner on ${day}`);
    expect(text('loop-weekly-allowance')).toContain(captured.ledger.entered_by_the_owner.weekly_allowance);
    expect(text('loop-weekly-allowance')).toContain(`entered by the Owner on ${day}`);
  });

  it('a route that answered 503 is said not available with its reason, never as a figure', async () => {
    serve({ [JOBS]: refused(503, 'The job store could not be read whole (ValueError), so nothing was read.'),
            [LEDGER]: refused(503, 'the ledger is locked') });
    render(<LoopPanel />);
    //  N04's review: wait for the reason itself (a read still under way is "not read yet", never "not available")
    await waitFor(() => expect(text('loop-jobs')).toContain('The job store could not be read whole'));
    expect(text('loop-jobs')).toContain('not available');
    expect(text('loop-jobs')).not.toContain('queued');
    await waitFor(() => expect(text('loop-ledger-period')).toContain('the ledger is locked'));
    expect(text('loop-ledger-period')).toContain('not available');
    expect(text('loop-record')).toContain('not available');
    expect(text('loop-ci-minutes')).toContain('not available');
    await waitFor(() => expect(text('loop-state')).toContain('measured'));
  });

  it('with no balance record the record and the two entered figures are not available', async () => {
    serve({ [LEDGER]: ok(captured.ledger_none) });
    render(<LoopPanel />);
    await waitFor(() => expect(text('loop-record')).toContain(captured.ledger_none.why));
    expect(text('loop-record')).toContain('not available');
    expect(text('loop-weekly-allowance')).toContain('never fetched');
  });

  it('the stop posts once, the panel then reads stopped, and nothing offers to resume', async () => {
    const asked = serve();
    render(<LoopPanel />);
    await waitFor(() => expect(text('loop-state')).toContain('Running'));
    fireEvent.click(screen.getByTestId('loop-stop'));
    await waitFor(() => expect(text('loop-stop-said')).toContain('the loop is stopped'));
    await waitFor(() => expect(text('loop-state')).toContain('Stopped'));
    expect(asked.filter(([m, u]) => m === 'POST' && u === LOOP_STOP)).toHaveLength(1);
    expect(screen.queryAllByRole('button').map(b => b.textContent ?? '').filter(t => /resume/i.test(t))).toEqual([]);
    expect(asked.filter(([, u]) => /resume/i.test(u))).toEqual([]);
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('loop-stop-said').textContent).toContain('the loop is stopped: no loop job starts, a running one stops at its next checkpoint, no development call is admitted and no commission moves to in_progress. No'));
  });

  it('a session that is not an administrator\'s is shown nothing and reads nothing of the loop', async () => {
    const asked = serve({ [ME]: ok({ user: { username: 'a-learner', role: 'learner' } }) });
    const { container } = render(<LoopPanel />);
    await waitFor(() => expect(asked.some(([, u]) => u === ME)).toBe(true));
    await new Promise(r => setTimeout(r, 20));
    expect(screen.queryByTestId('loop-panel')).toBeNull();
    expect(container.textContent).toBe('');
    expect(asked.filter(([, u]) => u !== ME)).toEqual([]);
  });
});
