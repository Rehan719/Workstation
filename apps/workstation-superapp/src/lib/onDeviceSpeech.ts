import { listeningNow } from './listening';
import { holdsArabicScript } from './arabicVoice';   // W1826 (M40) - the voice's own Arabic ranges

//  W1911 (P6.6 clause 2) - SPOKEN NAVIGATION ON THE QURAN PAGES, ONLY WHERE AN ON-DEVICE ENGINE SERVES. A fixed list of
//  commands in the interface language ("open surah N", "next ayah", "play", "search ..."), heard by a speech engine that
//  REPORTS it runs on this device. The browser's own speech engine is never on-device here and is never reached from
//  this file: a browser may send the audio to its vendor to be recognised (P5.17 cl 6), so without a host's engine the
//  control says NO_ON_DEVICE and stays off (M29's census of listeners stands). An on-device engine is one a host registers
//  (registerOnDeviceEngine: a desktop shell's own recogniser, for instance); none is registered in this tree.
//  Commands only: the words heard are matched against the list and dropped; they are never put into a field (no
//  dictation into a Quran field), never kept, and nothing is voiced (no Arabic, no anything: no speech synthesis here).
//  Never listening while the recorder records or holds a take or a score is shown (W1775's recorder, through
//  lib/listening), nor while any recitation audio plays on the page.

export const NO_ON_DEVICE = 'voice commands need an on-device speech engine, none is available here';
export const NOT_NOW_RECORDING = 'not listening: a recording, a take or a score is on the page';
export const NOT_NOW_PLAYING = 'not listening: a recitation is playing';
export const NOT_THIS_LANGUAGE = 'voice commands are offered in English only so far; your interface language has none yet';
export const NOT_A_COMMAND = 'not a command: say one of the commands listed';
export const NOT_ARABIC = 'not a command: Arabic is not taken by voice here';
export const STOPPED_AWAY = 'stopped listening: the page was left or put away';

export interface SpeechEngine {
  /** "browser" for the browser's own engine; any other kind is a host's. */
  kind: string;
  name: string;
  /** What the engine reports of itself: true only when it recognises speech on this device, sending nothing away. */
  onDevice: boolean;
  /** Start listening for one utterance in `lang`; `heard` gets the words, `done` is called when it stops. Returns stop. */
  listen(lang: string, heard: (text: string) => void, done: () => void): () => void;
}

export interface EngineCheck { available: boolean; onDevice: boolean; said: string; engine: SpeechEngine | null }

let hosted: SpeechEngine | null = null;

/** A host's on-device engine (or null to remove it). Nothing in this tree registers one. */
export function registerOnDeviceEngine(engine: SpeechEngine | null): void {
  hosted = engine;
}

/** THE CAPABILITY CHECK: an engine is used only when it says it is on-device, and the browser's engine never is. */
export function engineCheck(): EngineCheck {
  if (hosted && hosted.kind !== 'browser' && hosted.onDevice === true) {
    return { available: true, onDevice: true, said: `voice commands are heard on this device by ${hosted.name}`, engine: hosted };
  }
  return { available: false, onDevice: false, said: NO_ON_DEVICE, engine: null };
}

/** Whether recitation audio is playing anywhere on the page (any audio or video element: review 2). */
export function recitationPlaying(): boolean {
  if (typeof document === 'undefined') return false;
  return Array.from(document.querySelectorAll<HTMLMediaElement>('audio, video')).some(a => !a.paused && !a.ended);
}

/** Whether the page may listen now: never while recording (or a take or a score is shown), never while audio plays. */
export function mayListen(): { ok: boolean; said: string } {
  if (listeningNow()) return { ok: false, said: NOT_NOW_RECORDING };
  if (recitationPlaying()) return { ok: false, said: NOT_NOW_PLAYING };
  return { ok: true, said: '' };
}

export type Command =
  | { kind: 'open-surah'; surah: number }
  | { kind: 'next-ayah' }
  | { kind: 'play' }
  | { kind: 'search'; words: string };

/** The fixed command list, per interface language (English only so far). */
export const COMMANDS: Record<string, string[]> = { en: ['open surah N', 'next ayah', 'play', 'search ...'] };


/** The interface language's command list, or null when it has none. */
export function commandsFor(lang: string): string[] | null {
  return COMMANDS[String(lang || 'en').toLowerCase().split('-')[0]] ?? null;
}

/** One heard utterance read as a command of the list, or the sentence for why it is none. Nothing else is read. */
export function parseCommand(heard: string, lang: string): { command: Command | null; said: string } {
  if (!commandsFor(lang)) return { command: null, said: NOT_THIS_LANGUAGE };
  const t = String(heard || '').trim().toLowerCase().replace(/\s+/g, ' ').replace(/[.!?]+$/, '');
  if (holdsArabicScript(t)) return { command: null, said: NOT_ARABIC };
  let m = /^open surah (\d{1,3})$/.exec(t);
  if (m) {
    const n = Number(m[1]);
    return n >= 1 && n <= 114 ? { command: { kind: 'open-surah', surah: n }, said: '' } : { command: null, said: NOT_A_COMMAND };
  }
  if (t === 'next ayah') return { command: { kind: 'next-ayah' }, said: '' };
  if (t === 'play') return { command: { kind: 'play' }, said: '' };
  m = /^search (.{3,200})$/.exec(t);
  if (m) return { command: { kind: 'search', words: m[1] }, said: '' };
  return { command: null, said: NOT_A_COMMAND };
}
