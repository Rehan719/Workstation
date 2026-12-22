// FU-2918 (merged round G71) - the Chief's instruction by the LOCAL voice: a WAV posted to /api/v1/describe/voice only
// where the local transcriber is installed; what is heard is appended for the person to send; Arabic is not entered;
// where no transcriber is installed it says so and does not open the microphone. Stand-in recorder and microphone; the
// WAV maker is stood in (jsdom decodes no audio). Test Arabic is three plain letters from char codes.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../lib/wav', () => ({ blobToWav: async () => new Blob(['RIFF made-up'], { type: 'audio/wav' }) }));
import { LocalVoiceButton, LOCAL_VOICE_ARABIC, LOCAL_VOICE_HEARD, LOCAL_VOICE_OFF, VOICE_ROUTE } from './LocalVoiceButton';

const ARABIC = String.fromCharCode(0x627, 0x644, 0x628);
let recorders: any[] = [];
class StandInRecorder {
  ondataavailable: any = null; onstop: any = null; mimeType = 'audio/webm';
  constructor() { recorders.push(this); }
  start() { /* recording */ }
  stop() { this.ondataavailable?.({ data: new Blob(['made up'], { type: 'audio/webm' }) }); void this.onstop?.(); }
}
const btn = () => screen.getByRole('button');
const engines = (state: string) => vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: '',
  json: async () => ({ engines: { audio: [{ reads: 'the words spoken', state, said: 'made-up' }] } }) }) as unknown as Response));

describe('the Chief\'s instruction by the local voice (FU-2918)', () => {
  let media: any;
  beforeEach(() => {
    recorders = [];
    media = vi.fn(async () => ({ getTracks: () => [{ stop: vi.fn() }] }));
    Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: media } });
    vi.stubGlobal('MediaRecorder', StandInRecorder);
  });
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('FU-2918 records, posts a WAV to the local transcriber and appends what was heard, never sending it', async () => {
    engines('installed');
    const posted: { url: string; body: any }[] = [];
    vi.spyOn(axios, 'post').mockImplementation(async (url: string, body?: any) => { posted.push({ url, body }); return { status: 200, data: { text: 'grow the bakery' } }; });
    const got = vi.fn();
    render(<LocalVoiceButton testId="v" onTranscript={got} />);
    await waitFor(() => expect(btn().getAttribute('aria-disabled')).toBe('false'));
    fireEvent.click(btn());
    await waitFor(() => expect(recorders.length).toBe(1));
    fireEvent.click(btn());
    await waitFor(() => expect(got).toHaveBeenCalledWith('grow the bakery'));
    expect(posted.map(p => p.url)).toEqual([VOICE_ROUTE]);
    expect((posted[0].body as FormData).get('file')).toBeTruthy();
    expect(screen.getByRole('status').textContent).toBe(LOCAL_VOICE_HEARD);
  });

  it('FU-2918 enters nothing heard in Arabic script', async () => {
    engines('installed');
    vi.spyOn(axios, 'post').mockImplementation(async () => ({ status: 200, data: { text: `plan ${ARABIC}` } }));
    const got = vi.fn();
    render(<LocalVoiceButton testId="v" onTranscript={got} />);
    await waitFor(() => expect(btn().getAttribute('aria-disabled')).toBe('false'));
    fireEvent.click(btn());
    await waitFor(() => expect(recorders.length).toBe(1));
    fireEvent.click(btn());
    await waitFor(() => expect(screen.getByRole('status').textContent).toBe(LOCAL_VOICE_ARABIC));
    expect(got).not.toHaveBeenCalled();
  });

  it('FU-2918 says it does not listen where no local transcriber is installed, and opens no microphone', async () => {
    engines('not installed');
    const post = vi.spyOn(axios, 'post');
    render(<LocalVoiceButton testId="v" onTranscript={vi.fn()} />);
    await waitFor(() => expect(screen.getByRole('status').textContent).toBe(LOCAL_VOICE_OFF));
    fireEvent.click(btn());
    await new Promise(r => setTimeout(r, 20));
    expect(media).not.toHaveBeenCalled();
    expect(post).not.toHaveBeenCalled();
    expect((window as any).SpeechRecognition).toBeUndefined();
  });
});
