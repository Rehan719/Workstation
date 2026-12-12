// W2406 (merged round G12, D04; P11.12) - THE ONE DOCK, RESIZED BY KEYBOARD, REMEMBERED PER SIGN-IN, WITH A FOCUS MODE.
//
// The real Shell, Header, Dock and FourthColumn are mounted (the sidebar, the avatar's figure and the shell's hooks are
// stand-ins, as in Shell.overlays.w2405.test.tsx). The dock's history reads the routes' own answers W1067 captured
// (FourthColumn.fixture.json: the sessions route empty, and after a session was opened and a made-up question asked;
// the commit log of a made-up repository). The sign-ins are made-up tokens in the shape the sign-in hands out, each
// naming a made-up account (lib/sameSignIn.ts reads its uid); the entities are made-up ids in the cockpit's ?vsb=.
// Saved layouts and focus mode are held with the light theme (H41): a provider given the open list stands for an
// account the hold opens for, a provider given the dark list alone for every other account.
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter, useNavigate } from 'react-router-dom';
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';

import captured from './FourthColumn.fixture.json';
import type { UseAvatarSessionReturn } from '../../hooks/useAvatarSession';

const session = {
  messages: [], input: '', setInput: () => undefined, sending: false, notice: null, sendError: null, context: 'general',
  sendMessage: () => undefined, clearConversation: () => undefined, pendingImage: null, setPendingImage: () => undefined,
  handleImageFile: () => undefined, speakReplies: false, setSpeakReplies: () => undefined,
} as unknown as UseAvatarSessionReturn;

vi.mock('../../hooks/useAvatarSession', () => ({ useAvatarSession: () => session }));
vi.mock('../../lib/useIdentity', () => ({ useIdentity: () => null }));
vi.mock('../../hooks/useWorkstationBiometrics', () => ({ useWorkstationBiometrics: () => ({ streamsServed: false }) }));
vi.mock('../../hooks/useResilientWebSocket', () => ({ useResilientWebSocket: () => undefined }));
vi.mock('./Sidebar', () => ({ Sidebar: () => <nav aria-label="made-up navigation"><button type="button">Dashboard</button></nav> }));
vi.mock('../avatar/AvatarWidget', () => ({ AvatarWidget: () => null }));
vi.mock('../avatar/VoiceVisualizer', () => ({ VoiceVisualizer: () => null }));
vi.mock('../ReviewBand', () => ({ ReviewBand: () => null }));
vi.mock('../BiometricStatus', () => ({ BiometricStatus: () => <p>made-up vitals</p> }));
vi.mock('@workstation/ui', async (orig) => ({ ...(await orig<object>()), CommandCenter: () => <p>made-up channels</p> }));
vi.mock('../NativeAgentPanel', () => ({ NativeAgentPanel: () => <p>made-up agents</p> }));

import { Shell } from './Shell';
import { ThemeProvider, type Appearance } from '../../theme/ThemeContext';
import { setTechnicalDetails } from '../TechnicalDetails';
import { LAYOUT_PREFIX } from '../../lib/layoutMemory';
import { clearToken, getToken, setToken } from '../../lib/auth';

type Answer = { status: number; body: unknown };
const SESSIONS = '/api/v1/avatar/sessions';
const GIT = '/api/v1/workstation/git-history';
const OPEN: Appearance[] = ['dark', 'light', 'system'];   // the hold opens (a review account)
const HELD: Appearance[] = ['dark'];                      // held: every other account
const LISTED = captured.sessions_after.body;

//  a token in the shape the sign-in hands out, issued to one made-up account (nothing here checks a signature)
const tokenFor = (uid: string) => {
  const claims = btoa(JSON.stringify({ sub: `made-up-${uid}`, uid, type: 'access' })).replace(/=+$/, '')
    .replace(/\+/g, '-').replace(/\//g, '_');
  return `w2406-made-up-head.${claims}.w2406-made-up-signature`;
};
const A = 'w2406-made-up-account-a';
const B = 'w2406-made-up-account-b';

//  the sessions route answers each read with the next answer in the list (the last stays); git answers its capture
function serve(sessions: (Answer | Promise<Answer>)[]) {
  const reads: string[] = [];
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    reads.push(url);
    if (url === SESSIONS) {
      const a = await (sessions.length > 1 ? sessions.shift()! : sessions[0]);
      return { status: a.status, data: a.body } as never;
    }
    if (url === GIT) return { status: 200, data: captured.git_history.body } as never;
    throw Object.assign(new Error('not served here'), { isAxiosError: true, response: { status: 404, data: {} } });
  });
  return reads;
}

