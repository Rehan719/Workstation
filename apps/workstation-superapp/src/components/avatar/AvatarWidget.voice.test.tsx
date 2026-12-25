// F03 (W1972; M29's microphone ruling, the row review 1 of F02 found) - THE COMPANION'S VOICE INPUT TAKES NO ARABIC AND
// DRAWS NO MICROPHONE ON THE QURAN PAGES. Mounts the real AvatarWidget on the real hook (useAvatarSession). No fixture is
// read: every route answers 404 here unless a case serves it, and a stand-in recogniser, recorder and microphone report
// what was built, started and posted. Test Arabic is three plain letters from char codes, never a word of scripture.
// CHANGED ON PURPOSE (G82, FU-2915): NO VOICE LEAVES THE PLATFORM. The browser offers its own recogniser in every case
// here and none is ever built; the recording goes, as a WAV, to /api/v1/describe/voice and nowhere else, and only where
// the platform's local transcriber is installed; elsewhere the companion says it does not listen and opens no microphone.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter, useNavigate } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../../lib/wav', () => ({ blobToWav: async () => new Blob(['RIFF made-up'], { type: 'audio/wav' }) }));   // jsdom decodes no audio
import { AvatarWidget } from './AvatarWidget';
import { useAvatarSession, voiceOffHere, VOICE_HEARD_ARABIC, VOICE_NOT_FOR_ARABIC, VOICE_NOT_INSTALLED, VOICE_OFF_HERE,
  VOICE_UNCHECKED } from '../../hooks/useAvatarSession';
import { clearPrefs, setPrefs } from '../../lib/userPrefs';

const ARABIC = String.fromCharCode(0x627, 0x644, 0x628);
const START = 'Start voice message to avatar';
const STOP = 'Stop voice message to avatar';
const VOICE = '/api/v1/describe/voice';
const ENGINES = '/api/v1/describe/engines';
const engines = (state: string) => ({ status: 200, data: { engines: { audio: [{ reads: 'the words spoken', state }] } } });
const refused = (url: string) =>
  Object.assign(new Error('Request failed with status code 404'), { isAxiosError: true, response: { status: 404, data: { detail: `not served here: ${url}` } } });

let built: any[] = [];
class StandInRecogniser {
  lang = ''; onresult: any = null; onerror: any = null; onend: any = null; started = false; stopped = false;
  constructor() { built.push(this); }
  start() { this.started = true; }
  stop() { this.stopped = true; this.onend?.(); }
  abort() { this.stopped = true; }
}
let recorders: any[] = [];
class StandInRecorder {
  ondataavailable: any = null; onstop: any = null; state = 'inactive';
  constructor() { recorders.push(this); }
  start() { this.state = 'recording'; }
  stop() { this.state = 'inactive'; this.ondataavailable?.({ data: new Blob(['made up'], { type: 'audio/webm' }) }); void this.onstop?.(); }
}

