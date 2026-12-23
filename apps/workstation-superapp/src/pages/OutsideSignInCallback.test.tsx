// G58 (FU-2862; P6.1 clause 2) - the page an outside provider sends the browser back to, rendered against the callback
// route's answers written in its shape (agentic_core/auth/outside_signin.py: the token pair with return_to, a link's
// sentence, a refusal's detail). The sign-in keeps the pair as the password sign-in does and goes back to the path the
// sign-in started from, only ever on this site; a refusal is said in the server's words and keeps nothing; the code and
// state are sent once. Made-up stand-ins only: no token here is one the platform issued.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { OutsideSignInCallback } from './OutsideSignInCallback';

function serve(status: number, body: unknown) {
  const calls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    calls.push(url);
    const r = url.startsWith('/api/v1/auth/outside/callback?') ? { status, body }
      : { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return calls;
}

const Where: React.FC = () => { const l = useLocation(); return <p>{`G58 stand-in for the page at ${l.pathname}`}</p>; };

describe('OutsideSignInCallback (G58, FU-2862)', () => {
  beforeEach(() => { localStorage.clear(); });
  afterEach(() => { vi.unstubAllGlobals(); });

  it('keeps the pair as the password sign-in does and goes back to the path the sign-in started from', async () => {
    const calls = serve(200, { access_token: 'g58-made-up-access', refresh_token: 'g58-made-up-refresh',
      token_type: 'bearer', expires_in: 3600, return_to: '/my-work' });
    render(<MemoryRouter initialEntries={['/signin/outside/callback?code=c-1&state=s-1']}>
      <OutsideSignInCallback /><Where /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText('G58 stand-in for the page at /my-work')).toBeTruthy());
    expect(localStorage.getItem('workstation_token')).toBe('g58-made-up-access');
    expect(localStorage.getItem('workstation_refresh')).toBe('g58-made-up-refresh');
    expect(calls).toEqual(['/api/v1/auth/outside/callback?code=c-1&state=s-1']);
  });

  it('never goes to another site, whatever the answer says', async () => {
    serve(200, { access_token: 'a', refresh_token: 'r', return_to: '//elsewhere.example/x' });
    render(<MemoryRouter initialEntries={['/signin/outside/callback?code=c&state=s']}>
      <OutsideSignInCallback /><Where /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText('G58 stand-in for the page at /')).toBeTruthy());
  });

  it("says a refusal in the server's words and keeps nothing", async () => {
    const detail = "This sign-in's state is unknown, used already or expired, so it is refused and nothing was sent to the provider. Start again.";
    serve(400, { detail });
    render(<MemoryRouter initialEntries={['/signin/outside/callback?code=c&state=s']}><OutsideSignInCallback /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('outside-callback-said').textContent).toContain(detail));
    expect(localStorage.getItem('workstation_token')).toBeNull();
  });

  it("says a link's sentence", async () => {
    serve(200, { linked: true, return_to: '/settings', said: 'Your account is linked to this outside sign-in.' });
    render(<MemoryRouter initialEntries={['/signin/outside/callback?code=c&state=s']}><OutsideSignInCallback /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('outside-callback-said').textContent)
      .toBe('Your account is linked to this outside sign-in.'));
    expect(localStorage.getItem('workstation_token')).toBeNull();
  });
});

// G70 (FU-2928; P6.1 clause 2) - the second factor's step on the callback page: the server's 401 with a step token (as
// agentic_core/auth/second_factor.needed_answer writes it), the code asked for, nothing sent until one is typed, and the
// pair kept only from the verify route's answer. Made-up stand-ins only.
describe('OutsideSignInCallback takes the second factor (G70, FU-2928)', () => {
  beforeEach(() => { localStorage.clear(); });
  afterEach(() => { vi.unstubAllGlobals(); });

  function serveStep(verify: { status: number; body: unknown }) {
    const calls: { url: string; body?: string }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { body?: string }) => {
      calls.push({ url, body: init?.body });
      const r = url.startsWith('/api/v1/auth/outside/callback?')
        ? { status: 401, body: { detail: 'G70 stand-in: this account asks for its second factor.', second_factor_needed: true,
          step_token: 'g70-made-up-step', step_token_minutes: 5 } }
        : url === '/api/v1/auth/second-factor/verify' ? verify
          : { status: 404, body: { detail: `not served in this test: ${url}` } };
      return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
    }));
    return calls;
  }

  it('asks for the code, sends the step token with it, and keeps the pair from the verify answer', async () => {
    const calls = serveStep({ status: 200, body: { access_token: 'g70-made-up-access', refresh_token: 'g70-made-up-refresh' } });
    render(<MemoryRouter initialEntries={['/signin/outside/callback?code=c&state=s']}><OutsideSignInCallback /><Where /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('outside-callback-said').textContent)
      .toBe('G70 stand-in: this account asks for its second factor.'));
    const verify = screen.getByTestId('outside-second-factor-verify') as HTMLButtonElement;
    expect(verify.disabled).toBe(true);                       // nothing is sent until a code is typed
    expect(localStorage.getItem('workstation_token')).toBeNull();
    fireEvent.change(screen.getByTestId('outside-second-factor-code'), { target: { value: '123456' } });
    fireEvent.click(verify);
    await waitFor(() => expect(screen.getByText('G58 stand-in for the page at /')).toBeTruthy());
    expect(localStorage.getItem('workstation_token')).toBe('g70-made-up-access');
    expect(calls[1]).toEqual({ url: '/api/v1/auth/second-factor/verify', body: JSON.stringify({ step_token: 'g70-made-up-step', code: '123456' }) });
    expect(JSON.stringify(localStorage)).not.toContain('g70-made-up-step');
  });

  it("says a wrong code in the server's words and keeps nothing", async () => {
    serveStep({ status: 401, body: { detail: 'G70 stand-in: that code is not right. Nothing was kept.' } });
    render(<MemoryRouter initialEntries={['/signin/outside/callback?code=c&state=s']}><OutsideSignInCallback /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('outside-second-factor-code')).toBeTruthy());
    fireEvent.change(screen.getByTestId('outside-second-factor-code'), { target: { value: '000000' } });
    fireEvent.click(screen.getByTestId('outside-second-factor-verify'));
    await waitFor(() => expect(screen.getByTestId('outside-callback-said').textContent)
      .toBe('G70 stand-in: that code is not right. Nothing was kept.'));
    expect(localStorage.getItem('workstation_token')).toBeNull();
  });
});
