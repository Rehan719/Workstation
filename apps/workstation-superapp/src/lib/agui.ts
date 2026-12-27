// W3314 (AP-15, P17.15; merged round G21) - THE ONE AG-UI CLIENT: the app's reader of a streamed run.
//
// It replaces lib/stream.ts's streamPost (W1008), which read `data:` lines and dropped anything else. A run is now the
// server's (agentic_core/interop/agui/adapter.py): asked for with the header `X-WS-Stream: ag-ui`, it answers AG-UI 1.0
// events, each with its id, from the caller's own run log. This reader:
//   - hands each frame of the route's own answer (a CUSTOM "ws.frame" event) to the page, as streamPost did;
//   - DEDUPES BY ID: an event at or below the last id read is not handed on twice;
//   - RESUMES a dropped connection: the run is read again from the last id (GET /api/v1/agui/runs/{id}/events with
//     Last-Event-ID), with a capped backoff. The request is NEVER sent again (a run is never started twice);
//   - on a gap (an id the server no longer holds) takes the server's STATE_SNAPSHOT in place of what it missed;
//   - SAYS a frame it cannot read (not JSON, or an event family it does not know) as an error event, never drops it;
//   - stops: its AbortSignal cancels the read and asks the server to stop the run (POST .../stop), also when the stop
//     comes before RUN_STARTED has named the run (it then waits for that name, unseen by the page);
//   - applies a STATE_DELTA only by S-4's rules (add, replace and remove; no __proto__, constructor or prototype
//     segment; at most 64 KB, depth 8 and 200 operations): the state is the server's, read, never sent back.
// G86 (FU-2882): the route's text now comes as TEXT_MESSAGE_* events and its stages inside STEP_*. A piece of text is
// handed to the page in the shape its routes write it ({token, content, done: false}: a page reads the one it knows);
// a stage's frame whose text comes as a message ({"content": {"ws_text": id}}) is held until that message ends, then
// handed on with its text back in place.
// An answer in the pages' form (a server or a stub that does not answer AG-UI) is read as before: each data frame to
// the page. refusalOf moved here from lib/stream.ts (S-18); AP-16 (W3315, merged round G31) removed that shim.
//
// W3315 (AP-16, P17.16; merged round G31) - aguiFeed reads a LIVE FEED (a GET that is no run: the Agent Hub's message
// stream): the same header, the same frame reader, each CUSTOM "ws.frame" to the page; nothing is kept on the server,
// so a feed that drops is said (onError), never resumed. It is fetch, not EventSource, so the sign-in's own fetch
// wrapper (lib/auth.ts) carries the bearer, which EventSource never could.
import { axiosDetail, bodyOrNull, errorMessage } from './api';
import { noteComment } from './helpFirst';   // G190 (FU-3610)
import { silenceIsRight } from '../components/ReadFailures';
import { heard, pageNow } from './whyStayed';   // FU-3774 - why a streamed answer was not sent outside

/** W1009 - the sentence for a refused streamed run: the server's status and reason, a field check (which answers a
 *  list) by its field. Every page that reads a streamed run says a refusal in it. */
export async function refusalOf(res: Response): Promise<string> {
  const d = await bodyOrNull(res);
  return `Failed (HTTP ${res.status}): ${axiosDetail({ response: { data: d } }, 'no reason given')}`;
}

export const STREAM_HEADER = 'X-WS-Stream';
export const STREAM_VALUE = 'ag-ui';
const ANSWER_HEADER = 'X-WS-AGUI';

