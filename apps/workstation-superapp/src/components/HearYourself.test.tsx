// W1775 (merged round M29: W1775, W1776; P5.17 clause 2) — hear yourself, on this device only. Rendered with
// stand-ins for the browser's microphone, recorder and analyser (no real device is opened), and with every way a page
// could send or keep the sound watched: fetch, XMLHttpRequest, sendBeacon, WebSocket, both browser stores, IndexedDB
// and the cache storage. Made-up words stand for the text shown (no Arabic is typed in this file).
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { HearYourself } from './HearYourself';

const SAID = 'the server sentence for this test';
const WORDS = ['w1775a', 'w1775b', 'w1775c'];

type Watch = { fetch: ReturnType<typeof vi.fn>; xhr: ReturnType<typeof vi.fn>; beacon: ReturnType<typeof vi.fn>; socket: ReturnType<typeof vi.fn>;
  local: ReturnType<typeof vi.spyOn>; session: ReturnType<typeof vi.spyOn>; idb: ReturnType<typeof vi.fn>; cache: ReturnType<typeof vi.fn> };
let watch: Watch;
let recorders: number;
let level: number;
let track: { stop: ReturnType<typeof vi.fn> };

class StandInRecorder {
  state = 'inactive';
  mimeType = 'audio/webm';
  ondataavailable: ((e: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;
  constructor() { recorders += 1; }
  start() { this.state = 'recording'; }
  stop() {
    this.state = 'inactive';
    this.ondataavailable?.({ data: new Blob(['made-up sound'], { type: 'audio/webm' }) });
    this.onstop?.();
  }
}
class StandInContext {
  createAnalyser() { return { fftSize: 1024, getFloatTimeDomainData: (a: Float32Array) => a.fill(level) }; }
  createMediaStreamSource() { return { connect: () => undefined }; }
  close() { return Promise.resolve(); }
}

function standIn(getUserMedia: () => Promise<unknown>) {
  recorders = 0;
  track = { stop: vi.fn() };
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: vi.fn(getUserMedia) } });
  vi.stubGlobal('MediaRecorder', StandInRecorder);
  vi.stubGlobal('AudioContext', StandInContext);
  URL.createObjectURL = vi.fn(() => 'blob:w1775-take');
  URL.revokeObjectURL = vi.fn();
  watch = {
    fetch: vi.fn(), xhr: vi.fn(), beacon: vi.fn(), socket: vi.fn(),
    local: vi.spyOn(Storage.prototype, 'setItem'), session: vi.spyOn(window.sessionStorage, 'setItem'),
    idb: vi.fn(), cache: vi.fn(),
  };
  vi.stubGlobal('fetch', watch.fetch);
  // W3423 (G91, FU-2289): vitest 4 types vi.fn() as Mock<Procedure | Constructable>, so the stand-in is named as a
  // plain function for open's overloads (a type only; the same mock is called)
  vi.spyOn(XMLHttpRequest.prototype, 'open').mockImplementation(watch.xhr as (...args: unknown[]) => void);
  Object.defineProperty(navigator, 'sendBeacon', { configurable: true, value: watch.beacon });
  vi.stubGlobal('WebSocket', watch.socket);
  vi.stubGlobal('indexedDB', { open: watch.idb, deleteDatabase: watch.idb });
  vi.stubGlobal('caches', { open: watch.cache, delete: watch.cache, match: watch.cache });
}
const nothingLeft = () => {
  for (const [name, spy] of Object.entries(watch)) expect(spy, `${name} was called`).not.toHaveBeenCalled();
};
const stream = () => Promise.resolve({ getTracks: () => [track] });

beforeEach(() => { level = 0.5; });
afterEach(() => { vi.unstubAllGlobals(); });

