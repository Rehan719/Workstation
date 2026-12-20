// §9 — "My Work": the user's history of AI tool/journey outputs.
//
// Storage is now two-tier and honest about which tier is in play:
//   • SIGNED IN  → the server-side per-user workspace (/api/v1/user/workspace). The history follows
//     the USER across devices and browsers; localStorage acts as an offline-capable mirror.
//   • AUTH OFF   → localStorage only, exactly as before (single-user mode, no server profile).
// Round 10 (W352) cleared local history on every identity change to stop a shared browser leaking
// one user's work to the next — the honest minimum. This is the real fix: the workspace lives with
// the user. Nothing here fabricates: a failed sync leaves local data intact and is reported.

export interface OutputRecord {
  id: string;
  kind: 'domain-tool' | 'genesis';
  title: string;
  domain?: string;
  endpoint?: string;
  input?: string;      // a short excerpt of what the user asked
  output: string;      // the result text (capped)
  provenance?: { served_by?: string; is_external?: boolean } | null;
  vsb_id?: string;    // W303 - links a genesis record to its living entity
  // §3A (W337) — refinement HISTORY: `output` is always the latest text; each refine pushes the
  // prior text here, so 'version n+1 persisted' is structural and no draft is ever lost.
  versions?: { output: string; refinedAt: number }[];
  refineCount?: number;
  ts: number;
}

const KEY = 'ws_output_history_v1';
const MAX_ENTRIES = 50;
const MAX_OUTPUT_CHARS = 24_000;
const MAX_INPUT_CHARS = 400;

function read(): OutputRecord[] {
  try {
    const raw = localStorage.getItem(KEY);
    const arr = raw ? JSON.parse(raw) : [];
    return Array.isArray(arr) ? arr : [];
  } catch { return []; }
}

function write(records: OutputRecord[]) {
  try { localStorage.setItem(KEY, JSON.stringify(records.slice(0, MAX_ENTRIES))); } catch { silenceIsRight('the local history of outputs is browser storage is a per-browser convenience that nothing else depends on; a full store keeps the older list')(); }
  // §9 — mirror every local change up to the user's server workspace (no-op when signed out)
  scheduleWorkspacePush();
}

export function listOutputs(): OutputRecord[] {
  return read().sort((a, b) => b.ts - a.ts);
}