//  the page: a made-up draft, and a link to another entity's cockpit
const Page: React.FC = () => {
  const nav = useNavigate();
  return (
    <div>
      <textarea aria-label="a made-up draft" />
      <button type="button" onClick={() => nav('/vsb-cockpit?vsb=vsb-w2406-made-up-y')}>open entity Y</button>
    </div>
  );
};

const mount = (available: Appearance[], at = '/vsb-cockpit?vsb=vsb-w2406-made-up-x') => render(
  <ThemeProvider available={available}>
    <MemoryRouter initialEntries={[at]}><Shell>{() => <Page />}</Shell></MemoryRouter>
  </ThemeProvider>);

const dock = () => screen.getByTestId('shell-dock');
const handle = () => screen.getByRole('separator', { name: 'Resize the dock' });
const kept = () => Object.keys(localStorage).filter(k => k.startsWith(LAYOUT_PREFIX));

beforeAll(() => {
  Element.prototype.scrollIntoView = vi.fn();
  if (!('ResizeObserver' in globalThis)) (globalThis as any).ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
});
const realMatch = window.matchMedia;
beforeEach(() => {
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener: () => undefined,
    removeEventListener: () => undefined })) as unknown as typeof window.matchMedia;
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: false, status: 404, json: async () => ({ detail: `not served here: ${url}` }) })));
  localStorage.clear();
});
afterEach(() => {
  window.matchMedia = realMatch;
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  document.documentElement.removeAttribute('dir');
  localStorage.clear();
});

