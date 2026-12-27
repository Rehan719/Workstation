// W1671 (P4.1) - the invite page in Settings, rendered against the invite route's answers.
//
// An administrator invites a person by name, email address and role; the route answers once with a single-use
// set-password link, and the panel shows it once with a copy button and the words to send it from their own email.
// Nobody but an administrator sees the panel. The answers are written here in the shape POST /api/v1/auth/invite
// answers (test_w1671 drives the route itself and checks the sentences used here are the route's): sign-in is off on
// the shipped store, so an administrator's session cannot be captured from it. The link's token is a made-up
// stand-in, not a token the platform issued.
// Capture (W1769): InvitePanel.fixture.json - captured again by g168_capture.py; how it was first captured: W1673 - capture
// the rendered tests' fixtures from the routes' own answers, on a fresh store, in this process only. Its script
// (w1673_capture.py) is not kept in the tree: it names the tester sandbox's variable, which only the sandbox's own
// two files may name.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import InvitePanel, { INVITE_ROLES, SEND_IT_YOURSELF } from './InvitePanel';
import captured from './InvitePanel.fixture.json';   // W1673 - the tester-roles route's answers

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const AN_ADMIN = ok({ user: { username: 'w1671-made-up-admin', role: 'admin' } });
const A_USER = ok({ user: { username: 'w1671-made-up-user', role: 'user' } });
const SIGN_IN_OFF = ok({ auth_enabled: false, message: 'Single-user mode — no auth required.' });
const STAND_IN = 'w1671-made-up-stand-in-not-a-link-token-0001';
const INVITED = ok({
  status: 'invited', username: 'reviewer@example.com', name: 'A Made-up Reviewer', role: 'reviewer',
  replaced_an_unused_link: false, link: `/set-password#token=${STAND_IN}`, expires_at: '2026-11-30T20:05:00Z',
  expires_in_hours: 72, said: SEND_IT_YOURSELF, email_sent: false,
});

function serve(me: Reply, invite: Reply = INVITED) {
  const calls: { method: string; url: string; body?: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    calls.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const r = url === '/api/v1/auth/me' ? me
      : method === 'POST' && url === '/api/v1/auth/invite' ? invite
      : { status: 404, body: { detail: `not served in this test: ${method} ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return calls;
}

function clipboard(writeText: (s: string) => Promise<void>) {
  Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
}

async function invite() {
  fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'A Made-up Reviewer' } });
  fireEvent.change(screen.getByLabelText('Email address'), { target: { value: 'reviewer@example.com' } });
  fireEvent.click(screen.getByRole('button', { name: 'Create the invitation' }));
}

describe('the invite page, rendered against the invite route\'s answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
    sessionStorage.clear();
  });

  it('is shown to no one but an administrator', async () => {
    for (const me of [A_USER, SIGN_IN_OFF, { status: 401, body: { detail: 'Not authenticated' } }]) {
      const calls = serve(me);
      const { unmount } = render(<InvitePanel />);
      await waitFor(() => expect(calls.some(c => c.url === '/api/v1/auth/me')).toBe(true));
      await waitFor(() => expect(screen.queryByText('Invite a person')).toBeNull());
      expect(screen.queryByLabelText('Email address')).toBeNull();
      unmount();
    }
  });

  it('an administrator invites a reviewer and is shown the link once, with a copy button and the words to send it', async () => {
    const calls = serve(AN_ADMIN);
    const writeText = vi.fn(async () => undefined);
    clipboard(writeText);
    render(<InvitePanel />);
    expect(await screen.findByText('Invite a person')).toBeTruthy();
    const options = Array.from((screen.getByLabelText('Role') as HTMLSelectElement).options).map(o => o.value);
    expect(options).toEqual(['reviewer']);
    expect([...INVITE_ROLES]).toEqual(['reviewer']);
    await invite();
    const shown = await screen.findByTestId('invite-link') as HTMLInputElement;
    const link = `${window.location.origin}/set-password#token=${STAND_IN}`;
    expect(shown.value).toBe(link);
    expect(screen.getByTestId('invite-send-it-yourself').textContent)
      .toBe('Send this link from your own email. It works once and expires in 72 hours.');
    const sent = calls.filter(c => c.method === 'POST');
    expect(sent).toEqual([{ method: 'POST', url: '/api/v1/auth/invite',
      body: { name: 'A Made-up Reviewer', email: 'reviewer@example.com', role: 'reviewer' } }]);
    fireEvent.click(screen.getByRole('button', { name: /Copy/ }));
    expect(await screen.findByText('Copied.')).toBeTruthy();
    expect(writeText).toHaveBeenCalledWith(link);
    //  shown once: Done clears it, and the browser keeps it nowhere
    fireEvent.click(screen.getByRole('button', { name: 'Done' }));
    await waitFor(() => expect(screen.queryByTestId('invite-link')).toBeNull());
    expect(document.body.innerHTML).not.toContain(STAND_IN);
    const kept = [localStorage, sessionStorage].flatMap(s => Object.keys(s).map(k => String(s.getItem(k))));
    expect(kept.filter(v => v.includes(STAND_IN))).toEqual([]);
  });

  it('a refused invitation says the server\'s reason and shows no link', async () => {
    serve(AN_ADMIN, { status: 409, body: { detail: 'An account already holds this email address and is not one '
      + 'waiting to set its password: nothing was changed.' } });
    render(<InvitePanel />);
    await invite();
    await waitFor(() => expect(screen.getByTestId('invite-error').textContent).toBe('Failed (HTTP 409): An account already holds '
      + 'this email address and is not one waiting to set its password: nothing was changed.'));
    expect(screen.queryByTestId('invite-link')).toBeNull();
  });

  it('a copy the browser refuses is said, and the link stays on screen to copy by hand', async () => {
    serve(AN_ADMIN);
    clipboard(async () => { throw new Error('denied'); });
    render(<InvitePanel />);
    await invite();
    await screen.findByTestId('invite-link');
    fireEvent.click(screen.getByRole('button', { name: /Copy/ }));
    expect(await screen.findByText('The browser did not copy it: select the link and copy it by hand.')).toBeTruthy();
    expect(screen.queryByText('Copied.')).toBeNull();
    expect((screen.getByTestId('invite-link') as HTMLInputElement).value).toContain(STAND_IN);
  });

  it('inviting the same email address again says the earlier link no longer works', async () => {
    serve(AN_ADMIN, ok({ ...(INVITED.body as object), replaced_an_unused_link: true }));
    render(<InvitePanel />);
    await invite();
    expect(await screen.findByText(/The link made for this email address before no longer works\./)).toBeTruthy();
  });
});

