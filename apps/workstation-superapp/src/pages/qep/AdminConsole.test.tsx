// W1900 (P6.2 clause 1) - the Quran platform's admin console, rendered against its routes' answers in their shape
// (written here, not captured: the shipped store has sign-in off, and the console's accounts need sign-in on; the
// sentences are agentic_core/api/qep_admin.py's). The administrator is offered each act; a reviewer's account is
// refused the reads (it reads only its own) and the page says the route's reason and offers no act; with sign-in off
// the page says so.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdminConsole } from './AdminConsole';

type Reply = { status: number; body?: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });

const ACCOUNTS = [
  { username: 'admin', role: 'admin', review_kind: null, review_mode: null, suspended: false, suspended_at: null,
    suspended_by: null, access_revoked: false, second_factor_enrolled: true, second_factor_required: true },
  { username: 'w1900-made-up-learner', role: 'user', review_kind: null, review_mode: null, suspended: false,
    suspended_at: null, suspended_by: null, access_revoked: false, second_factor_enrolled: true,
    second_factor_required: false },
];
const ADMIN_SAID = 'The administrator\'s console: every act is recorded under your name in the history below, and a suspension removes nothing.';
const REVIEWER_READS_NOT = 'A reviewer\'s account may not read or act from the admin console: it holds other people\'s accounts and acts, and a reviewer\'s account reads only its own. Nothing was changed.';
const HISTORY = [{ at: '2026-12-05T09:00:00Z', by: 'admin', on: 'w1900-made-up-learner', act: 'role changed',
  before: { role: 'viewer' }, after: { role: 'user' } }];
const SETTINGS = [{ key: 'notice', value: null, says: 'a notice line for the platform\'s administrator to keep', kind: 'text', max: 280 }];

function serve(over: Record<string, Reply> = {}) {
  const calls: { method: string; url: string; body?: unknown }[] = [];
  const base: Record<string, Reply> = {
    'GET /api/v1/qep/admin/accounts': ok({ auth_enabled: true, may_act: true, said: ADMIN_SAID,
      accounts: ACCOUNTS, total: 2, assignable_roles: ['user', 'viewer', 'reviewer'] }),
    'GET /api/v1/qep/admin/actions': ok({ auth_enabled: true, may_act: true, said: ADMIN_SAID, actions: HISTORY, total: 1 }),
    'GET /api/v1/qep/admin/settings': ok({ auth_enabled: true, may_act: true, said: ADMIN_SAID, settings: SETTINGS }),
    'POST /api/v1/qep/admin/accounts/w1900-made-up-learner/suspend': ok({ suspended: true }),
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    const key = `${method} ${url}`;
    calls.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const r = (key in over ? over[key] : base[key]) ?? { status: 404, body: { detail: `not served in this test: ${key}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return calls;
}

describe('the admin console', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('offers the administrator each act, asks once before a suspension, and shows the history', async () => {
    const calls = serve();
    render(<AdminConsole />);
    await waitFor(() => expect(screen.getByTestId('console-said').textContent).toBe(ADMIN_SAID));
    const name = ACCOUNTS[1].username;
    const learner = screen.getByTestId(`console-account-${name}`);
    expect(learner.textContent).toContain('second factor enrolled');
    expect(screen.getAllByTestId('console-acts')).toHaveLength(1);       // never on the administrator's own row
    expect(screen.getByTestId('console-history').textContent).toContain('role changed');
    fireEvent.click(screen.getByRole('button', { name: 'Suspend' }));
    expect(screen.getByTestId('suspend-ask').textContent).toMatch(/nothing is removed/);
    expect(calls.filter(c => c.method === 'POST')).toHaveLength(0);
    fireEvent.click(screen.getByRole('button', { name: 'Yes, suspend' }));
    await waitFor(() => expect(calls.filter(c => c.method === 'POST').map(c => c.url)).toEqual([
      '/api/v1/qep/admin/accounts/w1900-made-up-learner/suspend']));
  });

  it('a reviewer\'s account is refused the reads, told why, and offered no act', async () => {
    const no: Reply = { status: 403, body: { detail: REVIEWER_READS_NOT } };
    const calls = serve({ 'GET /api/v1/qep/admin/accounts': no, 'GET /api/v1/qep/admin/actions': no,
      'GET /api/v1/qep/admin/settings': no });
    render(<AdminConsole />);
    await waitFor(() => expect(screen.getByTestId('console-read-failed').textContent).toContain(REVIEWER_READS_NOT));
    expect(screen.queryByTestId('console-history')).toBeNull();
    expect(screen.queryByTestId('console-acts')).toBeNull();
    for (const name of ['Suspend', 'Lift the suspension', 'Reset second factor', 'Save']) {
      expect(screen.queryByRole('button', { name })).toBeNull();
    }
    expect(screen.queryAllByRole('combobox')).toHaveLength(0);
    expect(calls.filter(c => c.method !== 'GET')).toHaveLength(0);
  });

  it('with sign-in off the console says so', async () => {
    const OFF = 'Sign-in is off on this platform (single-user mode), so the console has no accounts to act on: an act is made only under a signed-in administrator\'s name. Nothing was changed.';
    serve({
      'GET /api/v1/qep/admin/accounts': ok({ auth_enabled: false, accounts: [], may_act: false, said: OFF }),
      'GET /api/v1/qep/admin/actions': ok({ auth_enabled: false, actions: [], said: OFF }),
      'GET /api/v1/qep/admin/settings': ok({ auth_enabled: false, settings: [], said: OFF }),
    });
    render(<AdminConsole />);
    await waitFor(() => expect(screen.getByTestId('console-sign-in-off').textContent).toBe(OFF));
  });

  it('a refused read says the route\'s reason', async () => {
    serve({ 'GET /api/v1/qep/admin/accounts': { status: 403, body: { detail: 'Admin access required.' } } });
    render(<AdminConsole />);
    await waitFor(() => expect(screen.getByTestId('console-read-failed').textContent).toMatch(/Admin access required\./));
  });

  it('G168 says no act is recorded only when the history was read and holds none', async () => {
    serve({ 'GET /api/v1/qep/admin/actions': ok({ auth_enabled: true, may_act: true, said: ADMIN_SAID, actions: [], total: 0 }) });
    render(<AdminConsole />);
    await waitFor(() => expect(screen.getByTestId('console-history-none').textContent).toBe("No administrator's act is recorded yet."));
  });
});
