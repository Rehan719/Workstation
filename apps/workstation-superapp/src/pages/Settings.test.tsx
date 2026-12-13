// W980 (FU-399 part 13) — the Settings page, rendered against its routes' own answers.
//
// Settings holds three records a person keeps: their profile (exactly what is added to their prompts), the avatar's
// clearance records (what they approved the avatar for, and the Owner's reply goals), and the protected-entities
// record the Owner names their own enterprises on. Each is three-state: read and empty, read and holding something,
// or NOT READ, and the third must never be said as the first. This mounts the real page against the answers the routes
// gave on a fresh store (Settings.fixture.json, captured by w980_capture.py: a made-up profile, a made-up approval, and
// one entity the capture established in its own store and named), drives it as a person would, and has the server
// refuse each read and each write.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { PROFILE_FIELDS } from '../lib/userProfile';
import captured from './Settings.fixture.json';
import { Settings } from './Settings';

type Reply = { status: number; body?: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const refused = (status: number, detail: string): Reply => ({ status, body: { detail } });

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const clone = (x: any) => JSON.parse(JSON.stringify(x));

// answer each "METHOD url" with the captured answer, or with what a case puts in its place (a reply, or a function
// for a read whose answer changes after a write)
function serve(over: Record<string, Reply | (() => Reply)> = {}) {
  const calls: { method: string; url: string; body?: unknown }[] = [];
  const base: Record<string, Reply> = {
    'GET /api/v1/user/profile': ok(captured.profile_empty),
    'PUT /api/v1/user/profile': ok(captured.profile_put),
    'GET /api/v1/avatar/ratifications': ok(captured.ratifications_empty),
    'POST /api/v1/avatar/ratifications': ok(captured.ratification_recorded),
    'GET /api/v1/avatar/balance-objectives': ok(captured.goals),
    'GET /api/v1/economy/protected-entities': ok(captured.protected_unnamed),
    'PUT /api/v1/economy/protected-entities': ok(captured.protected_put),
    //  CHANGED ON PURPOSE (2026-12-05, W2407 first-impression): the protected-entities panel is drawn, and read, only
    //  once the session says an administrator or sign-in off; the session answers sign-in off
    'GET /api/v1/auth/me': ok({ auth_enabled: false }),
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    const key = `${method} ${url}`;
    calls.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const r = key in over ? over[key] : base[key];
    const reply = (typeof r === 'function' ? r() : r) ?? refused(404, `not served in this test: ${key}`);
    return { ok: reply.status < 400, status: reply.status, statusText: '', json: async () => reply.body };
  }));
  return calls;
}

const NOTHING_SAVED = 'Nothing saved — no profile is added to your prompts.';
const preambleShown = (text: string) => screen.findByText(text, { selector: 'pre', normalizer: s => s });

