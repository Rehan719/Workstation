// F03 (W1972; M29's microphone ruling, the row review 1 of F02 found) - THE COMPANION'S VOICE INPUT TAKES NO ARABIC AND
// DRAWS NO MICROPHONE ON THE QURAN PAGES. Mounts the real AvatarWidget on the real hook (useAvatarSession). No fixture is
// read: every route answers 404 here unless a case serves it, and a stand-in recogniser, recorder and microphone report
// what was built, started and posted. Test Arabic is three plain letters from char codes, never a word of scripture.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter, useNavigate } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { AvatarWidget } from './AvatarWidget';
import { useAvatarSession, voiceOffHere, VOICE_HEARD_ARABIC, VOICE_NOT_FOR_ARABIC, VOICE_OFF_HERE } from '../../hooks/useAvatarSession';
import { clearPrefs, setPrefs } from '../../lib/userPrefs';

const ARABIC = String.fromCharCode(0x627, 0x644, 0x628);
const START = 'Start voice message to avatar';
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

function serve(transcript = '') {
  const posted: { url: string; body: any }[] = [];
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => { throw refused(url); });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string, body?: any) => {
    posted.push({ url, body });
    if (url === '/api/v1/avatar/transcribe') return { status: 200, data: { text: transcript } };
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

  it('never sends a transcript holding Arabic script from the browser\'s recogniser; Latin words still go', async () => {
    vi.stubGlobal('SpeechRecognition', StandInRecogniser);
    setPrefs({ dictationLanguage: 'en-GB' });
    const posted = serve();
    mount('/');
    fireEvent.click(screen.getByRole('button', { name: START }));
    await waitFor(() => expect(built.length).toBe(1));
    expect(built[0].lang).toBe('en-GB');
    expect(built[0].started).toBe(true);
    built[0].onresult({ results: [[{ transcript: `hello ${ARABIC} there` }]] });
    await waitFor(() => expect(screen.getByText(VOICE_HEARD_ARABIC)).toBeTruthy());
    expect(chats(posted)).toEqual([]);
    fireEvent.click(screen.getByRole('button', { name: START }));
    await waitFor(() => expect(built.length).toBe(2));
    built[1].onresult({ results: [[{ transcript: 'a made-up question about the bakery' }]] });
    await waitFor(() => expect(chats(posted).length).toBe(1));
    expect(chats(posted)[0].body.message).toBe('a made-up question about the bakery');
  });

  it('never sends a transcription holding Arabic script from the recorder\'s path', async () => {
    vi.stubGlobal('SpeechRecognition', undefined);
    vi.stubGlobal('webkitSpeechRecognition', undefined);
    vi.stubGlobal('MediaRecorder', StandInRecorder);
    setPrefs({ dictationLanguage: 'en-GB' });
    const posted = serve(`${ARABIC} ${ARABIC}`);
    mount('/');
    fireEvent.click(screen.getByRole('button', { name: START }));
    await waitFor(() => expect(recorders.length).toBe(1));
    fireEvent.click(screen.getByRole('button', { name: 'Stop voice message to avatar' }));
    await waitFor(() => expect(posted.some(p => p.url === '/api/v1/avatar/transcribe')).toBe(true));
    await waitFor(() => expect(screen.getByText(VOICE_HEARD_ARABIC)).toBeTruthy());
    expect(chats(posted)).toEqual([]);
  });

  it('a recording whose transcription comes back after a move onto a Quran page is not sent (review 1)', async () => {
    vi.stubGlobal('SpeechRecognition', undefined);
    vi.stubGlobal('webkitSpeechRecognition', undefined);
    vi.stubGlobal('MediaRecorder', StandInRecorder);
    setPrefs({ dictationLanguage: 'en-GB' });
    const posted = serve();
    let answer: (v: any) => void = () => undefined;
    vi.spyOn(axios, 'post').mockImplementation(async (url: string, body?: any) => {
      posted.push({ url, body });
      if (url === '/api/v1/avatar/transcribe') return new Promise(r => { answer = r; });
      throw refused(url);
    });
    mount('/');
    fireEvent.click(screen.getByRole('button', { name: START }));
    await waitFor(() => expect(recorders.length).toBe(1));
    fireEvent.click(screen.getByRole('button', { name: 'Stop voice message to avatar' }));
    await waitFor(() => expect(posted.some(p => p.url === '/api/v1/avatar/transcribe')).toBe(true));
    fireEvent.click(screen.getByRole('button', { name: 'go to the Quran platform' }));
    await waitFor(() => expect(screen.getByTestId('avatar-voice-off').textContent).toBe(VOICE_OFF_HERE));
    answer({ status: 200, data: { text: 'words transcribed after the move' } });
    await new Promise(r => setTimeout(r, 20));
    expect(chats(posted)).toEqual([]);
  });

  it('a voice started on another page stops when the person moves onto a Quran page, and nothing heard is sent', async () => {
    vi.stubGlobal('SpeechRecognition', StandInRecogniser);
    setPrefs({ dictationLanguage: 'en-GB' });
    const posted = serve();
    mount('/');
    fireEvent.click(screen.getByRole('button', { name: START }));
    await waitFor(() => expect(built.length).toBe(1));
    fireEvent.click(screen.getByRole('button', { name: 'go to the Quran platform' }));
    await waitFor(() => expect(screen.getByTestId('avatar-voice-off').textContent).toBe(VOICE_OFF_HERE));
    expect(built[0].stopped).toBe(true);
    built[0].onresult({ results: [[{ transcript: 'words heard after the move' }]] });
    await new Promise(r => setTimeout(r, 20));
    expect(chats(posted)).toEqual([]);
  });
});
