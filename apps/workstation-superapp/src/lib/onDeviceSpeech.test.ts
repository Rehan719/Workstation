// W1911 (P6.6 clause 2) - spoken navigation only where an on-device engine serves: the browser's own engine is never
// on-device (even one registered as a host's that says it is), a host's engine that reports on-device is used; the
// command list is fixed (English only so far), Arabic is not taken; never listening while a recording, a take or a
// score is on the page, or while recitation audio plays.
import { afterEach, describe, expect, it, vi } from 'vitest';

import { markListening } from './listening';
import { NO_ON_DEVICE, NOT_ARABIC, NOT_A_COMMAND, NOT_NOW_PLAYING, NOT_NOW_RECORDING,
  NOT_THIS_LANGUAGE, engineCheck, mayListen, parseCommand, registerOnDeviceEngine } from './onDeviceSpeech';

const engine = (kind: string, onDevice: boolean) => ({ kind, name: 'a made-up engine', onDevice, listen: () => () => {} });

afterEach(() => {
  registerOnDeviceEngine(null);
  vi.unstubAllGlobals();
  markListening('w1911-test', false);
  document.body.innerHTML = '';
});

describe('onDeviceSpeech (W1911)', () => {
  it('never treats the browser engine as on-device', () => {
    vi.stubGlobal('webkitSpeechRecognition', function SR() {});
    const c = engineCheck();
    expect(c.available).toBe(false);
    expect(c.onDevice).toBe(false);
    expect(c.said).toBe(NO_ON_DEVICE);
    registerOnDeviceEngine(engine('browser', true));
    expect(engineCheck().available).toBe(false);
    registerOnDeviceEngine(engine('host', false));
    expect(engineCheck().available).toBe(false);
  });

  it('says none is available when there is no engine at all', () => {
    expect(engineCheck()).toEqual({ available: false, onDevice: false, said: NO_ON_DEVICE, engine: null });
  });

  it("uses a host's engine that reports on-device", () => {
    registerOnDeviceEngine(engine('host', true));
    const c = engineCheck();
    expect(c.available && c.onDevice && c.engine?.kind === 'host').toBe(true);
  });

  it('reads only the fixed commands, in English only, and no Arabic', () => {
    expect(parseCommand('Open surah 2.', 'en-GB').command).toEqual({ kind: 'open-surah', surah: 2 });
    expect(parseCommand('next ayah', 'en').command).toEqual({ kind: 'next-ayah' });
    expect(parseCommand('play', 'en').command).toEqual({ kind: 'play' });
    expect(parseCommand('search patience in prayer', 'en').command).toEqual({ kind: 'search', words: 'patience in prayer' });
    expect(parseCommand('open surah 115', 'en')).toEqual({ command: null, said: NOT_A_COMMAND });
    expect(parseCommand('write this down', 'en')).toEqual({ command: null, said: NOT_A_COMMAND });
    expect(parseCommand('play', 'fr')).toEqual({ command: null, said: NOT_THIS_LANGUAGE });
    const letters = [0x643, 0x62a, 0x628].map(c => String.fromCharCode(c)).join('');
    expect(parseCommand(`search ${letters}`, 'en')).toEqual({ command: null, said: NOT_ARABIC });
  });

  it('never listens while recording or while a recitation plays', () => {
    expect(mayListen()).toEqual({ ok: true, said: '' });
    markListening('w1911-test', true);
    expect(mayListen()).toEqual({ ok: false, said: NOT_NOW_RECORDING });
    markListening('w1911-test', false);
    const audio = document.createElement('audio');
    Object.defineProperty(audio, 'paused', { value: false });
    document.body.appendChild(audio);
    expect(mayListen()).toEqual({ ok: false, said: NOT_NOW_PLAYING });
    //  review 2 (W1911): a video element playing counts too
    document.body.innerHTML = '';
    const video = document.createElement('video');
    Object.defineProperty(video, 'paused', { value: false });
    document.body.appendChild(video);
    expect(mayListen()).toEqual({ ok: false, said: NOT_NOW_PLAYING });
  });
});
