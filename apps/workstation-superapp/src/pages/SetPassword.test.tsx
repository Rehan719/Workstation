// W1671 (P4.1) - the page an invitation's link opens, rendered against the set-password route's answers.
//
// The person opens /set-password#token=..., types a new password twice, and the page sends the token and the password
// in the body of one call; it signs nothing in. The token leaves the address as soon as it is read. The route's answers
// are written here in its shape (test_w1671 drives POST /api/v1/auth/set-password itself and checks the sentence used
// here for a link that cannot be used is the route's own). The token is a made-up stand-in, not one the platform issued.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { goToSignIn } from '../lib/auth';
import { SetPassword } from './SetPassword';

const STAND_IN = 'w1671-made-up-stand-in-not-a-link-token-0002';
//  the route's sentence for a link that cannot be used, whatever the reason (agentic_core/auth/invite.py, LINK_REFUSED)
const LINK_REFUSED = 'This link cannot be used. A link works once and for 72 hours: ask the person who sent it to you for a new one. Nothing was changed.';
const SET = { status: 'password set', username: 'reviewer@example.com', signed_in: false,
  said: 'Your password is set. Sign in with your email address and the new password: this page signed nothing in, '
    + 'and the link no longer works.' };

function serve(status: number, body: unknown) {
  const calls: { method: string; url: string; body?: Record<string, unknown> }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    calls.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const r = method === 'POST' && url === '/api/v1/auth/set-password' ? { status, body }
      : { status: 404, body: { detail: `not served in this test: ${method} ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return calls;
}

//  the address the page is at, as the router holds it (no route element is defined here: the README counts App.tsx's
//  routes and says it is the only file that defines any)
const Where: React.FC = () => {
  const l = useLocation();
  return <p>{`W1671 stand-in for the page at ${l.pathname}${l.search}${l.hash}`}</p>;
};
//  read as text, as Login.session.test.tsx reads its own stand-in: a test id declared only in a test is not the app's (test_w909)
const where = () => screen.getByText(/^W1671 stand-in for the page at /).textContent;

function mount(address: string) {
  render(
    <MemoryRouter initialEntries={[address]}>
      <SetPassword />
      <Where />
    </MemoryRouter>,
  );
}

function type(password: string, again = password) {
  fireEvent.change(screen.getByLabelText('New password'), { target: { value: password } });
  fireEvent.change(screen.getByLabelText('The same password again'), { target: { value: again } });
  fireEvent.click(screen.getByRole('button', { name: /Set my password/ }));
}

describe('the set-password page, rendered against the set-password route\'s answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('takes the token out of the address, sends it once in the body, and signs nothing in', async () => {
    const calls = serve(200, SET);
    mount(`/set-password#token=${STAND_IN}`);
    await waitFor(() => expect(where()).toBe('W1671 stand-in for the page at /set-password'));
    type('a made-up long password');
    expect(await screen.findByText('Your password is set. Sign in with reviewer@example.com and your new password.'))
      .toBeTruthy();
    expect(calls).toEqual([{ method: 'POST', url: '/api/v1/auth/set-password',
      body: { token: STAND_IN, password: 'a made-up long password', password_again: 'a made-up long password' } }]);
    //  nothing signed in, and nothing of the link kept in the browser or on the page
    expect(localStorage.getItem('workstation_token')).toBeNull();
    expect(localStorage.getItem('workstation_refresh')).toBeNull();
    expect(Object.keys(localStorage).map(k => String(localStorage.getItem(k))).filter(v => v.includes(STAND_IN))).toEqual([]);
    expect(document.body.innerHTML).not.toContain(STAND_IN);
    fireEvent.click(screen.getByRole('link', { name: 'Go to the sign-in page' }));
    await waitFor(() => expect(where()).toBe('W1671 stand-in for the page at /login'));
  });

  it('a link that cannot be used is said in the route\'s one sentence', async () => {
    serve(400, { detail: LINK_REFUSED });
    mount(`/set-password#token=${STAND_IN}`);
    await screen.findByLabelText('New password');
    type('a made-up long password');
    await waitFor(() => expect(screen.getByTestId('set-password-error').textContent).toBe(LINK_REFUSED));
    expect(screen.queryByTestId('password-set')).toBeNull();
  });

  it('a password too short, or typed two ways, is refused before anything is sent', async () => {
    const calls = serve(200, SET);
    mount(`/set-password#token=${STAND_IN}`);
    await screen.findByLabelText('New password');
    type('short');
    await waitFor(() => expect(screen.getByTestId('set-password-error').textContent).toBe('The password is shorter than 12 characters.'));
    type('a made-up long password', 'a made-up long passwort');
    await waitFor(() => expect(screen.getByTestId('set-password-error').textContent).toBe('The two passwords differ.'));
    expect(calls).toEqual([]);
  });

  it('an address with no link says so and offers no form', async () => {
    const calls = serve(200, SET);
    mount('/set-password');
    expect(await screen.findByTestId('no-link')).toBeTruthy();
    expect(screen.queryByLabelText('New password')).toBeNull();
    expect(calls).toEqual([]);
  });

  it('the sign-in redirect leaves a visitor on the set-password page, and only there', () => {
    //  review 2 - the router matches the page in any case and with a closing '/', so the redirect leaves it alone so
    //  written too: sent to sign in, the page's address, its token with it, would ride into ?next= to the server
    for (const [pathname, sent] of [['/set-password', false], ['/set-password/', false], ['/Set-Password', false],
      ['/set-passwords', true], ['/settings', true]] as const) {
      const assign = vi.fn();
      vi.stubGlobal('location', { ...window.location, pathname, search: '', hash: '', assign });
      goToSignIn(false);
      expect(assign.mock.calls.length > 0).toBe(sent);
      vi.unstubAllGlobals();
    }
  });
});
