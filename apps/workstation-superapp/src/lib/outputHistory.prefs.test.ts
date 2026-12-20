// G58 (FU-2190) - on a shared browser, the newcomer's stored preferences win over what the browser held for someone
// else; the person's own local edits (and what was set while nobody was signed in) still win over their stored copy.
// Two made-up people sign in on one stood-in browser and each reads their own preferences back. The tokens are made up
// in the shape the sign-in hands out (a header, the claims naming the account by its uid, a signature).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { syncWorkspaceFromServer } from './outputHistory';
import { getPrefs, setPrefs, USER_PREFS_FOR_KEY } from './userPrefs';

const b64 = (o: unknown) => btoa(JSON.stringify(o)).replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
const tokenFor = (uid: string) => `${b64({ alg: 'HS256', typ: 'JWT' })}.${b64({ sub: uid, uid, type: 'access' })}.made-up-signature`;

function serveWorkspace(prefsByUid: Record<string, Record<string, unknown>>) {
  vi.stubGlobal('fetch', vi.fn(async () => {
    const t = localStorage.getItem('workstation_token') ?? '';
    const uid = JSON.parse(atob(t.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))).uid as string;
    return { ok: true, status: 200, statusText: '', json: async () => ({ history: [], prefs: prefsByUid[uid] ?? {} }) };
  }));
}

describe("the newcomer's stored preferences (G58, FU-2190)", () => {
  beforeEach(() => { localStorage.clear(); });
  afterEach(() => { vi.unstubAllGlobals(); });

  it("adopts the newcomer's stored preferences over what the browser held for someone else", async () => {
    serveWorkspace({ 'uid-a': { language: 'en-GB', fontScale: 1.4 }, 'uid-b': { language: 'ms-MY', fontScale: 1 } });
    localStorage.setItem('workstation_token', tokenFor('uid-a'));
    setPrefs({ language: 'en-GB', fontScale: 1.4 } as never);              // A's own choices, made while A signed in
    expect(localStorage.getItem(USER_PREFS_FOR_KEY)).toBe('uid-a');
    localStorage.setItem('workstation_token', tokenFor('uid-b'));          // B signs in on the same browser
    await syncWorkspaceFromServer();
    expect(getPrefs()).toMatchObject({ language: 'ms-MY', fontScale: 1 });
    expect(localStorage.getItem(USER_PREFS_FOR_KEY)).toBe('uid-b');
  });

  it("keeps the person's own local edit over their stored copy, and a choice made while nobody was signed in", async () => {
    serveWorkspace({ 'uid-a': { language: 'en-GB', fontScale: 1 } });
    localStorage.setItem('workstation_token', tokenFor('uid-a'));
    setPrefs({ fontScale: 1.2 } as never);
    await syncWorkspaceFromServer();
    expect(getPrefs()).toMatchObject({ language: 'en-GB', fontScale: 1.2 });
    localStorage.clear();
    setPrefs({ fontScale: 1.6 } as never);                                 // signed out: for nobody
    localStorage.setItem('workstation_token', tokenFor('uid-a'));
    await syncWorkspaceFromServer();
    expect(getPrefs()).toMatchObject({ fontScale: 1.6 });
  });
});
