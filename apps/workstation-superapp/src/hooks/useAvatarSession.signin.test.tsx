// W1700 - an avatar message whose grounding read is answered after a change of who is signed in is not sent: no chat
// call goes under the next person's sign-in with what the last person typed.
//
// The row W1691's review registered ("An avatar message waits for its grounding read before it is sent, and is sent
// under whoever is signed in by then", found by its title; driven there once by a scratch test). useAvatarSession read
// the entity a message is grounded in inside the chat call's own arguments (vsb_id: await resolveGroundingVsb()), so
// the call went after that read's wait, under the token held then (lib/auth.ts puts it on each call as it goes); W1076's
// mark was asked only when the answer came. After a sign-out and another person's sign-in in that wait, in this tab or
// in another (which shares this storage and tells this one nothing), what A typed, with A's entity's id, went under B's
// token and opened an avatar session for B. Now the message keeps the sign-in it is sent under as it starts
// (lib/outputHistory.ts's signInNow), reads the entity first, and after that last wait, before the call, sends nothing
// when the conversation was set aside, or when that sign-in is no longer held (stillSignedIn), which it says.
//
// Mounted: the hook with the footer's real conversation panel, against what each route answered on a fresh store
// (useAvatarSession.fixture.json, W1076's capture: every message and entity made up). The grounding read is the
// browser's fetch (GET /api/v1/vsb), held until the case lets it go; the chat call is axios's, spied on for the network
// alone (as useAvatarSession.test.tsx's are), each call recorded with the token stored when it was made, which is the
// one lib/auth.ts's interceptor puts on it. The tokens are made up in the shape the server issues. "Another tab" writes
// this browser's shared storage as lib/auth.ts's setToken writes it there, and fires the 'storage' events a browser
// fires in the other tabs. Every hold is let go by its case or after it; past CAP calls the stand-ins stop answering.
//
// Review 2 (2026-11-28): and a voice message, which waits once more before it is handed to the send: for the words (the
// browser's speech recognition, or the recording's transcription, which sends the audio first). It kept its sign-in
// only as it was handed to the send, after that wait, so words A spoke, heard after another tab signed B in, were read
// for B's entity and sent under B's token, and a recording was sent for transcription under it; after a sign-out and
// B's sign-in in this tab, they went into B's new conversation. The voice controls are the footer's real avatar widget;
// the browser's recorder and audio context are stood in for (no audio is made or played).
// CHANGED ON PURPOSE (G82, FU-2915): the companion is heard by the platform's local transcriber only, so the voice cases
// drive that one path (the recording made a WAV here, posted to /api/v1/describe/voice): what each held for the
// browser's recogniser it holds for the transcription's wait, and the recording itself goes nowhere under B's sign-in.
// Capture (W1769; G150): useAvatarSession.fixture.json - captured again by g150_signin_capture.py; how it was first captured: Capture
// useAvatarSession.fixture.json from the app's own routes, on a fresh isolated store (usage: w1076_capture.py TREE
// OUT). Its script (w1076_capture.py) is not kept in the tree: it gives a switch a value in its own process (sign-in
// or sign-up turned on or off), which no tracked file may do; the tree's tests set one only through monkeypatch.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import captured from './useAvatarSession.fixture.json';
import { useAvatarSession } from './useAvatarSession';
import { ConversationPanel } from '../components/avatar/ConversationPanel';
import { AvatarWidget } from '../components/avatar/AvatarWidget';
import { clearToken, setToken } from '../lib/auth';

type Sent = { url: string; token: string | null; body: any };
const VSB = '/api/v1/vsb';
const CHAT = '/api/v1/avatar/chat';
const TRANSCRIBE = '/api/v1/describe/voice';
const ENGINES = '/api/v1/describe/engines';
const TYPED = 'W1700 made up: what A typed';
const SPOKEN = 'W1700 made up: what A said';
//  the sentence the hook says (hooks/useAvatarSession.ts), read here as the person reads it
const NOT_SENT = 'Who is signed in changed before this message went, so it was not sent';
const ISSUED = 1800000000.25;
const CAP = 10;

