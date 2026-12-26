// G185 (FU-3512) - THE BROWSER'S OWN SPEECH ENGINES, OPENED IN ONE PLACE. A browser can turn a voice into words
// (SpeechRecognition) and read words aloud (speechSynthesis). Either may be done by a service of the company that makes
// the browser, on its machines, perhaps in another country, and a page cannot see where. So:
//  - no page file but this one names either engine (agentic_core/privacy_facts.py SPEECH_FILES is the record of who
//    may; its --check is red for any other);
//  - each control that opens one shows the sentence below beside it, before it is pressed, not in a tooltip alone;
//  - "on this device" is said only where the browser itself answers so: SpeechRecognition.available(...) with
//    processLocally answering 'available', and the recogniser is then told to stay on the device; a voice only where
//    the browser marks it localService, and that voice is then the one used;
//  - the pages where a voice is religious practice, health, a legal matter or about a child, and a child, never get
//    either engine, whatever the browser answers: "local" is the browser's own word for a voice, which no page can check
//    (review 1). A page about such a subject (an entity of care in the cockpit) closes the companion beside it too.
import { useContext, useEffect, useState, useSyncExternalStore } from 'react';
import { SessionAnswer } from './sessionAnswer';
import { silenceIsRight } from '../components/ReadFailures';

export const HEARD_ELSEWHERE = 'Your browser may send your voice to the company that makes it, perhaps in another country, '
  + 'to turn it into words. This platform receives only the words.';
export const HEARD_ON_DEVICE = 'Your browser says it turns your voice into words on this device. This platform receives '
  + 'only the words.';
export const READ_ELSEWHERE = 'Spoken replies: your browser may send the words to the company that makes it, perhaps in '
  + 'another country, to read them aloud.';
export const READ_ON_DEVICE = 'Spoken replies: your browser says its voice for this is on this device.';
export const READ_NOT_HERE = 'Replies are not read aloud here. A browser may send words to the company that makes it, so '
  + 'its voice is not used for faith, health or legal matters, or by a child.';
export const NO_BROWSER_VOICE = 'Voice typing is not offered here. A browser may send a voice to the company that makes '
  + 'it, so it is not used for faith, health or legal matters, or by a child. Type the words instead.';

//  The pages and subjects closed to the browser's recogniser. /qep closes /qep-religion too.
export const CLOSED_PAGES = ['/religion', '/qep', '/children', '/care', '/law', '/safeguarding'];
export const CLOSED_SUBJECTS = ['religion', 'care', 'law'];

/** Whether this address is a closed page, read as the router reads it: without regard to case, with its escapes read. */
export function closedPage(pathname: string): boolean {
  const p = String(pathname ?? '').replace(/%([0-7][0-9a-fA-F])/g, (_m, h: string) => String.fromCharCode(parseInt(h, 16)))
    .toLowerCase().replace(/\/{2,}/g, '/');
  return CLOSED_PAGES.some(c => p === c || p.startsWith(`${c}/`) || p.startsWith(`${c}-`));
}

const isChild = (session: unknown): boolean =>
  (session as { review_account?: { mode?: string } } | undefined)?.review_account?.mode === 'child';

//  review 1 - the closed subjects on screen now, each by the control that shows one: the companion stands beside every
//  page and cannot see its subject, so it reads this
const onScreen = new Set<object>();
const watching = new Set<() => void>();
const watch = (f: () => void) => { watching.add(f); return () => { watching.delete(f); }; };
const anyClosedSubject = (): boolean => onScreen.size > 0;

/** Whether the browser's speech engines are closed here: by the page, by the subject in hand, or because a child is
 *  signed in. A closed subject named here closes the companion beside the page for as long as it is on screen. */
