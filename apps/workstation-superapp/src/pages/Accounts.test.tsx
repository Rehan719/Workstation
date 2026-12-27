// W1672 - the administrator's accounts page, against what the routes answered on a fresh store with sign-in on
// (Accounts.fixture.json, captured by w1672_capture.py, and again by w1673_capture.py once /users said each account's
// tester role and synthetic mark, with users_testers: the accounts after a synthetic AI tester and a made-up person
// were invited in tester roles. The accounts of a made-up administrator, reviewer and user
// before and after the reviewer's access was revoked, the revoke route's answer, its answer for a name no account
// holds, and the list's refusal to the reviewer). Every account is listed with its role and whether it can sign in;
// "Revoke access" is offered for each that is not an administrator's, asks once, posts to the account's own revoke
// route and says what it answered; the reviewer is refused the list, in the route's words.
// Capture (W1769): Accounts.fixture.json - captured again by g168_capture.py; how it was first captured: W1673 - capture the
// rendered tests' fixtures from the routes' own answers, on a fresh store, in this process only. Its script
// (w1673_capture.py) is not kept in the tree: it names the tester sandbox's variable, which only the sandbox's own
// two files may name.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Accounts.fixture.json';
import { AI_SIMULATED_LABEL, Accounts } from './Accounts';

type Answer = { status: number; body: any };
const USERS = '/api/v1/auth/users';
const answer = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });
const [ADMIN, REVIEWER, USER] = ['w1672-owner', 'w1672-reviewer', 'w1672-ann'];

//  the list answers `before` until a revoke has been answered, `after` from then; each revoke is kept
function serve(before: Answer, revoke: Answer = captured.revoke, after: Answer = captured.users_after) {
  const posted: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url === USERS) return answer(posted.length && revoke.status < 400 ? after : before);
    if (init?.method === 'POST' && url.startsWith(`${USERS}/`)) {
      posted.push(url);
      return answer(revoke);
    }
    return { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) };
  }));
  return posted;
}
const row = (name: string) => screen.getByTestId(`account-${name}`);