// W1673 - the tester roles, against what GET /api/v1/auth/tester-roles answered on a fresh store with sign-in on
// (InvitePanel.fixture.json, captured by w1673_capture.py: on a machine that is no tester sandbox, and inside one). The
// select offers the roles the route says can be invited here, so the child learner only inside a sandbox; the
// synthetic AI tester's box sends the mark; a person's invitation sends neither. An invitation's answer is written in
// the shape the invite route answers, its link's token a made-up stand-in.
describe('the tester roles on the invite page, against what the tester-roles route answered (W1673)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
    sessionStorage.clear();
  });

  function serveTesters(roles: Reply, made: Reply = INVITED) {
    const calls: { method: string; url: string; body?: unknown }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      const method = (init?.method ?? 'GET').toUpperCase();
      calls.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      const r = url === '/api/v1/auth/me' ? AN_ADMIN
        : url === '/api/v1/auth/tester-roles' ? roles
        : method === 'POST' && url === '/api/v1/auth/invite' ? made
        : { status: 404, body: { detail: `not served in this test: ${method} ${url}` } };
      return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
    }));
    return calls;
  }
  const offered = () => Array.from((screen.getByLabelText('Tester role') as HTMLSelectElement).options).map(o => o.value);
  const LABEL: string = captured.tester_roles.body.ai_simulated_label;

  it('offers the roles the route says can be invited here, the child learner only inside a tester sandbox', async () => {
    const outside: any[] = captured.tester_roles.body.roles;
    const inside: any[] = captured.tester_roles_sandbox.body.roles;
    expect(outside.find(r => r.id === 'child-learner')?.invitable_here).toBe(false);
    expect(inside.find(r => r.id === 'child-learner')?.invitable_here).toBe(true);
    serveTesters(captured.tester_roles);
    const { unmount } = render(<InvitePanel />);
    await waitFor(() => expect(offered()).toContain('teacher'));
    expect(offered()).toEqual(['', ...outside.filter(r => r.invitable_here).map(r => r.id)]);
    expect(offered()).not.toContain('child-learner');
    unmount();
    serveTesters(captured.tester_roles_sandbox);
    render(<InvitePanel />);
    await waitFor(() => expect(offered()).toContain('child-learner'));
    expect(offered()).toEqual(['', ...inside.map(r => r.id)]);
  });

  it('a synthetic AI tester invited in a tester role sends the role and the mark, and the answer says them', async () => {
    const calls = serveTesters(captured.tester_roles, ok({ ...(INVITED.body as object),
      username: 'ai-tester-teacher@example.com', name: 'AI tester (Teacher)', tester_role: 'teacher', synthetic: true }));
    render(<InvitePanel />);
    await waitFor(() => expect(offered()).toContain('teacher'));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'AI tester (Teacher)' } });
    fireEvent.change(screen.getByLabelText('Email address'), { target: { value: 'ai-tester-teacher@example.com' } });
    fireEvent.change(screen.getByLabelText('Tester role'), { target: { value: 'teacher' } });
    fireEvent.click(screen.getByLabelText('Synthetic AI tester'));
    await waitFor(() => expect(screen.getByTestId('invite-synthetic-label').textContent)
      .toBe(`Its account and every record it makes are marked: ${LABEL}`));
    fireEvent.click(screen.getByRole('button', { name: 'Create the invitation' }));
    await waitFor(() => expect(screen.getByTestId('invite-made-tester').textContent)
      .toBe(`Tester role: Teacher. A synthetic AI tester: ${LABEL}`));
    expect(calls.filter(c => c.method === 'POST')).toEqual([{ method: 'POST', url: '/api/v1/auth/invite', body: {
      name: 'AI tester (Teacher)', email: 'ai-tester-teacher@example.com', role: 'reviewer', tester_role: 'teacher',
      synthetic: true } }]);
  });

  it('says a tester-roles read that failed, offers no tester role, and sends a person\'s invitation as before', async () => {
    const calls = serveTesters({ status: 403, body: { detail: 'Admin access required.' } });
    render(<InvitePanel />);
    await waitFor(() => expect(screen.getByTestId('invite-tester-roles-note').textContent).toBe(
      'The tester roles could not be read (Failed (HTTP 403): Admin access required.), so this page invites a person in '
      + 'no tester role.'));
    expect(offered()).toEqual(['']);
    await invite();
    await waitFor(() => expect(screen.queryByTestId('invite-link')).not.toBeNull());
    expect(screen.queryByTestId('invite-made-tester')).toBeNull();
    expect(calls.filter(c => c.method === 'POST').map(c => c.body)).toEqual([
      { name: 'A Made-up Reviewer', email: 'reviewer@example.com', role: 'reviewer' }]);
  });
});