/** The AG-UI 1.0 families the server emits (events.py's FAMILIES). A reasoning event is never among them. */
export const AGUI_TYPES = [
  'RUN_STARTED', 'RUN_FINISHED', 'RUN_ERROR', 'STEP_STARTED', 'STEP_FINISHED',
  'TEXT_MESSAGE_START', 'TEXT_MESSAGE_CONTENT', 'TEXT_MESSAGE_END',
  'TOOL_CALL_START', 'TOOL_CALL_ARGS', 'TOOL_CALL_END', 'TOOL_CALL_RESULT',
  'STATE_SNAPSHOT', 'STATE_DELTA', 'MESSAGES_SNAPSHOT', 'ACTIVITY_SNAPSHOT', 'CUSTOM',
] as const;
export type AguiType = typeof AGUI_TYPES[number];
export type AguiEvent = { type: AguiType; [k: string]: unknown };
const KNOWN = new Set<string>(AGUI_TYPES);
export const CUSTOM_NAMES = ['ws.frame', 'ws.raw', 'ws.interrupt', 'ws.resumed', 'ws.queued', 'ws.a2a'] as const;

export const NOT_JSON = 'A frame of the answer could not be read (it is not JSON), so it is shown here, not dropped.';
export const UNKNOWN_EVENT = 'The answer sent an event this page does not know';
export const LOST = 'The connection to the run was lost and could not be resumed; what arrived is shown.';
export const GONE = 'The run is no longer kept on the server, so it could not be resumed; what arrived is shown.';
export const NO_STREAM = 'The server answered without a stream, so nothing ran here.';
/** How long a stop pressed before the run was named waits for RUN_STARTED (ms). */
export const STOP_WAIT_MS = 10000;

export interface AguiOptions {
  /** Aborting it stops the run: the read is cancelled and the server is asked to stop the run. */
  signal?: AbortSignal;
  /** Every AG-UI event, after dedupe (RUN_STARTED, STATE_*, the interrupt outcome ...). */
  onEvent?: (ev: AguiEvent, id: number | null) => void;
  /** A frame that could not be read; the run goes on. Defaults to onError. */
  onProblem?: (said: string) => void;
  /** Resume attempts after a drop (5) and the backoff's first and largest wait, in ms (250, 4000). */
  retries?: number;
  backoffMs?: number;
  backoffCapMs?: number;
}

// ── S-4: the state's delta rules, the server's own (events.py delta_refusal) ─────────────────────────────────────
export const DELTA_OPS = ['add', 'replace', 'remove'] as const;
export const FORBIDDEN_SEGMENTS = ['__proto__', 'constructor', 'prototype'];
export const DELTA_BYTES = 64 * 1024;
export const DELTA_DEPTH = 8;
export const DELTA_OPS_MAX = 200;
type Json = null | boolean | number | string | Json[] | { [k: string]: Json };
type PatchOp = { op: string; path: string; value?: Json };

function segments(path: unknown): string[] | null {
  if (typeof path !== 'string' || !path.startsWith('/')) return null;
  const out: string[] = [];
  for (const s of path.slice(1).split('/')) {
    if (/~[^01]|~$/.test(s)) return null;
    out.push(s.replace(/~1/g, '/').replace(/~0/g, '~'));
  }
  return out;
}

function depthOf(v: unknown, d = 0): number {
  if (d > DELTA_DEPTH + 1) return d;
  if (Array.isArray(v)) return Math.max(d + 1, ...v.map(x => depthOf(x, d + 1)));
  if (v && typeof v === 'object') return Math.max(d + 1, ...Object.values(v).map(x => depthOf(x, d + 1)));
  return d;
}

/** Why a delta is refused (S-4), or null. */
export function deltaRefusal(delta: unknown, schemaKeys?: readonly string[]): string | null {
  if (!Array.isArray(delta)) return 'a state delta is a JSON Patch (a list of operations)';
  if (delta.length > DELTA_OPS_MAX) return `a state delta holds at most ${DELTA_OPS_MAX} operations`;
  if (new TextEncoder().encode(JSON.stringify(delta)).length > DELTA_BYTES) return 'a state delta is at most 64 KB';
  for (const op of delta as PatchOp[]) {
    if (!op || typeof op !== 'object' || !(DELTA_OPS as readonly string[]).includes(op.op)) {
      return "a state delta's operations are add, replace and remove only";
    }
    const segs = segments(op.path);
    if (!segs || (segs.length === 1 && segs[0] === '')) return "an operation's path is a JSON Pointer below the root";
    if (segs.some(s => FORBIDDEN_SEGMENTS.includes(s))) return 'a path segment __proto__, constructor or prototype is never written';
    if (segs.length > DELTA_DEPTH || ('value' in op && segs.length + depthOf(op.value) > DELTA_DEPTH)) {
      return `a state is at most ${DELTA_DEPTH} deep`;
    }
    if (schemaKeys && !schemaKeys.includes(segs[0])) return "the path is outside the run's declared state schema";
  }
  return null;
}