describe('Settings, rendered against its routes\' own answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('a profile never filled in says nothing is saved, with every field empty', async () => {
    const calls = serve();
    render(<Settings />);
    await screen.findByTestId('avatar-ratifications-none');
    await waitFor(() => expect(calls.some(c => c.method === 'GET' && c.url === '/api/v1/user/profile')).toBe(true));
    expect(screen.getByText(NOTHING_SAVED)).toBeTruthy();
    expect(screen.queryByTestId('profile-unread')).toBeNull();
    for (const f of PROFILE_FIELDS) expect((screen.getByLabelText(f.label) as HTMLTextAreaElement).value).toBe('');
    // W1976 (F06) - the realm's line says where the realm goes: Genesis journeys and every domain tool
    await waitFor(() => expect(screen.getByTestId('realm-means').textContent).toContain(
      'The realm is passed to Genesis journeys and to every domain tool.'));
    // W1976 (F06) - the approvals list says, in its own place, that no approval is recorded
    await waitFor(() => expect(screen.getByTestId('avatar-ratifications').contains(screen.getByTestId('avatar-ratifications-none'))).toBe(true));
  });

  it('a saved profile shows each field and exactly what the server adds to prompts', async () => {
    serve({ 'GET /api/v1/user/profile': ok(captured.profile_saved) });
    render(<Settings />);
    expect(await preambleShown(captured.profile_saved.preamble_preview)).toBeTruthy();
    for (const f of PROFILE_FIELDS) {
      expect((screen.getByLabelText(f.label) as HTMLTextAreaElement).value).toBe(captured.profile_saved.profile[f.key]);
    }
    expect(screen.queryByText(NOTHING_SAVED)).toBeNull();
  });

  it('saving sends the form and shows the preamble the server built', async () => {
    const calls = serve();
    render(<Settings />);
    await screen.findByTestId('avatar-ratifications-none');
    for (const f of PROFILE_FIELDS) {
      fireEvent.change(screen.getByLabelText(f.label), { target: { value: captured.profile_put.profile[f.key] } });
    }
    fireEvent.click(screen.getByRole('button', { name: 'Save profile' }));
    expect(await preambleShown(captured.profile_put.preamble_preview)).toBeTruthy();
    expect(calls.find(c => c.method === 'PUT' && c.url === '/api/v1/user/profile')?.body).toEqual(captured.profile_put.profile);
  });

  it('a profile that could not be read is said with the server\'s reason, never as nothing saved', async () => {
    serve({ 'GET /api/v1/user/profile': refused(503, 'the profile store is busy') });
    render(<Settings />);
    const said = await screen.findByTestId('profile-unread');
    expect(said.textContent).toContain('Your stored profile could not be read — Failed (HTTP 503): the profile store is busy.');
    expect(said.textContent).toContain('saving now would replace it');
    expect(screen.queryByText(NOTHING_SAVED)).toBeNull();
  });

  it('a refused save says the server\'s reason and is never shown as saved', async () => {
    const detail = 'w980 the stored profile could not be read whole; your profile was NOT overwritten, so nothing stored was lost';
    serve({ 'PUT /api/v1/user/profile': refused(503, detail) });
    render(<Settings />);
    await screen.findByTestId('avatar-ratifications-none');
    fireEvent.change(screen.getByLabelText(PROFILE_FIELDS[0].label), { target: { value: 'w980 a made-up line' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save profile' }));
    expect(await screen.findByText(`Failed (HTTP 503): ${detail}`)).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Saved' })).toBeNull();
    expect(screen.getByText(NOTHING_SAVED)).toBeTruthy();
  });

  it('a stored profile read only in part is said before anything is saved over it', async () => {
    const part = clone(captured.profile_empty);
    part.profile_is_incomplete = true;
    part.store_incomplete = 'w980 the stored document ended early';
    serve({ 'GET /api/v1/user/profile': ok(part) });
    render(<Settings />);
    const said = await screen.findByTestId('profile-store-incomplete');
    await waitFor(() => expect(screen.getByTestId('profile-store-incomplete').getAttribute('title')).toBe('w980 the stored document ended early'));
    expect(screen.queryByText(NOTHING_SAVED)).toBeNull();
  });

  it('a refused delete says the server\'s reason, and the profile stays shown', async () => {
    serve({ 'GET /api/v1/user/profile': ok(captured.profile_saved),
            'DELETE /api/v1/user/profile?confirm=delete%20my%20profile': refused(503, 'Profile busy — please retry.') });
    render(<Settings />);
    await preambleShown(captured.profile_saved.preamble_preview);
    fireEvent.click(screen.getByRole('button', { name: 'Delete profile' }));
    //  W1797 (G14): asked first, and held for the words typed back; the route is sent them
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: 'delete my profile' } });
    fireEvent.click(screen.getByTestId('ask-choose-delete'));
    expect(await screen.findByText('Failed (HTTP 503): Profile busy — please retry.')).toBeTruthy();
    expect(screen.getByText(captured.profile_saved.preamble_preview, { selector: 'pre', normalizer: s => s })).toBeTruthy();
  });

  it('approvals: none is said only when they were read, an unread list is said as unread, and a recorded one is listed', async () => {
    serve();
    const a = render(<Settings />);
    await waitFor(() => expect(screen.getByTestId('avatar-ratifications-none').textContent).toBe(
      'No approval is recorded, so replies are not cleared by the chain.'));
    expect(screen.getByTestId('avatar-clearance-panel').textContent).toContain(
      `High-impact modes (${captured.ratifications_empty.high_impact_modes.join(', ')}) also need the Owner's co-signature.`);
    a.unmount();

    serve({ 'GET /api/v1/avatar/ratifications': refused(503, 'the approvals store could not be read') });
    const b = render(<Settings />);
    await waitFor(() => expect(screen.getByTestId('avatar-ratifications-unread').textContent).toBe(
      'The approvals were not read, so whether one is recorded is not known.'));
    expect(screen.getByTestId('avatar-clearance-error').textContent).toBe(
      'The avatar\'s clearance records could not be read: Failed (HTTP 503): the approvals store could not be read');
    expect(screen.queryByTestId('avatar-ratifications-none')).toBeNull();
    b.unmount();

    let recorded = false;
    const calls = serve({
      'GET /api/v1/avatar/ratifications': () => ok(recorded ? captured.ratifications : captured.ratifications_empty),
      'POST /api/v1/avatar/ratifications': () => { recorded = true; return ok(captured.ratification_recorded); },
    });
    render(<Settings />);
    await screen.findByTestId('avatar-ratifications-none');
    const purpose = captured.ratification_recorded.ratification.purpose;
    fireEvent.change(screen.getByTestId('avatar-ratification-purpose'), { target: { value: purpose } });
    fireEvent.click(screen.getByTestId('avatar-ratification-record'));
    const r = captured.ratifications.ratifications[0];
    expect(await screen.findByText(`${r.purpose} · modes ${r.modes.join(', ')} · signed by ${r.signatories.join(', ')}`)).toBeTruthy();
    expect(screen.queryByTestId('avatar-ratifications-none')).toBeNull();
    expect(calls.find(c => c.method === 'POST')?.body).toEqual({ purpose, modes: ['instructor'] });
  });

  it('reply goals: none recorded is said with the record\'s basis; a failed read is said as not read, never as none', async () => {
    serve();
    const a = render(<Settings />);
    await waitFor(() => expect(screen.getByTestId('avatar-balance-goals').textContent).toBe(
      `Reply goals (set by the Owner): none recorded — ${captured.goals.basis}`));
    await waitFor(() => expect(screen.getByTestId('avatar-approval-without-goals').textContent).toContain(captured.goals.basis));
    a.unmount();

    serve({ 'GET /api/v1/avatar/balance-objectives': refused(503, 'the goals record could not be read') });
    render(<Settings />);
    await waitFor(() => expect(screen.getByTestId('avatar-balance-goals').textContent).toBe(
      'Reply goals (set by the Owner): not read — Failed (HTTP 503): the goals record could not be read'));
    expect(screen.getByTestId('avatar-balance-goals').textContent).not.toContain('none recorded');
    expect(screen.queryByTestId('avatar-approval-without-goals')).toBeNull();
    // the approvals were read, so the list says what it read
    expect(screen.getByTestId('avatar-ratifications-none')).toBeTruthy();
  });

  it('the protected record is said in the server\'s words; naming one records and lists it; a refusal is said once', async () => {
    let named = false;
    const calls = serve({
      'GET /api/v1/economy/protected-entities': () => ok(named ? captured.protected_named : captured.protected_unnamed),
      'PUT /api/v1/economy/protected-entities': () => { named = true; return ok(captured.protected_put); },
    });
    const a = render(<Settings />);
    await waitFor(() => expect(screen.getByTestId('protected-entities-rule').textContent).toBe(captured.protected_unnamed.rule));
    expect(screen.getByTestId('protected-entities-state').textContent).toBe(captured.protected_unnamed.basis);
    const save = screen.getByTestId('protected-entities-save') as HTMLButtonElement;
    expect(save.disabled).toBe(true);
    const [id, why] = Object.entries(captured.protected_named.named)[0];
    fireEvent.change(screen.getByLabelText('Enterprise id 1'), { target: { value: id } });
    fireEvent.change(screen.getByLabelText('Why enterprise 1 is protected'), { target: { value: why } });
    expect(save.disabled).toBe(true);
    fireEvent.click(screen.getByLabelText('This is the Owner\'s own direction.'));
    fireEvent.click(save);
    await waitFor(() => expect(screen.getByTestId('protected-entities-saved').textContent).toBe(captured.protected_put.basis));
    expect(calls.find(c => c.method === 'PUT' && c.url === '/api/v1/economy/protected-entities')?.body).toEqual(
      { entities: { [id]: why }, owner_confirms: true });
    await waitFor(() => expect(screen.getByTestId('protected-entities-list').textContent).toContain(`${id} · ${why}`));
    expect(screen.getByTestId('protected-entities-list').textContent).toContain(`${captured.protected_named.apex[0]} · the apex`);
    expect(screen.getByTestId('protected-entities-state').textContent).toBe(captured.protected_named.basis);
    a.unmount();

    serve({ 'PUT /api/v1/economy/protected-entities': { status: captured.protected_refused.status, body: captured.protected_refused.body } });
    render(<Settings />);
    await screen.findByTestId('protected-entities-rule');
    fireEvent.change(screen.getByLabelText('Enterprise id 1'), { target: { value: 'w980-no-such-entity' } });
    fireEvent.change(screen.getByLabelText('Why enterprise 1 is protected'), { target: { value: 'a made-up reason' } });
    fireEvent.click(screen.getByLabelText('This is the Owner\'s own direction.'));
    fireEvent.click(screen.getByTestId('protected-entities-save'));
    const err = await screen.findByTestId('protected-entities-error');
    await waitFor(() => expect(screen.getByTestId('protected-entities-error').textContent).toBe(`Failed (HTTP ${captured.protected_refused.status}): ${captured.protected_refused.body.detail}`));
    expect(err.textContent?.match(/Not recorded:/g)).toHaveLength(1);
  });
});