//  W1690 - an AI answer is added to My Work only for the sign-in its request was sent under, and only while that sign-in
//  is still held when the answer comes: `asked` is kept by the page as its request starts (signInNow, below). An answer
//  that comes after a change of who is signed in is set aside here, before anything is written, so nothing of it is
//  kept in this browser and nothing is pushed (every write schedules a push); the page says so (ANSWER_SET_ASIDE).
export function saveOutput(rec: Omit<OutputRecord, 'id' | 'ts'> & { id?: string; ts?: number },
                           asked: SignIn): OutputRecord | null {
  if (!stillSignedIn(asked)) return null;
  const record: OutputRecord = {
    id: rec.id ?? `out-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    ts: rec.ts ?? Date.now(),
    kind: rec.kind,
    vsb_id: rec.vsb_id,
    title: rec.title,
    domain: rec.domain,
    endpoint: rec.endpoint,
    input: rec.input ? rec.input.slice(0, MAX_INPUT_CHARS) : undefined,
    output: (rec.output || '').slice(0, MAX_OUTPUT_CHARS),
    provenance: rec.provenance ?? null,
    // W337 — cap version history (latest 5 priors, each output-capped) so quota stays sane
    versions: (rec.versions ?? []).slice(-5).map(v => ({
      output: (v.output || '').slice(0, MAX_OUTPUT_CHARS), refinedAt: v.refinedAt })),
    refineCount: rec.refineCount ?? 0,
  };
  const next = [record, ...read().filter(r => r.id !== record.id)].slice(0, MAX_ENTRIES);
  write(next);
  try { window.dispatchEvent(new CustomEvent('ws:output-history')); } catch { silenceIsRight('an in-page event asking other panels to re-read the local history; the next read shows the same')(); }
  return record;
}

//  A REMOVAL IS A SINGLE DELETE, THE LAST RECORD'S TOO. The push replaces the server's history, and a push of an empty
//  history over a kept one is a clear, which the route refuses without 'clear all' typed back (G14 review 1): so
//  removing the last record was refused and came back on the next load. The id removed now goes with the next push
//  (`removed`), and the route takes an empty history over the one record it names; a history of several is still not
//  emptied in one push without the words. The ids are dropped once a push that carried them is taken.
let _removed: string[] = [];
let _removedSent: string[] = [];
function pendingRemoved(): { removed?: string[] } {
  _removedSent = [..._removed];
  return _removedSent.length ? { removed: _removedSent } : {};
}
export function removeOutput(id: string) {
  if (!_removed.includes(id)) _removed = [..._removed, id];
  write(read().filter(r => r.id !== id));
  try { window.dispatchEvent(new CustomEvent('ws:output-history')); } catch { silenceIsRight('an in-page event asking other panels to re-read the local history; the next read shows the same')(); }
}

export function clearOutputs() {
  write([]);
  try { window.dispatchEvent(new CustomEvent('ws:output-history')); } catch { silenceIsRight('an in-page event asking other panels to re-read the local history; the next read shows the same')(); }
}

// ── Server sync (§9) ─────────────────────────────────────────────────────────────────────────
// Only active when the user is signed in (a bearer token exists). Auth-off keeps the pure-local
// behaviour, so single-user mode is untouched.

import { silenceIsRight } from '../components/ReadFailures';   // W961 (FU-1181)
import { getToken } from './auth';
import { sameSignIn } from './sameSignIn';   // W1691 - the same-sign-in rule, which lib/auth.ts's renewal asks too
import { pageSignInChanged } from './pageSignIn';   // W1750 - the page's sign-in changed in another tab
import { refusalOf } from './agui';   // W1025 - a refused sync by its reason, not its status alone
import { getPrefs, setPrefs, prefsAccountNow, prefsHeldFor, PREFS_FOR_NOBODY } from './userPrefs';   // G58 (FU-2190)

const WORKSPACE_URL = '/api/v1/user/workspace';
let _pushTimer: ReturnType<typeof setTimeout> | null = null;
let _lastSyncError = '';

/** The most recent sync failure, for surfacing honestly in the UI ('' when healthy). */
export function lastSyncError(): string { return _lastSyncError; }

function signedIn(): boolean {
  try { return !!getToken(); } catch { return false; }
}
//  W1169 (P5.11 clause 9) - whether a person is signed in, as every save here reads it
export const isSignedIn = (): boolean => signedIn();

//  W1688 - WHO A READ OR A PUSH WAS FOR. Both go out now and land later: the read's answer after a round trip, the push
//  1.2 s after the write that scheduled it. Who is signed in can change meanwhile (a sign-out and another person's
//  sign-in in this page, or in another tab of this browser, which shares this storage), and setToken and clearToken
//  clear this browser's history and preferences for the next person (lib/auth.ts). So each keeps the token it was asked
//  under and asks again, once its answer is in or its time has come, whether that sign-in is still the one held: the
//  same token, or one issued to the same account (a renewal stores a new token for the same person: lib/auth.ts,
//  exchange).
//  W1691 - the rule itself (sameSignIn, with the reading of the account a token was issued to) is lib/sameSignIn.ts's:
//  it moved there so that lib/auth.ts's renewal and boot probe ask the same rule, which auth.ts could not import from
//  this module, which imports auth.ts, without an import cycle. Here the token held now is read and the rule asked.
function stillSignedInAs(asked: string | null): boolean {
  let now: string | null;
  try { now = getToken(); } catch { return false; }
  return sameSignIn(asked, now);
}
//  W1688 - said (lastSyncError, which My Work shows) when a read's answer came after a change of who is signed in
const SET_ASIDE = 'Who is signed in changed while the saved work was being read, so what the server sent was set aside: '
  + 'nothing of it is shown, kept in this browser or saved to the account signed in now.';

//  W1690 - THE SIGN-IN AN AI ANSWER IS ASKED UNDER. A page that saves an answer to My Work sends its request, waits, and
//  saves what comes back: DomainTool's run and refine, and the Genesis journey's launch, which keeps running after the
//  person leaves the page. Who is signed in can change meanwhile, as it can for the read and the push: the sign-in
//  page's own sign-out does not reload the page, and another tab shares this storage. So the page keeps the sign-in as
//  its request starts (signInNow), shows the answer only if that sign-in is still held when it comes (stillSignedIn:
//  the read's and the push's own rule, stillSignedInAs), and hands it to saveOutput, which keeps nothing once it is not.
export interface SignIn { readonly token: string | null }
export function signInNow(): SignIn {
  try { return Object.freeze({ token: getToken() }); } catch { return Object.freeze({ token: null }); }
}
export function stillSignedIn(asked: SignIn | null | undefined): boolean {
  return !!asked && stillSignedInAs(asked.token);
}
//  W1690 - said beside the button whose answer was set aside (DomainTool's run and Refine, the Genesis launch)
export const ANSWER_SET_ASIDE = 'Who is signed in changed while this answer was on its way, so it was set aside: it is '
  + 'not shown, not kept in My Work and not saved to the account signed in now.';

/** Push the local workspace to the server (debounced). No-op when signed out. */
export function scheduleWorkspacePush(): void {
  if (!signedIn()) return;
  //  W1750 (FU-2031) - nothing is pushed once another tab signed in as someone else, or out: this browser's history
  //  is the last person's, and the token held is the next person's (the fetch wrapper would refuse it too)
  if (pageSignInChanged()) return;
  const askedWith = getToken();   // W1688 - the sign-in this push is for
  if (_pushTimer) clearTimeout(_pushTimer);
  _pushTimer = setTimeout(async () => {
    //  W1688 - sent only while that sign-in is held. The PUT replaces the workspace with what this browser holds when
    //  it goes, and after a change of who is signed in that is the next person's (cleared, or not yet read): it went
    //  under their token, over what the server holds for them, before their own read of it was answered.
    if (!stillSignedInAs(askedWith)) return;
    try {
      //  W1750 - and asked again when its time comes (review 1: below W1688's own gate, which stays as it was)
      if (pageSignInChanged()) return;
      const res = await fetch(WORKSPACE_URL, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ history: read(), prefs: getPrefs(), ...pendingRemoved() }),
      });
      if (res.ok) _removed = _removed.filter(id => !_removedSent.includes(id));
      //  W1025 - the reason: a push over a history the server could read only in part is refused with one (W577)
      _lastSyncError = res.ok ? '' : `Sync refused, and your work is still saved in this browser: ${await refusalOf(res)}`;
    } catch {
      _lastSyncError = 'Sync failed — offline. Your work is still saved in this browser.';
    }
    try { window.dispatchEvent(new CustomEvent('ws:output-history')); } catch { silenceIsRight('an in-page event asking other panels to re-read the local history; the next read shows the same')(); }
  }, 1200);
}

/** Pull the server workspace and adopt it locally. Call at boot and right after a login.
 *  Returns the number of records adopted, or null when signed out / unavailable. */
export async function syncWorkspaceFromServer(): Promise<number | null> {
  if (!signedIn()) return null;
  const askedWith = getToken();   // W1688 - the sign-in this read is asked under
  try {
    const res = await fetch(WORKSPACE_URL);
    if (!res.ok) {
      _lastSyncError = `Could not load your saved work: ${await refusalOf(res)}`;   // W1025
      return null;
    }
    const doc = await res.json();
    //  W1688 - asked again now the answer is in, before anything of it is adopted or pushed. An answer that came after
    //  a change of who is signed in is the last person's workspace: adopted, it was written into the store setToken had
    //  just cleared for the next person, shown in their sidebar, and pushed (every write of the history schedules a
    //  push) into their server workspace under their token. It is set aside, and My Work says so.
    if (!stillSignedInAs(askedWith)) {
      _lastSyncError = SET_ASIDE;
      return null;
    }
    const serverHistory: OutputRecord[] = Array.isArray(doc.history) ? doc.history : [];
    // Union by id, newest first — a record made offline on this device is never dropped.
    const merged = [...serverHistory, ...read()]
      .filter((r, i, arr) => r && r.id && arr.findIndex(x => x.id === r.id) === i)
      .sort((a, b) => (b.ts ?? 0) - (a.ts ?? 0))
      .slice(0, MAX_ENTRIES);
    write(merged);
    if (doc.prefs && typeof doc.prefs === 'object' && Object.keys(doc.prefs).length) {
      //  G58 (FU-2190) - the browser's own edits win over the stored copy only when they are this person's (or were
      //  made while nobody was signed in); what the browser held for SOMEONE ELSE gives way to the newcomer's stored
      //  preferences (on a shared browser, the last person's language, font size and appearance are not kept)
      const now = prefsAccountNow();
      const heldFor = prefsHeldFor();
      const someoneElses = heldFor !== null && heldFor !== now && heldFor !== PREFS_FOR_NOBODY;
      setPrefs(someoneElses ? { ...getPrefs(), ...doc.prefs } : { ...doc.prefs, ...getPrefs() }, now);
    }
    // W577 (FU-298) — a 200 over a store the server could only read IN PART cleared this warning,
    // so a short history looked like the whole of it. It matters doubly here: `serverHistory` comes
    // back short, so the length comparison below fires and PUSHES the local copy back — which before
    // W577's strict write would have overwritten the part the server could not read. The push now
    // refuses server-side, and the person is told why their history looks shorter than they remember.
    _lastSyncError = doc.count_is_incomplete
      ? (doc.count_basis ?? 'Your saved work could not be read in full on the server, so some records '
         + 'may be missing from this list. Nothing in this browser has been lost.')
      : '';
    try { window.dispatchEvent(new CustomEvent('ws:output-history')); } catch { silenceIsRight('an in-page event asking other panels to re-read the local history; the next read shows the same')(); }
    if (merged.length !== serverHistory.length && !doc.count_is_incomplete) scheduleWorkspacePush();   // push what the server lacked
    return merged.length;
  } catch {
    _lastSyncError = 'Could not reach the server — showing the work saved in this browser.';
    return null;
  }
}

/** Clear the server-side copy too (the Settings 'Clear preferences & history' control). */
//  W1797 (G14; P5.14 clause 6): clearing the server's copy cannot be undone, so the route asks for the words typed
//  back ('clear all'); each page that clears asks them through AskPerson and passes what was typed
export const HISTORY_WORDS = 'clear all';
export async function clearWorkspaceEverywhere(confirm: string): Promise<void> {
  clearOutputs();
  if (!signedIn()) return;
  try {
    const res = await fetch(`${WORKSPACE_URL}?confirm=${encodeURIComponent(confirm)}`, { method: 'DELETE' });
    _lastSyncError = res.ok ? '' : `Server copy not cleared: ${await refusalOf(res)}`;   // W1025
  } catch { _lastSyncError = 'Server copy not cleared — offline.'; }
}