const own = (o: object, k: string) => Object.prototype.hasOwnProperty.call(o, k);

/** A NEW state: the checked delta applied to a copy (the one given is never touched). Throws its refusal. */
export function applyDelta(state: Record<string, Json>, delta: unknown,
                           schemaKeys?: readonly string[]): Record<string, Json> {
  const why = deltaRefusal(delta, schemaKeys);
  if (why) throw new Error(why);
  const doc = JSON.parse(JSON.stringify(state)) as Record<string, Json>;
  for (const op of delta as PatchOp[]) {
    const segs = segments(op.path) as string[];
    let cur: Json = doc;
    for (const s of segs.slice(0, -1)) {
      if (Array.isArray(cur) && /^\d+$/.test(s) && Number(s) < cur.length) cur = cur[Number(s)];
      else if (cur && typeof cur === 'object' && !Array.isArray(cur) && own(cur, s)) cur = (cur as Record<string, Json>)[s];
      else throw new Error('the path names nothing in the state');
    }
    const last = segs[segs.length - 1];
    const value = op.value === undefined ? null : JSON.parse(JSON.stringify(op.value)) as Json;
    if (Array.isArray(cur)) {
      if (last === '-' && op.op === 'add') { cur.push(value); continue; }
      const i = /^\d+$/.test(last) ? Number(last) : -1;
      if (i < 0 || i > cur.length || (op.op !== 'add' && i >= cur.length)) throw new Error('the path names nothing in the state');
      if (op.op === 'add') cur.splice(i, 0, value);
      else if (op.op === 'replace') cur[i] = value;
      else cur.splice(i, 1);
    } else if (cur && typeof cur === 'object') {
      const o = cur as Record<string, Json>;
      if (op.op !== 'add' && !own(o, last)) throw new Error('the path names nothing in the state');
      if (op.op === 'remove') delete o[last];
      else Object.defineProperty(o, last, { value, enumerable: true, writable: true, configurable: true });
    } else {
      throw new Error('the path names nothing in the state');
    }
  }
  return doc;
}

// ── reading server-sent events ───────────────────────────────────────────────────────────────────────────────────
type Dispatch = (id: number | null, data: string) => void;

async function readEvents(res: Response, dispatch: Dispatch, signal?: AbortSignal): Promise<void> {
  const reader = (res.body as ReadableStream<Uint8Array>).getReader();
  //  the stop ends this read at once (a body the fetch's own abort does not reach is cancelled here)
  const cancel = () => { reader.cancel().catch(silenceIsRight('a read already ended has nothing to cancel')); };
  signal?.addEventListener('abort', cancel, { once: true });
  const dec = new TextDecoder();
  let buf = '';
  let id: number | null = null;
  let data: string[] = [];
  const line = (ln: string) => {
    if (ln === '') {
      if (data.length) dispatch(id, data.join('\n'));
      id = null; data = [];
      return;
    }
    if (ln.startsWith(':')) { noteComment(ln); return; }   // a comment: the server's keep-alive, or help first (G190)
    const c = ln.indexOf(':');
    const field = c < 0 ? ln : ln.slice(0, c);
    let value = c < 0 ? '' : ln.slice(c + 1);
    if (value.startsWith(' ')) value = value.slice(1);
    if (field === 'data') data.push(value);
    else if (field === 'id') id = /^\d+$/.test(value) ? Number(value) : null;
  };
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      const lines = buf.split(/\r?\n/);
      buf = lines.pop() ?? '';
      lines.forEach(line);
    }
    if (buf) line(buf);
    line('');                                           // a last frame the stream ended without its blank line
  } finally {
    signal?.removeEventListener('abort', cancel);
    reader.releaseLock?.();
  }
}