const tokenFor = (uid: string, sub: string, issuedAt: number) => {
  const claims = btoa(JSON.stringify({ sub, uid, type: 'access', role: 'user', gen: 0, chain: `w1700-made-up-chain-${sub}`,
                                       exp: issuedAt + 3600 }))
    .replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
  return `w1700-made-up-head.${claims}.w1700-made-up-signature`;
};
const TOKEN_A = tokenFor('w1700-made-up-uid-a', 'w1700-made-up-a', ISSUED);
const TOKEN_A_RENEWED = tokenFor('w1700-made-up-uid-a', 'w1700-made-up-a', ISSUED + 3000);
const TOKEN_B = tokenFor('w1700-made-up-uid-b', 'w1700-made-up-b', ISSUED + 3000);

//  every hold a case makes, let go after it if the case did not, so no promise is left waiting
const holds: Array<() => void> = [];

//  the routes: the grounding read held until the case lets it go; every chat and close call recorded with the token
//  stored when it was made, and answered as the route answered
function serve() {
  const sent: Sent[] = [];
  const reads: (string | null)[] = [];
  let give!: () => void;
  const held = new Promise<void>(r => { give = r; });
  holds.push(() => give());
  let hear!: () => void;                      // the transcription's answer, held until the case says the words are heard
  const heard = new Promise<void>(r => { hear = r; });
  holds.push(() => hear());
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => (url === ENGINES
    ? { status: 200, data: { engines: { audio: [{ reads: 'the words spoken', state: 'installed' }] } } }
    : { status: captured.status.status, data: captured.status.body }));
  vi.spyOn(axios, 'post').mockImplementation(async (url: string, body?: any) => {
    sent.push({ url, token: localStorage.getItem('workstation_token'), body });
    if (sent.length > CAP) throw new Error('W1700 stand-in: called again and again');
    if (url === TRANSCRIBE) { await heard; return { status: 200, data: { text: SPOKEN } }; }
    return { status: captured.reply_1.status, data: captured.reply_1.body };
  });
  vi.spyOn(axios, 'delete').mockImplementation(async (url: string) => {
    sent.push({ url, token: localStorage.getItem('workstation_token'), body: null });
    return { status: captured.deleted.status, data: captured.deleted.body };
  });
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    reads.push(localStorage.getItem('workstation_token'));
    if (reads.length > CAP) throw new TypeError('W1700 stand-in: read again and again');
    if (url === VSB) await held;
    const a = url === VSB ? captured.vsb_one : { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return { sent, reads, letGo: () => give(), hears: () => act(async () => { hear(); await new Promise(r => setTimeout(r, 0)); }) };
}

//  another tab of this browser writes the storage this one shares, and the browser fires 'storage' here for each write
function anotherTab(writes: [string, string | null][]) {
  act(() => {
    for (const [key, value] of writes) {
      const oldValue = localStorage.getItem(key);
      if (value === null) localStorage.removeItem(key); else localStorage.setItem(key, value);
      window.dispatchEvent(new StorageEvent('storage', { key, oldValue, newValue: value, storageArea: localStorage }));
    }
  });
}

function Footer() {
  const avatar = useAvatarSession();
  return <ConversationPanel avatar={avatar} />;
}
const mount = () => render(<MemoryRouter initialEntries={['/']}><Footer /></MemoryRouter>);
async function say(text: string) {
  fireEvent.change(screen.getByPlaceholderText('Message the avatar…'), { target: { value: text } });
  fireEvent.click(screen.getByRole('button', { name: 'Send message to avatar' }));
}
const chats = (sent: Sent[]) => sent.filter(s => s.url === CHAT);

