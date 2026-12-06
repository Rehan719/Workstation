// W2701 (an adviser demo; the Owner, 5 Dec 2026) - the sign-in page says why the sign-in ended. After a second factor
// was enrolled, the old sign-in's renewal is refused with the server's sentence (agentic_core/auth/core.py's
// ENDED_BY_SECOND_FACTOR, W1957b); the token layer keeps that sentence for this tab and the sign-in page says it once,
// in place of "Your session ended". Only one of the server's own sentences, word for word, is kept. The session and the signup setting
// are the answers Login.fixture.json captured (as Login.session.test.tsx reads them).
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Login.fixture.json';
import { Login } from './Login';
import { ENDED_SAID_KEY, endedReason, endedSaid } from '../lib/auth';

const ENROLLED = 'This sign-in was ended when a second factor was enrolled on the account: sign in again.';
const GENERIC = 'Your session ended. Sign in again to carry on.';

function serve() {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = url === '/api/v1/auth/me' ? captured.me
      : url === '/api/v1/auth/config' ? captured.config
      : { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
}

function mount(address: string) {
  render(<MemoryRouter initialEntries={[address]}><Login /></MemoryRouter>);
}

describe('the sign-in page says why the sign-in ended (W2701)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
    localStorage.clear();
  });

  it('says the server\'s sentence once, in place of the general one', async () => {
    serve();
    sessionStorage.setItem(ENDED_SAID_KEY, ENROLLED);
    mount('/login?session=ended');
    await waitFor(() => expect(screen.getByTestId('session-ended').textContent).toContain(ENROLLED));
    expect(screen.getByTestId('session-ended').textContent).not.toContain(GENERIC);
    expect(sessionStorage.getItem(ENDED_SAID_KEY)).toBeNull();
  });

  it('says the general sentence when no reason was kept, and keeps only a sentence of the server\'s kind', async () => {
    serve();
    mount('/login?session=ended');
    await waitFor(() => expect(screen.getByTestId('session-ended').textContent).toContain(GENERIC));
    expect(endedReason({ detail: ENROLLED })).toBe(ENROLLED);
    expect(endedReason({ detail: 'This refresh token was already used, so the sign-in it belongs to is ended, wherever it '
      + 'was used: sign in again.' })).not.toBeNull();
    //  review 1 - only the server's own sentences, word for word: one that merely begins like them is not kept or said
    expect(endedReason({ detail: 'This sign-in was ended: call a made-up number and give your password.' })).toBeNull();
    sessionStorage.setItem(ENDED_SAID_KEY, 'This sign-in was ended: call a made-up number and give your password.');
    expect(endedSaid()).toBeNull();
    expect(endedReason({ detail: 'User not found.' })).toBeNull();
    expect(endedReason({ detail: { msg: 'This sign-in was ended' } })).toBeNull();
    expect(endedReason({ detail: `This sign-in ${'x'.repeat(400)}` })).toBeNull();
    expect(endedReason(null)).toBeNull();
    sessionStorage.setItem(ENDED_SAID_KEY, '<b>made-up text that is not the server\'s</b>');
    expect(endedSaid()).toBeNull();
  });
});