const sleep = (ms: number, signal?: AbortSignal) => new Promise<void>(resolve => {
  const t = setTimeout(resolve, ms);
  signal?.addEventListener('abort', () => { clearTimeout(t); resolve(); }, { once: true });
});

/** G86 (FU-2882) - the message a stage's frame names in its text's place, or null (adapter.py's WS_TEXT). */
function textIdOf(value: unknown): string | null {
  const c = value && typeof value === 'object' ? (value as { content?: unknown }).content : null;
  if (!c || typeof c !== 'object' || Array.isArray(c) || Object.keys(c).length !== 1) return null;
  const mid = (c as { ws_text?: unknown }).ws_text;
  return typeof mid === 'string' ? mid : null;
}

function answersAgui(res: Response): boolean {
  try { return res.headers?.get?.(ANSWER_HEADER) === '1'; } catch { return false; }
}

/** POST `body` to `url` and read the run it starts: each frame of the route's answer to `onFrame`, then `onDone`. A
 *  refusal, an answer with no stream, a run that failed, or a server that cannot be reached goes to `onError` as one
 *  sentence; a frame that cannot be read to `onProblem`. A dropped connection resumes from the last id read. */
export async function aguiPost<E>(
  url: string,
  body: object,
  toPage: (ev: E) => void,
  onDone: () => void,
  onError: (e: string) => void,
  opts: AguiOptions = {},
): Promise<void> {
  const { signal } = opts;
  if (signal?.aborted) return;                          // stopped before it was asked for: nothing is sent
  const from = pageNow();
  let said = false;
  const onFrame = (ev: E): void => { said = heard(ev, 'POST', from, said) || said; toPage(ev); };
  const problem = opts.onProblem ?? onError;
  const retries = opts.retries ?? 5;
  const base = opts.backoffMs ?? 250;
  const cap = opts.backoffCapMs ?? 4000;
  let runId: string | null = null;
  let lastId = 0;
  let ended = false;
  let failed: string | null = null;
  let state: Record<string, Json> = {};
  //  G86: the stage frames whose text is still coming, by its message's id
  const held = new Map<string, { frame: Record<string, unknown>; text: string }>();
  const release = (mid: string) => {
    const h = held.get(mid);
    if (!h) return;
    held.delete(mid);
    onFrame({ ...h.frame, content: h.text } as E);
  };
  const releaseAll = () => { [...held.keys()].forEach(release); };
  const aborted = () => !!signal?.aborted;
  //  The page's stop is `signal`; the reads themselves end on `inner`. A stop pressed before RUN_STARTED has named the
  //  run (landing of G21: the stop could not stop a run whose id it did not know yet, so the run went on until the
  //  server's grace for a reader ran out) keeps the read going, unseen by the page, only until RUN_STARTED names the
  //  run; then the stop is asked for and the read ends (at most STOP_WAIT_MS; past that the server's grace stops it).
  const inner = new AbortController();
  let answered = false;
  let agui = false;
  let stopWanted = false;
  const askStop = () => {
    fetch(`/api/v1/agui/runs/${runId}/stop`, { method: 'POST' })
      .catch(silenceIsRight('a stop the server did not take: the run is stopped by the server when no reader comes back'));
    inner.abort();
  };
  const stopRun = () => {
    if (runId) { askStop(); return; }
    if (answered && !agui) { inner.abort(); return; }  // the pages' form: the route ends when its reader leaves
    stopWanted = true;
    setTimeout(() => inner.abort(), STOP_WAIT_MS);
  };
  signal?.addEventListener('abort', stopRun, { once: true });

  const dispatch: Dispatch = (id, data) => {
    if (aborted() && (!stopWanted || runId || !agui)) return;
    if (id !== null) {
      if (id <= lastId) return;                         // dedupe: an event already read is not handed on twice
      lastId = id;
    }
    if (data === '[DONE]') return;
    let parsed: unknown;
    try { parsed = JSON.parse(data); } catch { if (!aborted()) problem(NOT_JSON); return; }
    if (aborted()) {                                    // a stop waiting for the run's name: only RUN_STARTED is read
      const opening = parsed as AguiEvent;
      if (opening && opening.type === 'RUN_STARTED' && typeof opening.runId === 'string') { runId = opening.runId; askStop(); }
      return;
    }
    if (!agui) { onFrame(parsed as E); return; }       // the pages' form: each frame as the route wrote it
    const ev = parsed as AguiEvent;
    if (!ev || typeof ev !== 'object' || typeof ev.type !== 'string' || !KNOWN.has(ev.type)) {
      problem(`${UNKNOWN_EVENT} (${String((ev as { type?: unknown })?.type ?? 'no type')}), so it is shown here, not dropped.`);
      return;
    }
    opts.onEvent?.(ev, id);
    switch (ev.type) {
      case 'RUN_STARTED':
        if (typeof ev.runId === 'string') runId = ev.runId;
        break;
      case 'CUSTOM':
        if (ev.name === 'ws.frame') {
          const mid = textIdOf(ev.value);
          if (mid) held.set(mid, { frame: ev.value as Record<string, unknown>, text: '' });
          else onFrame(ev.value as E);
        } else if (ev.name === 'ws.raw') { if (ev.value !== '[DONE]') problem(NOT_JSON); }
        else if (!(CUSTOM_NAMES as readonly string[]).includes(String(ev.name))) {
          problem(`${UNKNOWN_EVENT} (${String(ev.name)}), so it is shown here, not dropped.`);
        }
        break;
      case 'STATE_SNAPSHOT':
        if (ev.snapshot && typeof ev.snapshot === 'object') state = ev.snapshot as Record<string, Json>;
        break;
      case 'STATE_DELTA':
        try { state = applyDelta(state, ev.delta); } catch (e) { problem(`A state change was refused: ${errorMessage(e)}`); }
        break;
      case 'TEXT_MESSAGE_CONTENT': {
        const text = typeof ev.delta === 'string' ? ev.delta : '';
        const h = held.get(String(ev.messageId));
        if (h) h.text += text;
        else if (text) onFrame({ token: text, content: text, done: false } as unknown as E);
        break;
      }
      case 'TEXT_MESSAGE_END':
        release(String(ev.messageId));
        break;
      case 'RUN_FINISHED':
        releaseAll();
        ended = true;
        break;
      case 'RUN_ERROR':
        releaseAll();
        ended = true;
        failed = typeof ev.message === 'string' ? ev.message : 'the run failed';
        break;
      default:
        break;
    }
  };

  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', [STREAM_HEADER]: STREAM_VALUE },
      body: JSON.stringify(body),
      signal: inner.signal,
    });
    agui = answersAgui(res);
    answered = true;
    if (aborted()) {                                    // stopped before the answer came: read only for the run's id
      if (stopWanted && agui && res.ok && res.body && !runId) {
        await readEvents(res, dispatch, inner.signal)
          .catch(silenceIsRight('a read cut short by the stop itself has nothing left for the page'));
      }
      inner.abort();
      return;
    }
    if (!res.ok) { onError(await refusalOf(res)); return; }
    if (!res.body) { onError(NO_STREAM); return; }
    try { await readEvents(res, dispatch, inner.signal); } catch (e) {
      if (aborted()) return;
      if (!agui) { onError(errorMessage(e)); return; }   // the pages' form: as it always was said
    }
    if (aborted()) return;
    if (!agui) { onDone(); return; }
    // AG-UI: the run is the server's; a read that ended before the run did is resumed from the last id read
    let attempt = 0;
    while (!ended) {
      if (aborted()) return;
      if (!runId || attempt >= retries) { onError(LOST); return; }
      await sleep(Math.min(cap, base * 2 ** attempt), inner.signal);
      attempt += 1;
      if (aborted()) return;
      let again: Response;
      try {
        again = await fetch(`/api/v1/agui/runs/${runId}/events`, {
          method: 'GET', headers: { 'Last-Event-ID': String(lastId) }, signal: inner.signal,
        });
      } catch { if (aborted()) return; continue; }
      if (again.status === 404) { onError(GONE); return; }
      if (!again.ok || !again.body) continue;
      const before = lastId;
      try { await readEvents(again, dispatch, inner.signal); } catch { if (aborted()) return; }
      if (lastId > before) attempt = 0;
    }
    if (aborted()) return;
    if (failed) { onError(failed); return; }
    onDone();
  } catch (e) {
    if (aborted()) return;
    onError(errorMessage(e));
  } finally {
    signal?.removeEventListener('abort', stopRun);
  }
}