//  review 2: the voice controls, the footer's avatar widget beside its conversation panel, on the one session
function VoiceFooter() {
  const avatar = useAvatarSession();
  return (<><ConversationPanel avatar={avatar} /><AvatarWidget avatar={avatar} /></>);
}
const mountWithVoice = () => render(<MemoryRouter initialEntries={['/']}><VoiceFooter /></MemoryRouter>);
const startVoice = () => fireEvent.click(screen.getByRole('button', { name: 'Start voice message to avatar' }));
//  the browser's recorder stood in for: the recording stops, and is handed over, when the case says; and its audio
//  context, which decodes a recording of no sound (lib/wav.ts makes the WAV of it)
const recorded: { rec: any } = { rec: null };
function records() {
  Object.defineProperty(window.navigator, 'mediaDevices', { configurable: true,
    value: { getUserMedia: async () => ({ getTracks: () => [{ stop: () => undefined }] }) } });
  (window as any).MediaRecorder = class {
    ondataavailable: any = null; onstop: any = null;
    constructor() { recorded.rec = this; }
    start() { this.ondataavailable?.({ data: new Blob(['W1700 made up: no audio']) }); }
    stop() { return this.onstop?.(); }
  };
  if (!Blob.prototype.arrayBuffer) (Blob.prototype as any).arrayBuffer = async () => new ArrayBuffer(8);
  (window as any).AudioContext = class { decodeAudioData = async () => ({ duration: 0.01 }); close = async () => undefined; };
  (window as any).OfflineAudioContext = class {
    destination = {};
    createBufferSource() { return { buffer: null, connect: () => undefined, start: () => undefined }; }
    startRendering = async () => ({ getChannelData: () => new Float32Array(160) });
  };
}
//  the person speaks and stops: the recording is posted, its words still to come
async function speaks(sent: Sent[]) {
  await waitFor(() => expect(recorded.rec).not.toBeNull());
  act(() => { void recorded.rec.stop(); });
  await waitFor(() => expect(sent.map(s => s.url)).toEqual([TRANSCRIBE]));
  expect(sent[0].token).toBe(TOKEN_A);
  expect(((sent[0].body as FormData).get('file') as File).type).toBe('audio/wav');
}