export function useClosedToBrowserVoice(subject?: string | null): boolean {
  const child = isChild(useContext(SessionAnswer));
  const here = typeof window === 'undefined' ? '' : window.location.pathname;
  const closed = CLOSED_SUBJECTS.includes(String(subject ?? '').trim().toLowerCase());
  useEffect(() => {
    if (!closed) return undefined;
    const me = {};
    onScreen.add(me); watching.forEach(f => f());
    return () => { onScreen.delete(me); watching.forEach(f => f()); };
  }, [closed]);
  return child || closedPage(here) || closed;
}

/** The same for what stands beside a page and has no subject of its own (the companion): closed as the page is, and
 *  while anything on it is about a closed subject. */
export function useClosedBesideThePage(pathname: string): boolean {
  const beside = useSyncExternalStore(watch, anyClosedSubject, anyClosedSubject);
  return useClosedToBrowserVoice() || closedPage(pathname) || beside;
}

type Recogniser = any;
function recogniserClass(): (new () => Recogniser) | null {
  if (typeof window === 'undefined') return null;
  return (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition || null;
}

export const browserHears = (): boolean => recogniserClass() !== null;

/** Whether the browser says it recognises this language on the device, now. Anything but its plain 'available' is no. */
async function hearsOnDevice(lang: string): Promise<boolean> {
  const C = recogniserClass() as any;
  if (!C || typeof C.available !== 'function' || !('processLocally' in (C.prototype ?? {}))) return false;
  try { return (await C.available({ langs: [lang], processLocally: true })) === 'available'; } catch { return false; }
}

/** The same, for a control on screen: false until the browser has answered for this language. */
export function useHearsOnDevice(lang: string): boolean {
  const [yes, setYes] = useState<{ lang: string; yes: boolean }>({ lang, yes: false });
  useEffect(() => {
    let live = true;
    void hearsOnDevice(lang).then(y => { if (live) setYes({ lang, yes: y }); });
    return () => { live = false; };
  }, [lang]);
  return yes.lang === lang && yes.yes;
}

/** A recogniser for one listening. onDevice is what the sentence beside the button said: then it may not leave it. */
export function openRecogniser(lang: string, onDevice: boolean): Recogniser {
  const C = recogniserClass();
  if (!C) throw new Error('this browser has no speech recognition');
  const rec = new C();
  rec.lang = lang;
  if (onDevice) rec.processLocally = true;
  return rec;
}

export const browserReads = (): boolean => typeof window !== 'undefined' && !!window.speechSynthesis;

function voiceOnDevice(): SpeechSynthesisVoice | null {
  try {
    const local = (window.speechSynthesis.getVoices?.() ?? []).filter(v => v.localService === true);
    return local.find(v => v.default) ?? local.find(v => /^en\b/i.test(v.lang)) ?? local[0] ?? null;
  } catch { return null; }
}

/** Whether the browser names a voice on this device. Its list can come late, so it is read again when it changes. */
export function useReadsOnDevice(): boolean {
  const [yes, setYes] = useState(() => browserReads() && voiceOnDevice() !== null);
  useEffect(() => {
    if (!browserReads()) return undefined;
    const read = () => setYes(voiceOnDevice() !== null);
    read();
    const s = window.speechSynthesis;
    s.addEventListener?.('voiceschanged', read);
    return () => s.removeEventListener?.('voiceschanged', read);
  }, []);
  return yes;
}

/** Read words aloud with the browser: with a voice it marks as on this device whenever it names one. Never called where
 *  the browser's voice is closed: each caller asks useClosedToBrowserVoice or useClosedBesideThePage first. */
export function readAloud(text: string, how: { volume?: number; done?: () => void }): void {
  const voice = voiceOnDevice();
  const u = new SpeechSynthesisUtterance(text);
  if (voice) { u.voice = voice; u.lang = voice.lang; }
  if (how.volume !== undefined) u.volume = how.volume;
  if (how.done) { u.onend = how.done; u.onerror = how.done; }
  window.speechSynthesis.speak(u);
}

export function stopReading(): void {
  try { window.speechSynthesis?.cancel(); } catch { silenceIsRight('a browser with nothing being read has nothing to stop')(); }
}