describe('W1775: hear yourself, on this device only', () => {
  it('asks for nothing until Start is pressed, and a microphone not allowed says why and records nothing', async () => {
    standIn(() => Promise.reject(Object.assign(new Error('denied'), { name: 'NotAllowedError' })));
    render(<HearYourself said={SAID} words={WORDS} />);
    await waitFor(() => expect(screen.getByTestId('hear-yourself-said').textContent).toBe(SAID));
    expect(navigator.mediaDevices.getUserMedia).not.toHaveBeenCalled();
    fireEvent.click(screen.getByTestId('hear-yourself-start'));
    await waitFor(() => expect(screen.getByTestId('hear-yourself-refusal').textContent).toContain('The microphone was not allowed, so nothing was recorded'));
    expect(navigator.mediaDevices.getUserMedia).toHaveBeenCalledTimes(1);
    expect(recorders).toBe(0);
    expect(screen.queryByTestId('hear-yourself-replay')).toBeNull();
    nothingLeft();
  });

  it('records, replays from this tab and discards: nothing is sent or kept, and the microphone is let go', async () => {
    standIn(stream);
    const { container } = render(<HearYourself said={SAID} words={WORDS} />);
    fireEvent.click(screen.getByTestId('hear-yourself-start'));
    await waitFor(() => expect(screen.getByTestId('hear-yourself-stop')).toBeTruthy());
    expect(navigator.mediaDevices.getUserMedia).toHaveBeenCalledWith({ audio: true, video: false });
    fireEvent.click(screen.getByTestId('hear-yourself-stop'));
    await waitFor(() => expect(screen.getByTestId('hear-yourself-replay').getAttribute('src')).toBe('blob:w1775-take'));
    expect(track.stop).toHaveBeenCalled();
    expect(container.querySelectorAll('audio')).toHaveLength(1);
    fireEvent.click(screen.getByTestId('hear-yourself-discard'));
    await waitFor(() => expect(screen.queryByTestId('hear-yourself-replay')).toBeNull());
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:w1775-take');
    expect(container.querySelectorAll('audio')).toHaveLength(0);
    nothingLeft();
  });

  it('drops the recording when the card closes', async () => {
    standIn(stream);
    const { unmount } = render(<HearYourself said={SAID} words={WORDS} />);
    fireEvent.click(screen.getByTestId('hear-yourself-start'));
    await waitFor(() => expect(screen.getByTestId('hear-yourself-stop')).toBeTruthy());
    fireEvent.click(screen.getByTestId('hear-yourself-stop'));
    await waitFor(() => expect(screen.getByTestId('hear-yourself-replay')).toBeTruthy());
    unmount();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:w1775-take');
    nothingLeft();
  });

  it('review 1: the card closed while recording makes no take and lets the microphone go', async () => {
    standIn(stream);
    const { unmount } = render(<HearYourself said={SAID} words={WORDS} />);
    fireEvent.click(screen.getByTestId('hear-yourself-start'));
    await waitFor(() => expect(screen.getByTestId('hear-yourself-stop')).toBeTruthy());
    unmount();
    expect(track.stop).toHaveBeenCalled();
    expect(URL.createObjectURL).not.toHaveBeenCalled();
    nothingLeft();
  });

  it('review 1: the card closed while the microphone is asked for lets it go once granted', async () => {
    let grant: (s: unknown) => void = () => undefined;
    standIn(() => new Promise(r => { grant = r; }));
    const { unmount } = render(<HearYourself said={SAID} words={WORDS} />);
    fireEvent.click(screen.getByTestId('hear-yourself-start'));
    await waitFor(() => expect(navigator.mediaDevices.getUserMedia).toHaveBeenCalledTimes(1));
    unmount();
    await act(async () => { grant({ getTracks: () => [track] }); await Promise.resolve(); });
    expect(track.stop).toHaveBeenCalled();
    expect(recorders).toBe(0);
    nothingLeft();
  });

  it('offers the next word of the text shown after the set quiet, measured on the device only', async () => {
    standIn(stream);
    level = 0;
    render(<HearYourself said={SAID} words={WORDS} quietMs={300} />);
    fireEvent.click(screen.getByTestId('hear-yourself-start'));
    await waitFor(() => expect(screen.getByTestId('hear-yourself-next-word')).toBeTruthy(), { timeout: 3000 });
    fireEvent.click(screen.getByTestId('hear-yourself-next-word'));
    await waitFor(() => expect(screen.getByTestId('hear-yourself-cue').textContent).toBe('w1775a'));
    nothingLeft();
  });

  it('offers nothing while the learner is reciting (the level stays above the quiet)', async () => {
    standIn(stream);
    level = 0.5;
    render(<HearYourself said={SAID} words={WORDS} quietMs={300} />);
    fireEvent.click(screen.getByTestId('hear-yourself-start'));
    await waitFor(() => expect(screen.getByTestId('hear-yourself-stop')).toBeTruthy());
    await act(() => new Promise(r => setTimeout(r, 800)));
    expect(screen.queryByTestId('hear-yourself-next-word')).toBeNull();
    nothingLeft();
  });
});