describe('the one dock (W2406, P11.12)', () => {
  it('is one dock with four tabs; its handle is labelled and moves with the arrow keys, Home and End', () => {
    serve([captured.sessions_after]);
    mount(HELD);
    expect(within(dock()).getAllByRole('tab').map(t => t.textContent)).toEqual(['Assistant', 'History', 'Channels', 'Agents']);
    expect(dock().className).toContain('ws-dock-default');            // the default: index.css's clamp
    const h = handle();
    expect(h.getAttribute('tabindex')).toBe('0');
    fireEvent.keyDown(h, { key: 'ArrowLeft' });                        // towards the page: wider
    expect(dock().className).toContain('w-[400px]');
    expect(handle().getAttribute('aria-valuenow')).toBe('400');
    fireEvent.keyDown(handle(), { key: 'ArrowRight' });
    expect(dock().className).toContain('w-[384px]');
    fireEvent.keyDown(handle(), { key: 'Home' });
    expect(dock().className).toContain('w-[288px]');
    fireEvent.keyDown(handle(), { key: 'End' });
    expect(dock().className).toContain('w-[560px]');
    expect(handle().getAttribute('aria-valuenow')).toBe('560');
    //  mirrored (Arabic, Urdu): the dock is at the left, so the right arrow widens it
    document.documentElement.setAttribute('dir', 'rtl');
    fireEvent.keyDown(handle(), { key: 'Home' });
    fireEvent.keyDown(handle(), { key: 'ArrowRight' });
    expect(dock().className).toContain('w-[304px]');
    //  the footer's handle and the navigation's handle: labelled, and moved by keys too
    const foot = screen.getByRole('separator', { name: 'Resize footer height' });
    expect(foot.getAttribute('tabindex')).toBe('0');
    fireEvent.keyDown(foot, { key: 'ArrowUp' });
    expect(foot.getAttribute('aria-valuenow')).toBe('112');
    fireEvent.keyDown(foot, { key: 'End' });
    expect(foot.getAttribute('aria-valuenow')).toBe('384');
    fireEvent.keyDown(foot, { key: 'Home' });
    expect(foot.getAttribute('aria-valuenow')).toBe('80');
    const nav = screen.getByRole('separator', { name: 'Resize the navigation' });
    expect(nav.getAttribute('tabindex')).toBe('0');
  });

  it('folds to its rail and opens a tab from it; the vitals are in its expert view only with technical details on', async () => {
    serve([captured.sessions_after]);
    mount(HELD);
    expect(screen.queryByText('made-up vitals')).toBeNull();          // the footer no longer draws them
    act(() => { setTechnicalDetails(true); });
    expect(within(screen.getByTestId('dock-expert')).getByText('made-up vitals')).toBeInTheDocument();
    act(() => { setTechnicalDetails(false); });
    expect(screen.queryByTestId('dock-expert')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Fold the dock to its rail' }));
    expect(dock().className).toContain('w-14');
    expect(screen.queryByRole('separator', { name: 'Resize the dock' })).toBeNull();
    fireEvent.click(within(screen.getByTestId('dock-rail')).getByRole('button', { name: 'Channels' }));
    expect(screen.getByRole('tab', { name: 'Channels' }).getAttribute('aria-selected')).toBe('true');
    expect(screen.getByText('made-up channels')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: 'History' }));
    await waitFor(() => expect(screen.getByText(`${LISTED[0].message_count} msg`)).toBeInTheDocument());
    //  the tabs move as a tab list: the arrow keys, End and Home, focus following
    const history = screen.getByRole('tab', { name: 'History' });
    fireEvent.keyDown(history, { key: 'ArrowRight' });
    expect(screen.getByRole('tab', { name: 'Channels' }).getAttribute('aria-selected')).toBe('true');
    expect(document.activeElement).toBe(screen.getByRole('tab', { name: 'Channels' }));
    fireEvent.keyDown(document.activeElement!, { key: 'End' });
    expect(screen.getByRole('tab', { name: 'Agents' }).getAttribute('aria-selected')).toBe('true');
    fireEvent.keyDown(document.activeElement!, { key: 'Home' });
    expect(screen.getByRole('tab', { name: 'Assistant' }).getAttribute('aria-selected')).toBe('true');
    expect(screen.getByRole('tab', { name: 'Assistant' }).getAttribute('tabindex')).toBe('0');
  });

  it('resets: the defaults drawn again and this sign-in\'s kept layout removed', () => {
    serve([captured.sessions_after]);
    setToken(tokenFor(A));
    mount(OPEN);
    fireEvent.keyDown(handle(), { key: 'End' });
    expect(JSON.parse(localStorage.getItem(`${LAYOUT_PREFIX}${A}`)!).dockWidth).toBe(560);
    fireEvent.click(screen.getByRole('button', { name: 'Reset the layout' }));
    expect(dock().className).toContain('ws-dock-default');
    expect(kept()).toEqual([]);
  });

  it('keeps a layout under the sign-in that made it: absent under another, and gone at sign-out', () => {
    serve([captured.sessions_after]);
    setToken(tokenFor(A));
    mount(OPEN);
    fireEvent.keyDown(handle(), { key: 'End' });
    fireEvent.click(screen.getByRole('tab', { name: 'Agents' }));
    expect(kept()).toEqual([`${LAYOUT_PREFIX}${A}`]);
    act(() => { setToken(tokenFor(B)); });                               // B signs in over A
    expect(dock().className).toContain('ws-dock-default');
    expect(screen.getByRole('tab', { name: 'Assistant' }).getAttribute('aria-selected')).toBe('true');
    expect(kept()).toEqual([]);                                         // A's layout is gone, B has none
    fireEvent.keyDown(handle(), { key: 'Home' });
    expect(kept()).toEqual([`${LAYOUT_PREFIX}${B}`]);
    act(() => { clearToken(); });                                        // sign-out
    expect(kept()).toEqual([]);
    expect(dock().className).toContain('ws-dock-default');
  });

  it('does not carry one sign-in\'s focus mode to the next', () => {
    serve([captured.sessions_after]);
    setToken(tokenFor(A));
    mount(OPEN);
    fireEvent.click(screen.getByRole('button', { name: 'Focus mode' }));
    expect(screen.getByTestId('shell-nav').className).toBe('hidden');
    act(() => { setToken(tokenFor(B)); });                               // B signs in over A
    expect(screen.getByRole('button', { name: 'Focus mode' }).getAttribute('aria-pressed')).toBe('false');
    expect(screen.getByTestId('shell-nav').className).toBe('contents');
    expect(dock().className.split(' ')).not.toContain('hidden');
  });

  it('holds a new sign-in until its own answer arrives: nothing is saved under the last person\'s answer', async () => {
    serve([captured.sessions_after]);
    let letB: (open: boolean) => void = () => undefined;
    const bAnswer = new Promise<boolean>(go => { letB = go; });
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (url !== '/api/v1/appearance/hold') return { ok: false, status: 404, json: async () => ({ detail: 'not served here' }) };
      const open = getToken() === tokenFor(B) ? await bAnswer : true;       // A's answer: open; B's: held back
      return { ok: true, status: 200, json: async () => ({ hold: 'H41', open, said: 'made-up' }) };
    }));
    setToken(tokenFor(A));
    render(<ThemeProvider><MemoryRouter initialEntries={['/law']}><Shell>{() => <Page />}</Shell></MemoryRouter></ThemeProvider>);
    await waitFor(() => expect(screen.getByRole('button', { name: 'Focus mode' })).toBeInTheDocument());   // A: open
    act(() => { setToken(tokenFor(B)); });                               // B signs in over A; B's answer not yet read
    expect(screen.queryByRole('button', { name: 'Focus mode' })).toBeNull();
    expect(document.documentElement.dataset.appearance).toBe('light');  // the held answer draws the default, light (2026-12-12)
    fireEvent.keyDown(handle(), { key: 'End' });
    expect(dock().className).toContain('w-[560px]');                   // it works on this visit
    expect(kept()).toEqual([]);                                         // and nothing is saved for B under A's answer
    await act(async () => { letB(true); });                              // B's own answer: open
    await waitFor(() => expect(screen.getByRole('button', { name: 'Focus mode' })).toBeInTheDocument());
  });

  it('is held (H41) for every other account: a layout lives for the visit only and focus mode is not offered', () => {
    serve([captured.sessions_after]);
    setToken(tokenFor(A));
    mount(HELD);
    fireEvent.keyDown(handle(), { key: 'End' });
    expect(dock().className).toContain('w-[560px]');                   // it works on this visit
    expect(kept()).toEqual([]);                                         // and nothing is written
    expect(screen.queryByRole('button', { name: 'Focus mode' })).toBeNull();
  });

  it('reads the history again for another entity, and nothing of the last entity\'s answer is drawn', async () => {
    let letX: (a: Answer) => void = () => undefined;
    const x = new Promise<Answer>(go => { letX = go; });
    const reads = serve([x, captured.sessions]);                        // X's answer held; Y's: no session
    mount(HELD);
    fireEvent.click(screen.getByRole('tab', { name: 'History' }));
    await waitFor(() => expect(screen.getByText('Reading the avatar sessions…')).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: 'open entity Y' }));
    await waitFor(() => expect(screen.getByText('No active sessions yet.')).toBeInTheDocument());
    await act(async () => { letX(captured.sessions_after); });           // X's answer comes late
    expect(screen.queryByText(`${LISTED[0].message_count} msg`)).toBeNull();
    expect(screen.getByText('No active sessions yet.')).toBeInTheDocument();
    expect(reads.filter(u => u === SESSIONS)).toHaveLength(2);
  });

  it('reads the history again at a change of who is signed in, and the last person\'s late answer is never drawn', async () => {
    let letA: (a: Answer) => void = () => undefined;
    const a = new Promise<Answer>(go => { letA = go; });
    const reads = serve([a, captured.sessions]);                        // A's answer held; B's: no session
    setToken(tokenFor(A));
    mount(HELD, '/law');
    fireEvent.click(screen.getByRole('tab', { name: 'History' }));
    await waitFor(() => expect(screen.getByText('Reading the avatar sessions…')).toBeInTheDocument());
    act(() => { setToken(tokenFor(B)); });                               // B signs in over A, the history open
    //  a change of who is signed in puts the layout's defaults back (the Assistant tab); B opens the history
    expect(screen.getByRole('tab', { name: 'Assistant' }).getAttribute('aria-selected')).toBe('true');
    fireEvent.click(screen.getByRole('tab', { name: 'History' }));
    await waitFor(() => expect(screen.getByText('No active sessions yet.')).toBeInTheDocument());
    await act(async () => { letA(captured.sessions_after); });           // A's answer comes after B signed in
    for (const s of LISTED) expect(screen.queryByText(`${s.message_count} msg`)).toBeNull();
    expect(document.body.textContent).not.toContain(LISTED[0].last_message);
    //  read again for B at the change itself (the history was open), and once more as B opened it
    expect(reads.filter(u => u === SESSIONS).length).toBeGreaterThanOrEqual(2);
  });

  it('keeps the page where it is: a draft survives resizing, folding, a tab and focus mode', async () => {
    serve([captured.sessions_after]);
    mount(OPEN);
    const draft = screen.getByLabelText('a made-up draft') as HTMLTextAreaElement;
    fireEvent.change(draft, { target: { value: 'a made-up draft the person is typing' } });
    fireEvent.keyDown(handle(), { key: 'ArrowLeft' });
    fireEvent.keyDown(screen.getByRole('separator', { name: 'Resize footer height' }), { key: 'ArrowUp' });
    fireEvent.click(screen.getByRole('tab', { name: 'Agents' }));
    fireEvent.click(screen.getByRole('button', { name: 'Fold the dock to its rail' }));
    fireEvent.click(screen.getByRole('button', { name: 'Expand the dock' }));
    const focus = screen.getByRole('button', { name: 'Focus mode' });
    fireEvent.click(focus);
    expect(focus.getAttribute('aria-pressed')).toBe('true');
    expect(dock().className.split(' ')).toContain('hidden');            // the dock is not drawn, and stays mounted
    expect(screen.getByTestId('shell-nav').className).toBe('hidden');   // nor the navigation
    fireEvent.click(focus);
    expect(screen.getByTestId('shell-nav').className).toBe('contents');
    expect(dock().className.split(' ')).not.toContain('hidden');
    expect(screen.getByLabelText('a made-up draft')).toBe(draft);       // the same element: never remounted
    expect(draft.value).toBe('a made-up draft the person is typing');
  });
});