// W1900 (P6.1 clause 1; the sign-out-everywhere rider) - THE SECURITY PANEL, against the routes' answers in their shape
// (written here: the shipped store has sign-in off, so a second factor's answers cannot be captured from it; the
// sentences are agentic_core/auth/second_factor.py's and core.py's sign-out-everywhere's).
describe('Settings, the security panel', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });
  const STATUS_OFF = { auth_enabled: true, enrolled: false, pending: false, required: false, required_why: null,
    enrolled_at: null, recovery_codes_left: 0,
    said: 'No second factor: a sign-in asks for the password only. Enrolling one is your choice.' };
  const STARTED = { secret: 'W1900AMADEUPSECRETFORTHETEST', otpauth_uri: 'otpauth://totp/Workstation:w1900-made-up?secret=W1900AMADEUPSECRETFORTHETEST',
    digits: 6, period_seconds: 30, said: 'Shown once: add this secret to your authenticator app.' };
  const CODES = ['aaaa-bbbb-cccc', 'dddd-eeee-ffff', '1111-2222-3333', '4444-5555-6666', '7777-8888-9999',
    'abcd-ef01-2345', '6789-abcd-ef01', '2345-6789-abcd', 'ef01-2345-6789', 'a1b2-c3d4-e5f6'];
  const CONFIRMED = { enrolled: true, recovery_codes: CODES,
    shown_once: 'Shown once: these recovery codes are not shown again, by any page or route. Each works once, in place of a code from the app. Keep them somewhere safe.',
    said: 'A second factor now guards this account. Every sign-in it held is ended, this one\'s included: sign in again, with the password and then a code from the app.' };

  it('recovery codes render once, with "shown once", and a later read shows none', async () => {
    let status: unknown = STATUS_OFF;
    const calls = serve({
      'GET /api/v1/auth/second-factor/status': () => ok(status),
      'POST /api/v1/auth/second-factor/enrol': ok(STARTED),
      'POST /api/v1/auth/second-factor/confirm': () => { status = { ...STATUS_OFF, enrolled: true, recovery_codes_left: 10,
        said: 'A second factor guards this account\'s sign-in (enrolled 2026-12-05); 10 recovery code(s) unused. Recovery codes are never shown again.' };
        return ok(CONFIRMED); },
    });
    render(<Settings />);
    await waitFor(() => expect(screen.getByTestId('security-status').textContent).toBe(STATUS_OFF.said));
    fireEvent.click(screen.getByTestId('enrol-start'));
    await waitFor(() => expect(screen.getByTestId('enrol-secret').textContent).toBe(STARTED.secret));
    expect((screen.getByTestId('enrol-confirm') as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByTestId('enrol-code'), { target: { value: '123456' } });
    //  review 1 - the password is asked again: nothing is sent until it is typed
    expect((screen.getByTestId('enrol-confirm') as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByTestId('enrol-password'), { target: { value: 'a made-up password' } });
    fireEvent.click(screen.getByTestId('enrol-confirm'));
    await waitFor(() => expect(screen.getByTestId('recovery-codes').textContent).toContain(CONFIRMED.shown_once));
    for (const c of CODES) expect(screen.getAllByText(c)).toHaveLength(1);
    expect(screen.queryByTestId('enrol-secret')).toBeNull();
    expect(calls.find(c => c.url === '/api/v1/auth/second-factor/confirm')?.body).toEqual({ code: '123456', password: 'a made-up password' });
    //  a second mount reads the status again: no code is shown, only a count
    render(<Settings />);
    await waitFor(() => expect(screen.getAllByTestId('security-status').some(e => /10 recovery code\(s\) unused/.test(e.textContent ?? ''))).toBe(true));
    for (const c of CODES) expect(screen.getAllByText(c)).toHaveLength(1);
  });

  it('sign out everywhere says what it ends and keeps, asks once, then says the route\'s answer', async () => {
    const OUT = { ended: 2, api_keys_kept: 1, other_accounts: 'No other account\'s sign-ins were touched.',
      said: 'Every sign-in this account held is ended (2): each of its tokens, this one\'s included, is refused from its next request, so sign in again. Its API keys are not sign-ins and are kept (1); revoke one with DELETE /api/v1/auth/api-key/KEY_ID.' };
    const calls = serve({
      'GET /api/v1/auth/second-factor/status': ok(STATUS_OFF),
      'POST /api/v1/auth/sign-out-everywhere': ok(OUT),
    });
    render(<Settings />);
    fireEvent.click(await screen.findByTestId('sign-out-everywhere'));
    expect(screen.getByTestId('sign-out-everywhere-ask').textContent).toMatch(/API keys are not sign-ins and are kept/);
    expect(calls.filter(c => c.url === '/api/v1/auth/sign-out-everywhere')).toHaveLength(0);
    fireEvent.click(screen.getByTestId('sign-out-everywhere-yes'));
    await waitFor(() => expect(screen.getByTestId('signed-out-everywhere').textContent).toContain(OUT.said));
    expect(calls.filter(c => c.url === '/api/v1/auth/sign-out-everywhere' && c.method === 'POST')).toHaveLength(1);
  });

  it('with sign-in off the panel offers neither', async () => {
    serve({ 'GET /api/v1/auth/second-factor/status': ok({ auth_enabled: false, enrolled: false, required: false,
      said: 'Sign-in is off on this platform (single-user mode), so there is no sign-in for a second factor to guard. Nothing was changed.' }) });
    render(<Settings />);
    await waitFor(() => expect(screen.getByTestId('security-sign-in-off').textContent).toMatch(/^Sign-in is off/));
    expect(screen.queryByTestId('sign-out-everywhere')).toBeNull();
    expect(screen.queryByTestId('enrol-start')).toBeNull();
  });
});