describe('Accounts, the administrator\'s page (W1672)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('lists every account with its role and whether it can sign in, and offers no revoke for an administrator', async () => {
    serve(captured.users_before);
    render(<Accounts />);
    await waitFor(() => expect(row(REVIEWER)).toBeInTheDocument());
    expect(captured.users_before.body.users.map((u: any) => u.username).sort()).toEqual([ADMIN, USER, REVIEWER].sort());
    for (const u of captured.users_before.body.users) {
      expect(within(row(u.username)).getByText(new RegExp(`^Role ${u.role};`))).toBeInTheDocument();
      expect(within(row(u.username)).getByText(/can sign in$/)).toBeInTheDocument();
    }
    expect(within(row(ADMIN)).queryByRole('button', { name: 'Revoke access' })).toBeNull();
    expect(within(row(REVIEWER)).getByRole('button', { name: 'Revoke access' })).toBeInTheDocument();
    expect(within(row(USER)).getByRole('button', { name: 'Revoke access' })).toBeInTheDocument();
  });

  it('asks once, revokes the reviewer\'s access through its own route, and says what was ended', async () => {
    const posted = serve(captured.users_before);
    render(<Accounts />);
    fireEvent.click(await within(await screen.findByTestId(`account-${REVIEWER}`)).findByRole('button', { name: 'Revoke access' }));
    expect(within(row(REVIEWER)).getByTestId('revoke-ask').textContent).toContain(`Revoke ${REVIEWER}'s access?`);
    expect(posted).toEqual([]);
    fireEvent.click(within(row(REVIEWER)).getByRole('button', { name: 'Yes, revoke access' }));
    const r = captured.revoke.body;
    await waitFor(() => expect(within(row(REVIEWER)).getByTestId('revoke-said').textContent).toBe(
      `Revoked: ${REVIEWER} can no longer sign in; ${r.sign_ins_ended} sign-in(s) ended and ${r.api_keys_revoked} API key(s) revoked. The account and its records are kept.`));
    expect(posted).toEqual([`${USERS}/${REVIEWER}/revoke`]);
    const revokedAt = (captured.users_after.body.users as any[]).find(u => u.username === REVIEWER)?.revoked_at;
    expect(revokedAt).toBe(r.revoked_at);
    await waitFor(() => expect(within(row(REVIEWER)).getByText(new RegExp(`access revoked ${revokedAt}$`))).toBeInTheDocument());
    expect(within(row(REVIEWER)).queryByRole('button', { name: 'Revoke access' })).toBeNull();
    expect(within(row(USER)).getByText(/can sign in$/)).toBeInTheDocument();
  });

  it('keeps the access when asked to, posting nothing', async () => {
    const posted = serve(captured.users_before);
    render(<Accounts />);
    fireEvent.click(await within(await screen.findByTestId(`account-${USER}`)).findByRole('button', { name: 'Revoke access' }));
    fireEvent.click(within(row(USER)).getByRole('button', { name: 'Keep access' }));
    expect(within(row(USER)).queryByTestId('revoke-ask')).toBeNull();
    expect(within(row(USER)).getByRole('button', { name: 'Revoke access' })).toBeInTheDocument();
    expect(posted).toEqual([]);
  });

  it('says the route\'s reason when a revoke is refused, and the account stays as it was', async () => {
    serve(captured.users_before, captured.revoke_missing);
    render(<Accounts />);
    fireEvent.click(await within(await screen.findByTestId(`account-${USER}`)).findByRole('button', { name: 'Revoke access' }));
    fireEvent.click(within(row(USER)).getByRole('button', { name: 'Yes, revoke access' }));
    await waitFor(() => expect(within(row(USER)).getByTestId('revoke-said').textContent).toBe(
      `Not revoked: Failed (HTTP ${captured.revoke_missing.status}): ${captured.revoke_missing.body.detail}`));
    expect(within(row(USER)).getByText(/can sign in$/)).toBeInTheDocument();
  });

  it('says the route\'s refusal to a reviewer, and lists nothing', async () => {
    serve(captured.users_refused);
    render(<Accounts />);
    await waitFor(() => expect(screen.getByTestId('accounts-read-failed').textContent).toBe(
      `The accounts could not be read: Failed (HTTP ${captured.users_refused.status}): ${captured.users_refused.body.detail}`));
    expect(screen.queryByRole('button', { name: 'Revoke access' })).toBeNull();
  });

  //  W1673 - each account's tester role, and a synthetic AI tester's labelled in the label's own words
  it('shows each account\'s tester role, and labels a synthetic AI tester\'s account AI-simulated', async () => {
    serve(captured.users_testers);
    render(<Accounts />);
    const users: any[] = captured.users_testers.body.users;
    const ai = users.find(u => u.synthetic === true && u.tester_role);
    const person = users.find(u => u.synthetic === false && u.tester_role);
    expect(Boolean(ai && person)).toBe(true);
    await waitFor(() => expect(within(row(ai.username)).getByTestId('account-ai-simulated').textContent)
      .toBe(AI_SIMULATED_LABEL));
    expect(within(row(ai.username)).getByTestId('account-tester-role').textContent).toBe(`Tester role ${ai.tester_role}`);
    expect(within(row(person.username)).getByTestId('account-tester-role').textContent)
      .toBe(`Tester role ${person.tester_role}`);
    expect(within(row(person.username)).queryByTestId('account-ai-simulated')).toBeNull();
    for (const u of users.filter(x => !x.tester_role && !x.synthetic)) {
      expect(within(row(u.username)).queryByTestId('account-tester-role')).toBeNull();
      expect(within(row(u.username)).queryByTestId('account-ai-simulated')).toBeNull();
    }
  });
});
