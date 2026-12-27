// FU-3774 (W3544) - WHY AN ANSWER WAS NOT SENT TO AN OUTSIDE AI MODEL, FOR EVERY PAGE. The reply says it (kept_on_platform,
// profile_kept_in, external_ai) and most pages dropped it. Every reply passes lib/auth.ts, and every streamed one
// lib/agui.ts: both hand it to `heard`, and the app's shell draws what was heard under the page it was sent from
// (components/WhyStayed.tsx). So no page says it for itself, and a new page cannot forget to.
//
// Nothing is read, kept or shown while the outside switch is off (SendState.on, the server's word). A reason is shown in
// one of whyStayed.json's sentences and never in the reply's own, which may quote a person's word.
import { useSyncExternalStore } from 'react';

import { outsideOn, whenSendStateChanges } from './sendOutside';
import TABLE from './whyStayed.json';

const FALLS_TO: string = TABLE.else;

/** The plain sentence for one reason of the server's: only ever one from the table. */
export function plainWhy(reason: string): string {
  const said = reason.toLowerCase();
  return TABLE.reasons.find(r => r.has.some(h => said.includes(h)))?.says ?? FALLS_TO;
}

/** A route's own whole sentence (the Education forms' external_ai.said), with the words it was found by left out. */
export const unquoted = (said: string): string =>
  said.replace(/(names religious content|stage of education|care or health material|speaks of a person) \([^()]*\)/gi, '$1');

type Obj = Record<string, unknown>;
const words = (v: unknown): string | null => (typeof v === 'string' && v.trim() ? v : null);

/** The reason one block gives. external_ai is a reason only where it says that nothing may leave. */
function reasonOf(o: Obj): string | null {
  const ext = o.external_ai as Obj | null | undefined;
  return words(o.kept_on_platform) ?? words(o.profile_kept_in)
    ?? (ext && typeof ext === 'object' && ext.may_leave === false ? words(ext.said) ?? words(ext.basis) : null);
}

const DEPTH = 7;

/** Every different plain sentence in a reply. `lists` false leaves lists out: a list of saved things is not an answer. */
export function whysOf(reply: unknown, lists = true): string[] {
  const out = new Set<string>();
  const walk = (v: unknown, deep: number): void => {
    if (!v || typeof v !== 'object' || deep > DEPTH) return;
    if (Array.isArray(v)) { if (lists) v.forEach(x => walk(x, deep + 1)); return; }
    const why = reasonOf(v as Obj);
    if (why) out.add(plainWhy(why));
    Object.values(v).forEach(x => walk(x, deep + 1));
  };
  walk(reply, 0);
  return [...out];
}

interface Heard { at: string; whys: string[] }
const NONE: Heard = { at: '', whys: [] };
let now: Heard = NONE;
const readers = new Set<() => void>();
const say = (h: Heard): void => { now = h; readers.forEach(r => r()); };

/** The page a request is sent from: its answer is said there and on no page opened since. */
export const pageNow = (): string => window.location.pathname;

/** One reply. An act's answer takes the place of what was said before; a read adds to it (a job's result, a saved answer),
 *  and so does a later frame of one streamed answer (`more`). */
export function heard(reply: unknown, method: string | undefined, sentFrom: string, more = false): boolean {
  if (!outsideOn() || sentFrom !== pageNow()) return false;
  const read = ['GET', 'HEAD'].includes(String(method ?? 'GET').toUpperCase());
  const whys = whysOf(reply, !read);
  if (!whys.length) return false;
  const before = (read || more) && now.at === sentFrom ? now.whys : [];
  say({ at: sentFrom, whys: [...new Set([...before, ...whys])] });
  return true;
}

export const forgetWhys = (): void => { if (now !== NONE) say(NONE); };
whenSendStateChanges(() => { if (!outsideOn()) forgetWhys(); });

export const useWhys = (path: string): string[] => {
  const h = useSyncExternalStore(cb => { readers.add(cb); return () => { readers.delete(cb); }; }, () => now, () => NONE);
  return h.at === path ? h.whys : NONE.whys;
};
