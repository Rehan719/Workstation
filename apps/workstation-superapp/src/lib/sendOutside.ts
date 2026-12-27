// G181 (FU-3771) - THE PERSON'S OWN TICK, FOR ONE REQUEST. The Owner's ruling of 27 December 2026: asked "Should text that
// people type go to an outside AI only when they tick that request as OK to send?", they said "Yes, tick each request".
//
// The rule is the server's (agentic_core/ai/persons_mark.py): this file only carries a tick the person has just given to
// the one request it was given for. A tick is held for the doors (routes) of the box it was given in. The first request
// the page sends to one of them takes it, and it is gone: the box unticks, and nothing here can send it twice. It is held
// in this page's memory only, never in the browser's storage, a draft or My Work. lib/auth.ts, which every /api call
// passes, asks takeTick for it; a call sent again (a renewed sign-in, a busy platform) is the same request with the same
// mark, and never takes another.
import { useSyncExternalStore } from 'react';

export const SEND_HEADER = 'X-Workstation-Send-Outside';
//  A form that can stand on a page beside another form for the same door names its box in this header (fromBox), so one
//  form's tick never goes with the other's request. lib/auth.ts reads it and takes it off: it is never sent.
export const FROM_HEADER = 'X-Workstation-Send-From';
export const fromBox = (name: string): Record<string, string> => ({ [FROM_HEADER]: name });

//  mayGoTo: every company the request could reach. With two in the Owner's order the next is tried when the first fails
//  on: the Owner's outside switch, as the server reads it; possible is false with it on too (a saved profile that stays)
export interface SendState { on?: boolean; possible: boolean; to: string | null; mayGoTo?: string[]; doors: string[] }
const NOTHING: SendState = { possible: false, to: null, doors: [] };

let state: SendState = NOTHING;
const readers = new Set<() => void>();
const said = (s: SendState): void => { state = s; readers.forEach(r => r()); };

/** Read by the app's shell (App.tsx), never by a page: whether a tick could send anything now. Anything it cannot read is
 *  "no", so no box is shown. */
export async function readSendState(): Promise<void> {
  try {
    const r = await fetch('/api/v1/send-outside');
    const d = r.ok ? await r.json() : null;
    said(d?.possible === true && typeof d.to === 'string' && Array.isArray(d.doors)
      ? { possible: true, to: d.to, doors: d.doors.filter((x: unknown) => typeof x === 'string'),
        mayGoTo: Array.isArray(d.may_go_to) ? d.may_go_to.filter((x: unknown) => typeof x === 'string') : [d.to], on: d.on === true }
      : d?.on === true ? { ...NOTHING, on: true } : NOTHING);
  } catch { said(NOTHING); }
}

/** For a test, and for the shell when who is signed in changes. */
export const setSendState = (s: Partial<SendState> | null): void => said(s ? { ...NOTHING, ...s } : NOTHING);

export const outsideOn = (): boolean => state.on === true;
export const whenSendStateChanges = (cb: () => void): void => { readers.add(cb); };

export const useSendState = (): SendState =>
  useSyncExternalStore(cb => { readers.add(cb); return () => { readers.delete(cb); }; }, () => state, () => NOTHING);

const NAMES: Record<string, string> = { anthropic: 'Anthropic', openai: 'OpenAI' };
export const providerName = (p: string | null | undefined): string => (p ? NAMES[p] ?? p : 'an outside company');
export const toWhom = (s: SendState): string => (s.mayGoTo?.length ? s.mayGoTo : [s.to]).map(providerName).join(' or ');

/** "/api/v1/projects/{project_id}/run" against the address a call goes to. */
export const doorMatches = (door: string, url: string): boolean => {
  const path = url.split(/[?#]/)[0].replace(/\/+$/, '').split('/');
  const want = door.replace(/^POST /, '').split('/');
  return want.length === path.length && want.every((w, i) => (/^\{.*\}$/.test(w) ? path[i] !== '' : w === path[i]));
};

export interface Box { name?: string; doors: string[]; ticked: boolean; taken: (mark: string | null, tickNotUsed?: boolean) => void }
const boxes = new Map<symbol, Box>();
export const holdBox = (key: symbol, box: Box): void => { boxes.set(key, box); };
export const dropBox = (key: symbol): void => { boxes.delete(key); };

const freshMark = (): string => Array.from(crypto.getRandomValues(new Uint8Array(32)), b => b.toString(16).padStart(2, '0')).join('');

/** Asked by lib/auth.ts as a request is sent, once for each request: the header's value when the box of the form that
 *  sends it is ticked, else null. The tick is used up here. Two boxes that could both be meant give none, and both untick. */
export function takeTick(method: string | undefined, url: string, from?: string | null): string | null {
  if (String(method ?? 'GET').toUpperCase() !== 'POST') return null;
  const mine = [...boxes.values()].filter(b => b.name === (from || undefined) && b.doors.some(d => doorMatches(d, url)));
  const mark = mine.length === 1 && mine[0].ticked ? freshMark() : null;
  mine.forEach(b => { const tickNotUsed = b.ticked && !mark; b.ticked = false; b.taken(mark, tickNotUsed); });
  return mark ? `this-request ${mark}` : null;
}

export interface Outcome { known: boolean; answered: boolean; sent_to: string[]; why: string | null }

/** What became of the one request that carried this mark, read until its answer is written. Null when it cannot be known:
 *  the read fails, or the server has not heard of the mark after several reads. */
export async function outcomeOf(mark: string, stop: () => boolean, everyMs = 1500): Promise<Outcome | null> {
  let wait = everyMs;
  for (let unheard = 0; unheard < 6 && !stop(); wait = Math.min(wait * 1.2, everyMs * 6)) {
    await new Promise(done => { setTimeout(done, wait); });
    if (stop()) return null;
    try {
      const r = await fetch(`/api/v1/send-outside/requests/${mark}`);
      const d = r.ok ? await r.json() as Outcome : null;
      if (d?.known && d.answered) return d;
      if (!d?.known) unheard += 1;
    } catch { return null; }
  }
  return null;
}