describe('an avatar message across a change of who is signed in (W1700)', () => {
  beforeEach(() => {
    Element.prototype.scrollIntoView = vi.fn();   // jsdom lays nothing out
  });
  afterEach(async () => {
    holds.splice(0).forEach(go => go());
    await act(async () => { await new Promise(r => setTimeout(r, 0)); });
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    delete (window as any).MediaRecorder;
    delete (window as any).AudioContext;
    delete (window as any).OfflineAudioContext;
    delete (window.navigator as any).mediaDevices;
    recorded.rec = null;
    localStorage.clear();
  });

  it('a message whose grounding read is answered after A signed out and B signed in, in this tab, is not sent', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { sent, reads, letGo } = serve();
    mount();
    await say(TYPED);
    await waitFor(() => expect(reads).toEqual([TOKEN_A]));
    act(() => clearToken());
    act(() => setToken(TOKEN_B));
    await act(async () => { letGo(); await new Promise(r => setTimeout(r, 50)); });
    expect(sent).toEqual([]);
    expect(screen.queryByText(TYPED)).toBeNull();   // W1076: the conversation was set aside
  });

  it('a message whose grounding read is answered after another tab signed A out and B in is not sent, and says why', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { sent, reads, letGo } = serve();
    mount();
    await say(TYPED);
    await waitFor(() => expect(reads).toEqual([TOKEN_A]));
    anotherTab([['workstation_refresh', null], ['ws_output_history_v1', null], ['ws_user_prefs_v1', null],
                ['workstation_token', TOKEN_B]]);
    await act(async () => { letGo(); });
    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain(NOT_SENT));
    expect(sent).toEqual([]);
    //  and the panel takes the next message: the send is not left waiting
    expect((screen.getByRole('button', { name: 'Send message to avatar' }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByPlaceholderText('Message the avatar…'), { target: { value: 'W1700 made up: the next' } });
    expect((screen.getByRole('button', { name: 'Send message to avatar' }) as HTMLButtonElement).disabled).toBe(false);
  });

  it('a message whose grounding read is answered after another tab renewed A\'s sign-in is A\'s, and is sent', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { sent, reads, letGo } = serve();
    mount();
    await say(TYPED);
    await waitFor(() => expect(reads).toEqual([TOKEN_A]));
    anotherTab([['workstation_token', TOKEN_A_RENEWED]]);
    await act(async () => { letGo(); });
    await waitFor(() => expect(chats(sent)).toHaveLength(1));
    expect(chats(sent)[0].token).toBe(TOKEN_A_RENEWED);
    expect(chats(sent)[0].body).toMatchObject({ message: TYPED, vsb_id: captured.vsb_one.body.entities[0].vsb_id });
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('a message sent while nothing changes goes, grounded in the entity read, as before', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { sent, reads, letGo } = serve();
    mount();
    await say(TYPED);
    await waitFor(() => expect(reads).toEqual([TOKEN_A]));
    expect(sent).toEqual([]);   // nothing goes before the entity is read
    await act(async () => { letGo(); });
    await waitFor(() => expect(chats(sent)).toHaveLength(1));
    expect(chats(sent)[0].token).toBe(TOKEN_A);
    expect(chats(sent)[0].body).toMatchObject({ message: TYPED, vsb_id: captured.vsb_one.body.entities[0].vsb_id, session_id: null });
    await waitFor(() => expect(screen.getAllByText('Avatar').length).toBeGreaterThan(0));
  });

  //  review 2: a voice message, whose words come after a wait of their own
  it('a voice message heard after another tab signed A out and B in is not sent, and says why', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { sent, reads, letGo, hears } = serve();
    records();
    mountWithVoice();
    startVoice();
    await speaks(sent);
    anotherTab([['workstation_refresh', null], ['ws_output_history_v1', null], ['ws_user_prefs_v1', null],
                ['workstation_token', TOKEN_B]]);
    await hears();
    await act(async () => { letGo(); await new Promise(r => setTimeout(r, 50)); });
    expect(reads).toEqual([]);   // not even the entity is read under B's sign-in
    expect(sent.map(s => s.url)).toEqual([TRANSCRIBE]);   // posted under A's sign-in; the words go nowhere
    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain(NOT_SENT));
  });

  it('a voice message recorded while another tab signed A out and B in is not sent to be transcribed, and says why', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { sent, reads, letGo } = serve();
    records();
    mountWithVoice();
    startVoice();
    await waitFor(() => expect(recorded.rec).not.toBeNull());
    anotherTab([['workstation_refresh', null], ['ws_output_history_v1', null], ['ws_user_prefs_v1', null],
                ['workstation_token', TOKEN_B]]);
    await act(async () => { await recorded.rec.stop(); letGo(); await new Promise(r => setTimeout(r, 50)); });
    expect(sent.filter(s => s.url === TRANSCRIBE)).toEqual([]);   // A's recording goes nowhere under B's sign-in
    expect(sent).toEqual([]);
    expect(reads).toEqual([]);
    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain(NOT_SENT));
  });

  it('a voice message heard after A signed out and B signed in, in this tab, is not sent', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { sent, reads, letGo, hears } = serve();
    records();
    mountWithVoice();
    startVoice();
    await speaks(sent);
    act(() => clearToken());
    act(() => setToken(TOKEN_B));
    await hears();
    await act(async () => { letGo(); await new Promise(r => setTimeout(r, 50)); });
    expect(reads).toEqual([]);
    expect(sent.map(s => s.url)).toEqual([TRANSCRIBE]);   // posted under A's sign-in; the words go nowhere
    expect(screen.queryByText(SPOKEN)).toBeNull();   // nothing of it in B's conversation
  });

  it('a voice message heard while nothing changes is sent under A, grounded in the entity read, as before', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { sent, reads, letGo, hears } = serve();
    records();
    mountWithVoice();
    startVoice();
    await speaks(sent);
    await hears();
    await waitFor(() => expect(reads).toEqual([TOKEN_A]));
    await act(async () => { letGo(); });
    await waitFor(() => expect(chats(sent)).toHaveLength(1));
    expect(chats(sent)[0].token).toBe(TOKEN_A);
    expect(chats(sent)[0].body).toMatchObject({ message: SPOKEN, vsb_id: captured.vsb_one.body.entities[0].vsb_id });
  });
});
