// G143 (P6.2 clause 4) - THE LAYOUT WORKED OUT FROM WHAT A PERSON STATED IS READ BY THE SHELL. The real Shell and Dock are
// mounted with the stand-ins of Shell.dock.w2406.test.tsx; the sign-ins are made-up tokens and the preferences are the
// ones Settings saves (lib/userPrefs.ts). Simple starts with the dock folded to its rail; nothing is removed, the person
// opens it by hand, what they set by hand is kept, and another sign-in never reads this one's layout.
import { act, fireEvent, render, screen } from '@testing-library/react';
import axios from 'axios';
import { MemoryRouter } from 'react-router-dom';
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
import { LAYOUT_PREFIX } from '../../lib/layoutMemory';
import { setToken } from '../../lib/auth';
import { setPrefs } from '../../lib/userPrefs';

type Answer = { status: number; body: unknown };
const SESSIONS = '/api/v1/avatar/sessions';
const GIT = '/api/v1/workstation/git-history';
const OPEN: Appearance[] = ['dark', 'light', 'system'];   // the hold opens (a review account)
const HELD: Appearance[] = ['dark'];                      // held: every other account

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

const Page = () => <p>made-up page</p>;

const mount = (available: Appearance[], at = '/vsb-cockpit?vsb=vsb-w2406-made-up-x') => render(
  <ThemeProvider available={available}>
    <MemoryRouter initialEntries={[at]}><Shell>{() => <Page />}</Shell></MemoryRouter>
  </ThemeProvider>);

const dock = () => screen.getByTestId('shell-dock');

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

const folded = () => dock().className.split(' ').includes('w-14');

describe('the stated layout (G143, P6.2 clause 4)', () => {
  it('starts with the dock folded for the simple layout and open for the standard one', () => {
    serve([captured.sessions_after]);
    setToken(tokenFor(A));
    setPrefs({ layout: 'simple' });
    const { unmount } = mount(HELD);
    expect(folded()).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'Expand the dock' }));
    expect(folded()).toBe(false);                                        // opened by hand, nothing removed
    unmount();
    setPrefs({ layout: 'standard' });
    mount(HELD);
    expect(folded()).toBe(false);
  });

  it('is drawn when the person saves it, and another save moves nothing they set by hand', () => {
    serve([captured.sessions_after]);
    setToken(tokenFor(A));
    mount(HELD);
    expect(folded()).toBe(false);
    act(() => { setPrefs({ layout: 'simple' }); });
    expect(folded()).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'Expand the dock' }));
    act(() => { setPrefs({ layout: 'simple', fontScale: 'large' }); });
    expect(folded()).toBe(false);
  });

  it('gives way to the layout kept for this sign-in, and is never another sign-in\'s', () => {
    serve([captured.sessions_after]);
    setToken(tokenFor(A));
    setPrefs({ layout: 'simple' });
    localStorage.setItem(`${LAYOUT_PREFIX}${A}`, JSON.stringify({ sidebar: null, dockWidth: null, dockCollapsed: false, dockTab: 'assistant', footer: 96 }));
    mount(OPEN);
    expect(folded()).toBe(false);
    act(() => { setToken(tokenFor(B)); });                               // B signs in over A
    expect(folded()).toBe(false);
  });

  it('keeps nothing of one person\'s layout under the next to sign in', () => {
    serve([captured.sessions_after]);
    setToken(tokenFor(A));
    setPrefs({ layout: 'simple' });
    mount(OPEN);
    fireEvent.click(screen.getByRole('button', { name: 'Expand the dock' }));
    fireEvent.keyDown(screen.getByRole('separator', { name: 'Resize the dock' }), { key: 'End' });
    expect(dock().className).toContain('w-[560px]');
    act(() => { setToken(tokenFor(B)); });                               // B signs in over A
    expect(dock().className).toContain('ws-dock-default');
    expect(Object.keys(localStorage).filter(k => k.startsWith(LAYOUT_PREFIX))).toEqual([]);
  });
});