function serve(transcript = '', transcriber: string | null = 'installed') {
  const posted: { url: string; body: any }[] = [];
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    if (url === ENGINES && transcriber) return engines(transcriber);
    throw refused(url);
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string, body?: any) => {
    posted.push({ url, body });
    if (url === VOICE) return { status: 200, data: { text: transcript } };
    throw refused(url);
  });
  vi.stubGlobal('fetch', vi.fn(async (url: string) =>
    ({ ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served here: ${url}` }) } as unknown as Response)));
  return posted;
}

function Figure() {
  const avatar = useAvatarSession();
  const go = useNavigate();
  return (
    <>
      <AvatarWidget avatar={avatar} />
      <p>{avatar.notice}</p>
      <button type="button" onClick={() => go('/qep')}>go to the Quran platform</button>
    </>
  );
}
const mount = (at: string) => render(<MemoryRouter initialEntries={[at]}><Figure /></MemoryRouter>);
const chats = <T extends { url: string }>(posted: T[]): T[] => posted.filter(p => p.url === '/api/v1/avatar/chat');

describe('the companion\'s voice input (F03, W1972)', () => {
  let media: any;
  beforeEach(() => {
    built = []; recorders = [];
    Element.prototype.scrollIntoView = vi.fn();
    media = vi.fn(async () => ({ getTracks: () => [{ stop: vi.fn() }] }));
    Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: media } });
  });
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    clearPrefs();
  });

  it('draws no microphone on the religion hub, the Quran platform\'s pages and the children\'s pages, and says why', async () => {
    vi.stubGlobal('SpeechRecognition', StandInRecogniser);
    for (const at of ['/religion', '/qep', '/qep-religion', '/children/memorisation-practice', '/children/tajwid-companion']) {
      serve();
      const { unmount } = mount(at);
      expect(screen.queryByRole('button', { name: START })).toBeNull();
      expect(screen.getByTestId('avatar-voice-off').textContent).toBe(VOICE_OFF_HERE);
      expect(screen.getByTestId('avatar-figure-no-voice')).toBeTruthy();
      unmount();
    }
    expect(built).toEqual([]);
    expect(media).not.toHaveBeenCalled();
    for (const at of ['/', '/dashboard', '/religions', '/qepx', '/science', '/childrens-books']) expect(voiceOffHere(at)).toBe(false);
    //  review 1: the router draws these pages at a path in another case or with escapes (a repeated slash is read as one)
    for (const at of ['/Religion', '/%72eligion', '/QEP', '/Qep-Religion', '/Children/Tajwid-Companion', '//religion']) {
      expect(voiceOffHere(at)).toBe(true);
    }
    serve();
    const odd = mount('/Religion');
    expect(screen.queryByRole('button', { name: START })).toBeNull();
    expect(screen.getByTestId('avatar-voice-off').textContent).toBe(VOICE_OFF_HERE);
    odd.unmount();
    serve();
    mount('/dashboard');
    expect(screen.getByRole('button', { name: START })).toBeTruthy();
    expect(screen.queryByTestId('avatar-voice-off')).toBeNull();
  });

  it('does not listen, nor record, while the dictation language is written in Arabic script', async () => {
    vi.stubGlobal('SpeechRecognition', StandInRecogniser);
    vi.stubGlobal('MediaRecorder', StandInRecorder);
    for (const lang of ['ar-SA', 'ur-PK', 'fa-IR']) {
      setPrefs({ dictationLanguage: lang });
      const posted = serve();
      const { unmount } = mount('/');
      fireEvent.click(screen.getByRole('button', { name: START }));
      await waitFor(() => expect(screen.getByText(VOICE_NOT_FOR_ARABIC)).toBeTruthy());
      expect(built).toEqual([]);
      expect(recorders).toEqual([]);
      expect(media).not.toHaveBeenCalled();
      expect(posted).toEqual([]);
      unmount();
    }
  });

  it('posts the recording as a WAV to the local transcriber only, and never builds the browser\'s recogniser', async () => {
    vi.stubGlobal('SpeechRecognition', StandInRecogniser);
    vi.stubGlobal('webkitSpeechRecognition', StandInRecogniser);
    vi.stubGlobal('MediaRecorder', StandInRecorder);
    setPrefs({ dictationLanguage: 'en-GB' });
    const posted = serve('a made-up question about the bakery');
    mount('/');
    fireEvent.click(screen.getByRole('button', { name: START }));
    await waitFor(() => expect(recorders.length).toBe(1));
    fireEvent.click(await screen.findByRole('button', { name: STOP }));
    await waitFor(() => expect(chats(posted).length).toBe(1));
    expect(posted.map(p => p.url)).toEqual([VOICE, '/api/v1/avatar/chat']);
    const file = (posted[0].body as FormData).get('file') as File;
    expect([file.name, file.type]).toEqual(['voice.wav', 'audio/wav']);
    expect(chats(posted)[0].body.message).toBe('a made-up question about the bakery');
    expect(built).toEqual([]);
  });

  it('says it does not listen, and opens no microphone, where no local transcriber is installed or it cannot be read', async () => {
    vi.stubGlobal('SpeechRecognition', StandInRecogniser);
    vi.stubGlobal('MediaRecorder', StandInRecorder);
    setPrefs({ dictationLanguage: 'en-GB' });
    for (const [state, said] of [['not installed', VOICE_NOT_INSTALLED], [null, VOICE_UNCHECKED]] as [string | null, string][]) {
      const posted = serve('', state);
      const { unmount } = mount('/');
      fireEvent.click(screen.getByRole('button', { name: START }));
      await waitFor(() => expect(screen.getByText(said)).toBeTruthy());
      expect(built).toEqual([]);
      expect(recorders).toEqual([]);
      expect(media).not.toHaveBeenCalled();
      expect(posted).toEqual([]);
      unmount();
    }
  });

  it('two clicks while the transcriber is asked open one microphone', async () => {
    vi.stubGlobal('MediaRecorder', StandInRecorder);
    setPrefs({ dictationLanguage: 'en-GB' });
    serve();
    mount('/');
    fireEvent.click(screen.getByRole('button', { name: START }));
    fireEvent.click(screen.getByRole('button', { name: START }));
    await screen.findByRole('button', { name: STOP });
    expect(media).toHaveBeenCalledTimes(1);
    expect(recorders.length).toBe(1);
  });

  it('never sends a transcription holding Arabic script', async () => {
    vi.stubGlobal('MediaRecorder', StandInRecorder);
    setPrefs({ dictationLanguage: 'en-GB' });
    const posted = serve(`hello ${ARABIC} there`);
    mount('/');
    fireEvent.click(screen.getByRole('button', { name: START }));
    await waitFor(() => expect(recorders.length).toBe(1));
    fireEvent.click(await screen.findByRole('button', { name: STOP }));
    await waitFor(() => expect(posted.some(p => p.url === VOICE)).toBe(true));
    await waitFor(() => expect(screen.getByText(VOICE_HEARD_ARABIC)).toBeTruthy());
    expect(chats(posted)).toEqual([]);
  });

  it('a recording whose transcription comes back after a move onto a Quran page is not sent (review 1)', async () => {
    vi.stubGlobal('MediaRecorder', StandInRecorder);
    setPrefs({ dictationLanguage: 'en-GB' });
    const posted = serve();
    let answer: (v: any) => void = () => undefined;
    vi.spyOn(axios, 'post').mockImplementation(async (url: string, body?: any) => {
      posted.push({ url, body });
      if (url === VOICE) return new Promise(r => { answer = r; });
      throw refused(url);
    });
    mount('/');
    fireEvent.click(screen.getByRole('button', { name: START }));
    await waitFor(() => expect(recorders.length).toBe(1));
    fireEvent.click(await screen.findByRole('button', { name: STOP }));
    await waitFor(() => expect(posted.some(p => p.url === VOICE)).toBe(true));
    fireEvent.click(screen.getByRole('button', { name: 'go to the Quran platform' }));
    await waitFor(() => expect(screen.getByTestId('avatar-voice-off').textContent).toBe(VOICE_OFF_HERE));
    answer({ status: 200, data: { text: 'words transcribed after the move' } });
    await new Promise(r => setTimeout(r, 20));
    expect(chats(posted)).toEqual([]);
  });

  it('a voice started on another page stops when the person moves onto a Quran page, and the recording is not posted', async () => {
    const stopped = vi.fn();
    media.mockImplementation(async () => ({ getTracks: () => [{ stop: stopped }] }));
    vi.stubGlobal('MediaRecorder', StandInRecorder);
    setPrefs({ dictationLanguage: 'en-GB' });
    const posted = serve('words heard after the move');
    mount('/');
    fireEvent.click(screen.getByRole('button', { name: START }));
    await screen.findByRole('button', { name: STOP });
    fireEvent.click(screen.getByRole('button', { name: 'go to the Quran platform' }));
    await waitFor(() => expect(screen.getByTestId('avatar-voice-off').textContent).toBe(VOICE_OFF_HERE));
    await waitFor(() => expect(recorders[0].state).toBe('inactive'));
    expect(stopped).toHaveBeenCalled();
    await new Promise(r => setTimeout(r, 20));
    expect(posted).toEqual([]);
  });
});