/** The run's state as the server holds it, for a page that shows it (read through onEvent's snapshots). */
export function stateOf(events: AguiEvent[]): Record<string, Json> {
  let s: Record<string, Json> = {};
  for (const ev of events) {
    if (ev.type === 'STATE_SNAPSHOT' && ev.snapshot && typeof ev.snapshot === 'object') s = ev.snapshot as Record<string, Json>;
    else if (ev.type === 'STATE_DELTA') s = applyDelta(s, ev.delta);
  }
  return s;
}

/** W3315 - a live feed's handle: close() ends the read (the server's feed ends when its reader leaves). */
export interface AguiFeed { close: () => void }

export interface AguiFeedOptions {
  /** A frame that cannot be read (defaults to nothing shown: a feed's heartbeat is no frame for the page). */
  onProblem?: (said: string) => void;
  /** The server ended the feed (defaults to onError with LOST: a feed is not expected to end). */
  onEnd?: () => void;
}

/** GET `url` as a live AG-UI feed: `onOpen` once the server answers with a stream, each frame to `onFrame`, and a
 *  refusal (refusalOf's sentence), an answer with no stream or a failed read to `onError` as one sentence. Nothing is
 *  resumed: a feed is no run. */
export function aguiFeed<E>(
  url: string,
  onFrame: (ev: E) => void,
  onOpen: () => void,
  onError: (e: string) => void,
  opts: AguiFeedOptions = {},
): AguiFeed {
  const ctl = new AbortController();
  const closed = () => ctl.signal.aborted;
  const problem = opts.onProblem ?? (() => undefined);
  const dispatch: Dispatch = (_id, data) => {
    if (closed() || data === '[DONE]') return;
    let parsed: unknown;
    try { parsed = JSON.parse(data); } catch { problem(NOT_JSON); return; }
    const ev = parsed as AguiEvent;
    if (ev && typeof ev === 'object' && typeof ev.type === 'string' && KNOWN.has(ev.type)) {
      if (ev.type === 'CUSTOM' && ev.name === 'ws.frame') onFrame(ev.value as E);
      else if (ev.type === 'CUSTOM' && !(CUSTOM_NAMES as readonly string[]).includes(String(ev.name))) {
        problem(`${UNKNOWN_EVENT} (${String(ev.name)}), so it is shown here, not dropped.`);
      }
      return;
    }
    onFrame(parsed as E);                               // the pages' form (a server that does not answer AG-UI)
  };
  (async () => {
    try {
      const res = await fetch(url, { method: 'GET', headers: { [STREAM_HEADER]: STREAM_VALUE }, signal: ctl.signal });
      if (closed()) return;
      if (!res.ok) { onError(await refusalOf(res)); return; }
      if (!res.body) { onError(NO_STREAM); return; }
      onOpen();
      await readEvents(res, dispatch, ctl.signal);
      if (!closed()) { if (opts.onEnd) opts.onEnd(); else onError(LOST); }
    } catch (e) {
      if (!closed()) onError(errorMessage(e));
    }
  })();
  return { close: () => ctl.abort() };
}
