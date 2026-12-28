import React, { useCallback, useEffect, useRef, useState } from 'react';
import { HoldMark } from '../../components/HoldMark';   // G81 - this section names its hold
import { useSearchParams } from 'react-router-dom';
import { Card } from '@workstation/ui';
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { postDownload } from '../../lib/download';
import { AgentCardRead, PeerMoves, StopForm } from './CentreActs';
import { AuthorityRegister } from './AuthorityRegister';
import { MandateWork } from './MandateWork';

// Merged round G41 (W3121 BM-20, P16.23; W3333 AP-34, P17.33; integration I11) - THE ONE CENTRE PAGE: the Command
// Centre (Migration), the Collaboration Centre, the MCP grants tab (MCP-B04's governance panel) and the capability tab
// (OS-02b's panel), one page in the shell with four tabs. Held (H66) for the review accounts.
//
// Merged round G88 (P17.33): the Collaboration tab also offers a person's acts (CentreActs.tsx): a scoped stop with
// the scope typed back (no lift) and an administrator's move of a peer; and two reviewer-safe reads, the Agent Card and
// the capability lifecycle's states and bases (no evidence). Every other word below stays the server's, read-only.
//
// READ-ONLY. Every word, state and basis here is the server's: each step, level and protocol state is three-valued
// (met / not met / not run; verified true / verified false / not assessed; true / false / not run) with the basis the
// server computed. NO PERCENTAGE, PROGRESS BAR OR SINGLE SCORE is drawn (Centre.test.tsx scans for them), and nothing
// is summed into one figure. An imported identifier (a file name as stated, a sheet or column name, a source's own
// label, a peer's label or address) arrives fenced ({untrusted: "\"...\""}) and is drawn only inside its fence, marked
// as imported material; a peer's address is text, never a link, and nothing on this page is fetched from it (S-6).
//
// Merged round G87 (FU-2640, FU-2713, FU-2743, FU-2973; P16.23) - THE REPRESENTATIVE'S ACTS, behind the same hold (H66):
// a MEDIUM step waiting in Change Control decided by the representative with its payload's digest typed back; a
// quarantined upload released on a person's approval; a crosswalk exception decided as a new id; and the bundles: the
// entity's export and exit offered to its owner (exit with the entity's id typed back) and a person's own bundle, each
// with the fixed sentences and every omission's reason shown. A restore is never offered: it is a machine command.
// Every act is a person's, sent from their own signed-in session; the server decides whether they may.
// G180 (FU-3497, FU-3498): the yes to a sensitive record put right, with what it would do; and the authority register's acts
// (AuthorityRegister.tsx).

export type Fenced = { untrusted: string };
/** G180 (FU-3497): what putting a sensitive record right would do, read from the request itself for this mandate's reader. */
export type PutRight = { open: boolean; basis: string; exception_id?: string; ws_id?: string; object_type?: string;
  source?: Fenced; source_id?: Fenced; existing?: { source: Fenced; source_id: Fenced }[]; final?: string; no?: string };
type Fact = { state: string; value: boolean | null; basis: string };
type Step = Fact & { step: string };
type Level = Fact & { level: string };
type Mine = { mandates: { mandate_id: string; entry: { kind: string; word: string }; state: string; versions: number }[];
  entries: { kind: string; word: string }[]; sentence: string; operator_sentence: string };
export type Status = {
  mandate_id: string; entry: { kind: string; word: string };
  mandate: { state: string; versions: { version: number; made_at: string; digest: string }[]; entity: string | null };
  restricted: string | null; steps: Step[]; levels: Level[];
  approvals_waiting: { kind: string; id?: string; action?: string; tier?: string; payload_sha256?: string; yours?: boolean; take_back?: boolean; asked_by_you?: boolean;
    what?: PutRight; until?: string; basis: string }[];
  sources: { items: { item_id: string; name: Fenced; zone: string; verdict: string; size: number;
    charset?: { waiting: number; basis: string };
    objects: { object: Fenced; inspected: string; records: number | null }[] }[]; zones: Record<string, number>; basis: string;
    paused?: Paused[]; paused_basis?: string };
  ledger: { by_disposition: Record<string, number>; ledgers: number; basis: string };
  exceptions: { crosswalk: { exception_id: string; object_type: string; source: Fenced; source_id: Fenced;
    candidates: number; candidate_ids?: string[]; needs_both?: boolean; state: string }[]; staging: number; basis: string;
    join?: { ask: boolean; ids?: boolean; basis: string } };
  authority: { objects?: { object_type: Fenced; system_of_record: string; fence: number }[]; empty?: string;
    functions: { function: Fenced; state: string; object_types: Fenced[] }[];
    cutovers: { function: Fenced; direction: string; at: string }[]; basis: string };
  equivalence: { rows: { function: string; status: string; disposition: string | null; proposals: number }[]; basis: string };
  unread: string[]; sentence: string; operator_sentence: string;
};
/** G99 (FU-3044): a source paused for the representative: its names fenced, why in counts only, since when. */
export type Paused = { paused_id: string; kind: string; source: Fenced; object: Fenced; since: string; basis: string };
type NsState = { namespace: string; name: string; status: string; states: Record<string, Fact> };
type Collab = {
  namespaces: NsState[]; not_spoken: { namespace: string; status: string }[];
  peers: { read: boolean; basis?: string; said?: string; rows?: { id: string; peer_kind: string; label: Fenced;
    protocols: string[]; state: string; endpoint: Fenced | null }[] };
  approvals_waiting?: { count: number; basis: string };
  delegations: { read: boolean; basis?: string; live?: { id: string; protocols: string[]; expires_at: string }[] };
  stops: { read: boolean; basis?: string; said?: string; standing?: { id: string; scope: string; at: string }[] };
  coverage: { read: boolean; basis: string; namespaces?: string[]; counts?: Record<string, number>;
    rows?: { realm: string; domain: string; rule: string; rule_text: string; cells: Record<string, string> }[] };
};
type Panel = { held: boolean; said?: string; rows?: { id: string; lifecycle: string; tools: number; admitted: string }[];
  grants?: { id: string; scope: string; expires_at: string; state: string }[];
  agreements?: { id: string; provider: string; consumer: string; tools: string[]; expires_at: string; state: string }[];
  counts?: Record<string, Record<string, number>> };
type Lifecycle = { leads: { lead_id: string; kind: string; function: string | null; state: string; basis: string }[];
  states: string[]; basis: string };

export const TABS = [
  { id: 'migration', label: 'Migration (Command Centre)' },
  { id: 'collaboration', label: 'Collaboration' },
  { id: 'mcp', label: 'MCP grants' },
  { id: 'capability', label: 'Capability' },
] as const;
type TabId = typeof TABS[number]['id'];

/** An imported identifier, drawn only inside its fence and marked as imported material. */
export function FencedText({ f }: { f: Fenced | null | undefined }) {
  if (!f) return <span className="text-ink-muted">none</span>;
  return (
    <code data-fenced="imported" title="imported material, untrusted: shown as text, never followed"
      className="break-all rounded border border-subtle bg-surface-raised px-1 text-ink-secondary">{f.untrusted}</code>
  );
}

function useRead<T>(url: string | null, tick = 0): { data: T | null; err: string } {
  const [data, setData] = useState<T | null>(null);
  const [err, setErr] = useState('');
  useEffect(() => {
    if (!url) return undefined;
    let live = true;
    setData(null); setErr('');
    apiJson<T>(url).then(d => { if (live) setData(d); }).catch(e => { if (live) setErr(errorMessage(e)); });
    return () => { live = false; };
  }, [url, tick]);
  return { data, err };
}

/** A fact's name, its three-valued word and its basis (the caller's <li> carries the test id). */
function FactText({ name, f }: { name: string; f: Fact }) {
  return (
    <>
      <span className="font-semibold text-ink">{name}</span>: <span className="text-ink-secondary">{f.state}</span>
      <span className="text-ink-muted"> ({f.basis})</span>
    </>
  );
}

/** One act sent by the person at this page; the server's answer (or its refusal) is said in its own words. G180: one act
 *  at a time, so a double press sends once (a press while one is on its way does nothing). */
type Done = string | ((answer: unknown) => string);
/** What follows an act, told what the act's answer said. */
type After = (said: string) => Promise<void> | void;
export function useAct(): { said: string; send: (url: string, body: unknown, done: Done, after?: After) => Promise<void> } {
  const [said, setSaid] = useState('');
  const busy = useRef(false);
  const send = async (url: string, body: unknown, done: Done, after?: After) => {
    if (busy.current) return;
    busy.current = true;
    setSaid('Sending.');
    let words = '';
    try {
      const got = await apiJson<unknown>(url, { method: 'POST', body });
      words = typeof done === 'string' ? done : done(got);
    } catch (e) {
      //  G180 review 2: a connection lost is not a refusal; the act may have been made
      words = e instanceof ApiError ? errorMessage(e)
        : `${errorMessage(e)} Whether it was done is not known: read this page again before you press it again.`;
    }
    setSaid(words);
    try { if (after) await after(words); } finally { busy.current = false; }
  };
  return { said, send };
}

/** FU-2640: a MEDIUM step the representative decides, the payload's digest typed back; and G164 (FU-3454, the Owner's
 *  ruling "Both must agree"): the customer's yes or no to a cutover or an activation, which the Board must confirm too.
 *  G180 (FU-3497): and to a sensitive record put right, with what it would do; no yes to what is not open now. */
const PUT_RIGHT = 'migration.remediate_sensitive';
/** What the act would do, to which record, that it is final, and what a no does (the server's sentences). */
function WhatItDoes({ id, w }: { id?: string; w: PutRight }) {
  return (
    <div data-testid={`centre-what-${id}`} className="pl-3 text-ink-secondary space-y-1">
      <p>What is to be put right: {w.basis}
        {w.source && <> ({w.object_type}) <FencedText f={w.source} /> <FencedText f={w.source_id} /></>}</p>
      {(w.existing || []).length > 0 && <p>The existing record is, in this move, already: {(w.existing || []).map((e, i) => (
        <React.Fragment key={i}>{i > 0 && ', '}<FencedText f={e.source} /> <FencedText f={e.source_id} /></React.Fragment>))}</p>}
      {w.final && <p data-testid={`centre-final-${id}`} className="font-semibold text-ink">Final: {w.final}.</p>}
      {w.no && <p>{w.no}.</p>}
    </div>
  );
}

function DecideStep({ mid, a, after }: { mid: string; a: Status['approvals_waiting'][number]; after: After }) {
  const [typed, setTyped] = useState('');
  const { said, send } = useAct();
  const both = a.tier === 'high';
  const unread = a.action === PUT_RIGHT && !(a.what && a.what.open);
  const url = `/api/v1/migrations/${encodeURIComponent(mid)}/approvals/${encodeURIComponent(a.id || '')}/decide`;
  return (
    <div data-testid={`centre-decide-${a.id}`} className="pl-3 space-y-1">
      {both && <p data-testid={`centre-both-${a.id}`} className="text-ink-secondary">Both must agree: your yes, for the customer,
        and then the Board&apos;s, by another person. Neither is enough alone.</p>}
      {a.action === PUT_RIGHT && <p data-testid={`centre-so-far-${a.id}`} className="text-ink-secondary">So far: {a.asked_by_you ? 'you' : 'somebody else'} asked for it; you have not
        answered; the Board has not answered.</p>}
      {a.what && <WhatItDoes id={a.id} w={a.what} />}
      {a.until && <p className="text-ink-secondary">{a.until}.</p>}
      {unread && <p data-testid={`centre-unread-${a.id}`} className="text-ink-secondary">What it would do cannot be shown, so no yes is offered.</p>}
      <p className="text-ink-muted">Payload digest: <code className="break-all">{a.payload_sha256}</code></p>
      <label className="block text-ink-secondary">Type the digest back to decide
        <input data-testid={`centre-decide-typed-${a.id}`} value={typed} onChange={e => setTyped(e.target.value)}
          className="ml-2 rounded border border-subtle bg-surface px-1 text-ink" /></label>
      {(['approved', 'rejected'] as const).map(d => (
        <button key={d} type="button" disabled={typed !== a.payload_sha256 || (d === 'approved' && unread)} data-testid={`centre-decide-${d}-${a.id}`}
          className="mr-2 rounded border border-subtle px-2 text-ink disabled:text-ink-muted"
          onClick={() => send(url, { decision: d, payload_sha256: typed }, both && d === 'approved'
            ? `Your yes is recorded. Nothing is done until the Board, another person, confirms it too. Its approval id is ${a.id}.`
            : `Recorded in Change Control: ${d}.`, after)}>
          {d === 'approved' ? 'Approve' : 'Reject'}</button>))}
      {said && <p role="status" data-testid={`centre-decide-said-${a.id}`} className="text-ink-secondary">{said}</p>}
    </div>
  );
}

/** G180 review 2: a join both agreed to, carried out from here by the representative (or left: it lapses unused). */
function CarryOut({ mid, a, after }: { mid: string; a: Status['approvals_waiting'][number]; after: After }) {
  const { said, send } = useAct();
  const w = a.what;
  if (!w || !w.open || !w.ws_id) return null;
  return (
    <div className="pl-3 space-y-1">
      <button type="button" data-testid={`centre-carry-${a.id}`} className="rounded border border-subtle px-2 text-ink"
        onClick={() => send(`/api/v1/migrations/${encodeURIComponent(mid)}/crosswalk/decide`,
          { exception_id: w.exception_id, ws_id: w.ws_id, approval_id: a.id }, 'Joined to the existing record.', after)}>
        Join them now: this cannot be undone here</button>
      {said && <p role="status" data-testid={`centre-carry-said-${a.id}`} className="text-ink-secondary">{said}</p>}
    </div>
  );
}

/** G194 (FU-3581): the representative's own yes taken back, while the act is not made. One question first; the server's words after. */
function TakeBack({ mid, a, after }: { mid: string; a: Status['approvals_waiting'][number]; after: After }) {
  const [asking, setAsking] = useState(false);
  const { said, send } = useAct();
  const button = 'mr-2 rounded border border-subtle px-2 text-ink';
  return (
    <div className="pl-3 space-y-1">
      {!asking ? <button type="button" data-testid={`centre-back-${a.id}`} className={button} onClick={() => setAsking(true)}>Take my yes back</button>
        : <div role="group" aria-label={`Take your yes to ${a.id} back?`} className="space-y-1">
          <p className="text-ink">Take your yes back? This request then ends for both of you. Nothing is carried out. If it is wanted later, a new request is made.</p>
          <button type="button" autoFocus data-testid={`centre-back-no-${a.id}`} className={button} onClick={() => setAsking(false)}>Leave my yes as it is</button>
          <button type="button" data-testid={`centre-back-yes-${a.id}`} className={button}
            onClick={() => send(`/api/v1/migrations/${encodeURIComponent(mid)}/approvals/${encodeURIComponent(a.id || '')}/take-back`,
              { payload_sha256: a.payload_sha256 }, got => (got as { taken_back: { said: string } }).taken_back.said, after)}>Yes, take it back</button>
        </div>}
      {said && <p role="status" data-testid={`centre-back-said-${a.id}`} className="text-ink-secondary">{said}</p>}
    </div>
  );
}

/** FU-2713: a quarantined upload released on a person's approval (its Change Control id). */
function Release({ mid, item }: { mid: string; item: string }) {
  const [aid, setAid] = useState('');
  const { said, send } = useAct();
  return (
    <span data-testid={`centre-release-${item}`} className="pl-2">
      <input aria-label="the release's approval id" value={aid} onChange={e => setAid(e.target.value)}
        className="rounded border border-subtle bg-surface px-1 text-ink" />
      <button type="button" disabled={!aid} className="ml-1 rounded border border-subtle px-2 text-ink disabled:text-ink-muted"
        onClick={() => send(`/api/v1/migrations/${encodeURIComponent(mid)}/release`, { item_id: item, approval_id: aid },
          'Released to the raw zone.')}>Release</button>
      {said && <span data-testid={`centre-release-said-${item}`} className="ml-2 text-ink-secondary">{said}</span>}
    </span>
  );
}

/** FU-2713: a crosswalk exception decided by a person as a new id; G180 (FU-3497): or joined to an existing record by its
 *  id, a person's record only on an approval both agreed to (the server decides, and says why not). Review 1 of G180: the
 *  server says who asks for that approval on this platform now, or that nobody could confirm it and what can be done; it is
 *  asked for here where the representative asks, and the ids to give an administrator are shown only where one files it. */
function DecideException({ mid, x, person, candidates, joinable, join, after }: { mid: string; x: string; person: boolean; candidates: string[];
  joinable: boolean; join?: { ask: boolean; ids?: boolean; basis: string }; after: After }) {
  const { said, send } = useAct();
  const [ws, setWs] = useState('');
  const [aid, setAid] = useState('');
  const [sure, setSure] = useState(false);
  const yes = useRef<HTMLButtonElement>(null);
  const first = useRef<HTMLButtonElement>(null);
  const url = `/api/v1/migrations/${encodeURIComponent(mid)}/crosswalk/decide`;
  const field = 'mr-1 w-full max-w-xs rounded border border-subtle bg-surface px-1 text-ink';
  useEffect(() => { if (sure) yes.current?.focus(); }, [sure]);
  return (
    <span className="pl-2">
      {joinable && (
        <span data-testid={`centre-exception-join-${x}`} className="block">Join it to an existing record: a person's record needs
          an approval that you say yes to and that the Board, another person, confirms.
          {person && join && <span data-testid={`centre-exception-way-${x}`} className="block">{join.basis}.</span>}
          {person && (!join || join.ids) && <span data-testid={`centre-exception-ask-${x}`} className="block">To have one filed, give an administrator these three ids; they enter them
            on the Change Control page, under "Ask for a person's record to be joined": the mandate <code className="break-all">{mid}</code>, the
            exception <code className="break-all">{x}</code>, and the existing record's id
            {candidates.length > 0 && <>, one of: {candidates.map((c, i) => <React.Fragment key={c}>{i > 0 && ', '}<code className="break-all">{c}</code></React.Fragment>)}</>}.</span>}
          {candidates.length > 0
            ? <select aria-label={`the existing record's id for ${x}`} value={ws} onChange={e => setWs(e.target.value)} className={field}>
              <option value="">choose the existing record</option>{candidates.map(c => <option key={c} value={c}>{c}</option>)}</select>
            : <input aria-label={`the existing record's id for ${x}`} value={ws} onChange={e => setWs(e.target.value)}
              placeholder="existing record's id" className={field} />}
          {person && join?.ask && <button type="button" disabled={!ws.trim()} data-testid={`centre-exception-ask-send-${x}`}
            className="mr-1 rounded border border-subtle px-2 text-ink disabled:text-ink-muted"
            onClick={() => send(`/api/v1/migrations/${encodeURIComponent(mid)}/approvals`, { exception_id: x, ws_id: ws.trim() },
              r => { const cca = (r as { request?: { cca_id?: string } } | null)?.request?.cca_id;
                return `Asked: the request ${cca ? `${cca} ` : ''}waits for your yes above, and then for the Board. Nothing is decided by asking.`; }, after)}>
            Ask for this join</button>}
          <input aria-label={`the join's approval id for ${x}`} value={aid} onChange={e => setAid(e.target.value)}
            placeholder="approval id" className={field} />
          <button type="button" disabled={!ws.trim()} className="rounded border border-subtle px-2 text-ink disabled:text-ink-muted"
            onClick={() => send(url,
              { exception_id: x, ws_id: ws.trim(), ...(aid.trim() ? { approval_id: aid.trim() } : {}) }, 'Joined to the existing record.', after)}>
            Join</button> A join cannot be undone here.
        </span>)}
      {!sure && <button ref={first} type="button" data-testid={`centre-exception-new-${x}`} className="rounded border border-subtle px-2 text-ink"
        onClick={() => setSure(true)}>Decide as a new id</button>}
      {/* G180 review 2: one wrong click settled the exception for good, and ended a join waiting for its two agreements */}
      {sure && <span data-testid={`centre-exception-sure-${x}`} className="block">It becomes a record of its own. This cannot be undone here, and any
        join of it that waits for an agreement ends.
        <button ref={yes} type="button" data-testid={`centre-exception-new-yes-${x}`} className="mx-1 rounded border border-subtle px-2 text-ink"
          onClick={() => send(url, { exception_id: x, ws_id: null }, 'Decided: a new id.', after)}>Yes, a new id</button>
        <button type="button" data-testid={`centre-exception-new-no-${x}`} className="rounded border border-subtle px-2 text-ink"
          onClick={() => { setSure(false); window.setTimeout(() => first.current?.focus(), 0); }}>No, leave it open</button></span>}
      {said && <span role="status" data-testid={`centre-exception-said-${x}`} className="ml-2 text-ink-secondary">{said}</span>}
    </span>
  );
}

/** G99 (FU-3040): the representative asks for the approval of one of their own steps, or of a held upload's release.
 *  A request only: the kind, the arguments and the digest are the server's, and nothing is decided by it. */
/** G164 (FU-3454): or for the cutover of one function, or its return. */
type AskedOf = { step_id: string } | { item_id: string } | { function: string; direction: 'forward' | 'revert' };
const askedId = (of: AskedOf) => ('step_id' in of ? of.step_id : 'item_id' in of ? of.item_id : `${of.direction}-${of.function}`);
/** The cutover a function's state allows asking for, if any. */
export const cutoverOf = (state: string): 'forward' | 'revert' | null =>
  (state === 'parallel' || state === 'authorised' ? 'forward' : ['transferred', 'stabilised', 'accepted'].includes(state) ? 'revert' : null);
export function AskApproval({ mid, of }: { mid: string; of: AskedOf }) {
  const id = askedId(of);
  const { said, send } = useAct();
  return (
    <span className="pl-2">
      <button type="button" data-testid={`centre-ask-${id}`} className="rounded border border-subtle px-2 text-ink"
        onClick={() => send(`/api/v1/migrations/${encodeURIComponent(mid)}/approvals`, of,
          r => { const cca = (r as { request?: { cca_id?: string } } | null)?.request?.cca_id;
            return `Asked: the request ${cca ? `${cca} ` : ''}waits in Change Control; nothing is decided by asking.`; })}>
        {!('direction' in of) ? 'Ask for approval' : of.direction === 'forward' ? 'Ask for its cutover' : 'Ask for its return to the source'}</button>
      {said && <span data-testid={`centre-ask-said-${id}`} className="ml-2 text-ink-secondary">{said}</span>}
    </span>
  );
}

/** G99 (FU-3041): the charset of an upload whose text was read under a guess, stated by a person. */
export function StateCharset({ mid, item, basis }: { mid: string; item: string; basis: string }) {
  const [charset, setCharset] = useState('');
  const { said, send } = useAct();
  return (
    <span data-testid={`centre-charset-${item}`} className="block pl-3 text-ink-secondary">{basis}
      <input aria-label={`the charset of ${item}`} value={charset} onChange={e => setCharset(e.target.value)}
        placeholder="iso-8859-1" className="ml-2 rounded border border-subtle bg-surface px-1 text-ink" />
      <button type="button" disabled={!charset.trim()} className="ml-1 rounded border border-subtle px-2 text-ink disabled:text-ink-muted"
        onClick={() => send(`/api/v1/migrations/${encodeURIComponent(mid)}/files/charset`, { item_id: item, charset: charset.trim() },
          'Read again under the charset you stated; its records wait in raw for the spec.')}>State the charset</button>
      {said && <span data-testid={`centre-charset-said-${item}`} className="ml-2">{said}</span>}
    </span>
  );
}

/** G99 (FU-3044): one paused source and its resume, the reason typed. */
export function PausedSource({ mid, p }: { mid: string; p: Paused }) {
  const [reason, setReason] = useState('');
  const { said, send } = useAct();
  return (
    <li data-testid={`centre-paused-${p.paused_id}`} className="text-ink-secondary">
      Paused ({p.kind}) <FencedText f={p.source} /> <FencedText f={p.object} />: {p.basis}, since {p.since}
      <label className="block pl-3">Why it may go on
        <input value={reason} onChange={e => setReason(e.target.value)}
          className="ml-2 rounded border border-subtle bg-surface px-1 text-ink" /></label>
      <button type="button" disabled={!reason.trim()} className="ml-3 rounded border border-subtle px-2 text-ink disabled:text-ink-muted"
        onClick={() => send(`/api/v1/migrations/${encodeURIComponent(mid)}/sources/resume`, { paused_id: p.paused_id, reason: reason.trim() },
          'Resumed; its checkpoint is kept.')}>Resume this source</button>
      {said && <span data-testid={`centre-paused-said-${p.paused_id}`} className="ml-2">{said}</span>}
    </li>
  );
}

type Terms = { statement: string; omissions: string[]; exit: string; restore: string };
type Omitted = { rows: { path: string; why: string; count: number }[]; more: number };
type Made = { id: string; statement: string; omitted: Omitted | null; state: string | null };

/** FU-2743: a bundle made and handed to the person who asked: the file, then the statement and every omission. */
async function takeBundle(url: string): Promise<Made> {
  const h = await postDownload(url, 'bundle.zip');
  return { id: h.get('x-bundle-id') || 'bundle', statement: h.get('x-bundle-statement') || '',
    omitted: omittedOf(h.get('x-bundle-omitted')), state: h.get('x-entity-state') };
}

/** The omissions the answer listed, or null when they could not be read (the page says so: the manifest holds them). */
function omittedOf(raw: string | null): Omitted | null {
  try {
    const o = JSON.parse(raw || '') as Omitted;
    return o && Array.isArray(o.rows) ? o : null;
  } catch (e) {
    return null;
  }
}

function Bundles({ entity }: { entity: string | null }) {
  const { data: t, err } = useRead<Terms>('/api/v1/migrations/bundles/terms');
  const [typed, setTyped] = useState('');
  const [said, setSaid] = useState('');
  const [made, setMade] = useState<Made | null>(null);
  const take = async (url: string) => {
    setSaid('Making the bundle.'); setMade(null);
    try { setMade(await takeBundle(url)); setSaid(''); } catch (e) { setSaid(errorMessage(e)); }
  };
  if (err) return <p data-testid="centre-bundles-unread" className="text-xs text-ink-muted">{err}</p>;
  if (!t) return null;
  return (
    <section data-testid="centre-bundles" className="space-y-1 text-xs">
      <h4 className="font-semibold text-ink-muted">Bundles: export, exit and your own</h4>
      <p className="text-ink-secondary">{t.statement}</p>
      <ul className="text-ink-muted">{t.omissions.map(o => <li key={o}>Never exported: {o}</li>)}</ul>
      <button type="button" data-testid="centre-bundle-me" className="mr-2 rounded border border-subtle px-2 text-ink"
        onClick={() => take('/api/v1/migrations/bundles/me')}>My own bundle</button>
      {entity && <>
        <button type="button" data-testid="centre-bundle-entity" className="mr-2 rounded border border-subtle px-2 text-ink"
          onClick={() => take(`/api/v1/migrations/bundles/entity/${encodeURIComponent(entity)}`)}>The business's bundle</button>
        <p className="text-ink-secondary">Exit: {t.exit}</p>
        <label className="block text-ink-secondary">Type the business's id ({entity}) to leave
          <input data-testid="centre-exit-typed" value={typed} onChange={e => setTyped(e.target.value)}
            className="ml-2 rounded border border-subtle bg-surface px-1 text-ink" /></label>
        <button type="button" data-testid="centre-exit" disabled={typed !== entity}
          className="rounded border border-subtle px-2 text-ink disabled:text-ink-muted"
          onClick={() => take(`/api/v1/migrations/bundles/entity/${encodeURIComponent(entity)}/exit`)}>Exit with the bundle</button>
      </>}
      <p data-testid="centre-restore" className="text-ink-muted">{t.restore}</p>
      {said && <p data-testid="centre-bundle-said" className="text-ink-secondary">{said}</p>}
      {made && (
        <div data-testid="centre-bundle-made" className="text-ink-secondary">
          <p>Bundle {made.id}: {made.statement}{made.state ? `; the business is now ${made.state}` : ''}</p>
          {made.omitted ? (
            <ul>{made.omitted.rows.map((o, i) => <li key={i}>Left out: <FencedText f={{ untrusted: JSON.stringify(o.path) }} /> ({o.count}): {o.why}</li>)}
              {made.omitted.more > 0 && <li>and {made.omitted.more} more, listed in the bundle's manifest</li>}</ul>
          ) : <p>The omissions could not be read from the answer; the bundle's manifest lists each with its reason.</p>}
        </div>
      )}
    </section>
  );
}

function MandateStatus({ id }: { id: string }) {
  const url = `/api/v1/migrations/${encodeURIComponent(id)}/centre`;
  const { data, err } = useRead<Status>(url);
  //  G180 (FU-3498): read again after an act without taking the page (and the person's place in it) away
  const [again, setAgain] = useState<Status | null>(null);
  const [stale, setStale] = useState('');
  const refresh = useCallback(async (): Promise<Status | null> => {
    //  G180 review 2: a read that fails kept quiet, and put back the page as it was first read; what is shown stays, and says so
    try { const now = await apiJson<Status>(url); setAgain(now); setStale(''); return now; }
    catch (e) { setStale(`This page could not be read again, so what it shows may be out of date (${errorMessage(e)}). Read it again before you act.`); return null; }
  }, [url]);
  //  what the last act's answer said, kept where its own row is gone once the page is read again
  const [last, setLast] = useState<{ part: 'approvals' | 'exceptions'; said: string } | null>(null);
  const line = useRef<HTMLParagraphElement>(null);
  useEffect(() => { if (last) line.current?.focus(); }, [last]);
  const after = (part: 'approvals' | 'exceptions', id = '', kind = '') => async (said: string) => {
    const now = await refresh();
    const there = !now || (part === 'approvals' ? now.approvals_waiting.some(a => a.id === id && a.kind === kind)
      : now.exceptions.crosswalk.some(x => x.exception_id === id && x.state === 'open'));
    setLast(there ? null : { part, said });
  };
  //  read again by the person: what the last act was told is old now, and a request that waited and is gone is said, not dropped
  const [gone, setGone] = useState<string[]>([]);
  const readAgain = async () => {
    const waited = (again && again.mandate_id === id ? again : data)?.approvals_waiting.filter(a => a.kind === 'half' || a.kind === 'agreed') || [];
    const now = await refresh();
    if (!now) return;
    setLast(null);
    setGone(waited.map(a => a.id || '').filter(x => x && !now.approvals_waiting.some(a => a.id === x)));
  };
  const told = (part: 'approvals' | 'exceptions') => (last && last.part === part
    ? <p ref={line} tabIndex={-1} role="status" data-testid={`centre-${part}-said`} className="text-xs text-ink">{last.said}</p> : null);
  const s = again && again.mandate_id === id ? again : data;
  if (err) return <p data-testid="centre-status-unread" className="text-xs text-ink-muted">{err}</p>;
  if (!s) return <p className="text-xs text-ink-muted">Reading the mandate.</p>;
  return (
    <div data-testid="centre-status" className="space-y-4">
      <HoldMark id="H66" />
      <p><button type="button" data-testid="centre-read-again" className="rounded border border-subtle px-2 text-xs text-ink" onClick={() => { void readAgain(); }}>
        Read this page again</button></p>
      {gone.length > 0 && <p role="status" data-testid="centre-gone" className="text-xs text-ink break-words">No longer waiting: {gone.join(', ')}. The Board
        said no to it, it lapsed, you took your yes back, or it was carried out in another window. A record still open below was not changed; a new request can be made.</p>}
      {stale && <p role="alert" data-testid="centre-stale" className="text-xs text-ink">{stale}</p>}
      <p className="text-xs text-ink-secondary">Mandate {s.mandate_id}: {s.entry.word}; {s.mandate.state};
        {' '}{s.mandate.versions.length} version(s){s.mandate.entity ? `; entity ${s.mandate.entity}` : ''}</p>
      {s.restricted && <p data-testid="centre-restricted" className="text-xs text-ink-secondary">{s.restricted}</p>}
      <section><h4 className="text-xs font-semibold text-ink-muted">The ten steps</h4>
        <ol className="space-y-0.5">{s.steps.map(x => <li key={x.step} data-testid={`centre-step-${x.step}`} className="text-xs"><FactText name={x.step} f={x} /></li>)}</ol>
      </section>
      <section><h4 className="text-xs font-semibold text-ink-muted">The five levels, each verified separately</h4>
        <ul className="space-y-0.5">{s.levels.map(x => <li key={x.level} data-testid="centre-level" className="text-xs"><FactText name={x.level} f={x} /></li>)}</ul>
      </section>
      <section data-testid="centre-approvals"><h4 className="text-xs font-semibold text-ink-muted">Approvals waiting ({s.approvals_waiting.length})</h4>
        <ul className="text-xs text-ink-secondary">{s.approvals_waiting.map((a, i) => <li key={`${a.kind}/${a.id || i}`}>{a.basis}
          {a.kind === 'change' && (a.yours ?? a.tier === 'medium') && a.id && <DecideStep mid={s.mandate_id} a={a} after={after('approvals', a.id, a.kind)} />}
          {(a.kind === 'half' || a.kind === 'agreed') && a.what && <WhatItDoes id={a.id} w={a.what} />}
          {a.kind === 'agreed' && <CarryOut mid={s.mandate_id} a={a} after={after('approvals', a.id, a.kind)} />}
          {a.take_back && <TakeBack mid={s.mandate_id} a={a} after={after('approvals', a.id, a.kind)} />}
          {a.kind === 'step' && a.id && <AskApproval mid={s.mandate_id} of={{ step_id: a.id }} />}</li>)}</ul>
        {told('approvals')}
      </section>
      <section data-testid="centre-sources"><h4 className="text-xs font-semibold text-ink-muted">Sources</h4>
        <ul className="text-xs space-y-1">{s.sources.items.map(it => (
          <li key={it.item_id} className="text-ink-secondary">{it.item_id} <FencedText f={it.name} />: {it.zone}, {it.verdict}
            {it.zone === 'quarantine' && it.verdict !== 'refused' && <><AskApproval mid={s.mandate_id} of={{ item_id: it.item_id }} />
              <Release mid={s.mandate_id} item={it.item_id} /></>}
            {it.charset && <StateCharset mid={s.mandate_id} item={it.item_id} basis={it.charset.basis} />}
            <ul className="pl-3">{it.objects.map((o, i) => <li key={i}><FencedText f={o.object} />: {o.inspected}
              {o.records != null ? `, ${o.records} record(s)` : ''}</li>)}</ul></li>))}</ul>
        <p className="text-xs text-ink-muted">{s.sources.basis}</p>
        {(s.sources.paused || []).length > 0 && <ul data-testid="centre-paused" className="text-xs space-y-1">
          {(s.sources.paused || []).map(p => <PausedSource key={p.paused_id} mid={s.mandate_id} p={p} />)}</ul>}
        {s.sources.paused_basis && <p className="text-xs text-ink-muted">{s.sources.paused_basis}</p>}
      </section>
      <section data-testid="centre-ledger"><h4 className="text-xs font-semibold text-ink-muted">The ledger by disposition</h4>
        <ul className="text-xs text-ink-secondary">{Object.entries(s.ledger.by_disposition).map(([d, n]) => <li key={d}>{d}: {n}</li>)}</ul>
        <p className="text-xs text-ink-muted">{s.ledger.basis}</p>
      </section>
      <section data-testid="centre-exceptions"><h4 className="text-xs font-semibold text-ink-muted">Exceptions</h4>
        <ul className="text-xs text-ink-secondary">{s.exceptions.crosswalk.map(x => (
          <li key={x.exception_id}>{x.exception_id} ({x.object_type}) <FencedText f={x.source} /> <FencedText f={x.source_id} />:
            {' '}{x.candidates} candidate(s), {x.state}{x.state === 'open' && <DecideException mid={s.mandate_id} x={x.exception_id} person={x.needs_both ?? x.object_type === 'person'}
              candidates={x.candidate_ids || []} joinable={x.candidates > 0} join={s.exceptions.join} after={after('exceptions', x.exception_id)} />}</li>))}
          <li>staging: {s.exceptions.staging}</li></ul>
        {told('exceptions')}
        <p className="text-xs text-ink-muted">{s.exceptions.basis}</p>
      </section>
      <AuthorityRegister mid={s.mandate_id} a={s.authority} refresh={refresh} />
      <section data-testid="centre-equivalence"><h4 className="text-xs font-semibold text-ink-muted">The equivalence matrix</h4>
        <ul className="text-xs text-ink-secondary">{s.equivalence.rows.map(r => (
          <li key={r.function}>{r.function}: {r.status}{r.disposition ? ` (${r.disposition})` : ''}, {r.proposals} proposal(s)</li>))}</ul>
        <p className="text-xs text-ink-muted">{s.equivalence.basis}</p>
      </section>
      <MandateWork mid={s.mandate_id} />
      <Bundles entity={s.mandate.entity} />
      {s.unread.length > 0 && <ul data-testid="centre-unread" className="text-xs text-ink-muted">{s.unread.map(u => <li key={u}>{u}</li>)}</ul>}
      <p data-testid="centre-sentence" className="text-xs text-ink-muted">{s.sentence}</p>
      <p data-testid="centre-operator" className="text-xs text-ink-muted">{s.operator_sentence}</p>
    </div>
  );
}

function MigrationTab() {
  const { data, err } = useRead<Mine>('/api/v1/migrations/centre');
  //  G180 review 2: the open mandate stands in the address, so a reload, a phone turned on its side or a browser zoomed to
  //  200% (each draws the page anew) comes back to it; an address naming a mandate that is not this person's opens nothing
  const [params, setParams] = useSearchParams();
  const asked = params.get('mandate');
  const chosen = data?.mandates.some(m => m.mandate_id === asked) ? asked : null;
  const setChosen = (id: string) => setParams(p => { p.set('mandate', id); return p; }, { replace: true });
  return (
    <div className="space-y-3">
      {err && <p data-testid="centre-mine-unread" className="text-xs text-ink-muted">{err}</p>}
      {data && (
        <>
          <p className="text-xs text-ink-secondary">Entry: {data.entries.map(e => e.word).join(' or ')}.</p>
          {data.mandates.length === 0
            ? <><p data-testid="centre-none" className="text-xs text-ink-muted">No mandate names you as its representative.</p>
              <Bundles entity={null} /></>
            : <ul data-testid="centre-mandates" className="text-xs space-y-1">{data.mandates.map(m => (
              <li key={m.mandate_id}><button type="button" className="underline text-ink" onClick={() => setChosen(m.mandate_id)}>
                {m.mandate_id}</button> <span className="text-ink-muted">{m.entry.word}; {m.state}</span></li>))}</ul>}
          {chosen && <MandateStatus id={chosen} />}
          {!chosen && <p data-testid="centre-operator" className="text-xs text-ink-muted">{data.operator_sentence}</p>}
        </>
      )}
    </div>
  );
}

const STATE_ORDER = ['built', 'connected', 'enabled', 'native', 'live', 'verified', 'authorised', 'operational'];

function CollaborationTab() {
  const [tick, setTick] = useState(0);
  const { data: c, err } = useRead<Collab>('/api/v1/interop/centre', tick);
  if (err) return <p data-testid="centre-collab-unread" className="text-xs text-ink-muted">{err}</p>;
  if (!c) return <p className="text-xs text-ink-muted">Reading the protocol states.</p>;
  return (
    <div data-testid="centre-collab" className="space-y-4">
      {c.namespaces.map(n => (
        <section key={n.namespace} data-testid={`centre-ns-${n.namespace}`}>
          <h4 className="text-xs font-semibold text-ink">{n.namespace} ({n.name}): {n.status}</h4>
          <ul className="space-y-0.5">{STATE_ORDER.filter(k => n.states[k]).map(k =>
            <li key={k} data-testid={`centre-ns-${n.namespace}-${k}`} className="text-xs"><FactText name={k} f={n.states[k]} /></li>)}</ul>
        </section>
      ))}
      <section data-testid="centre-peers"><h4 className="text-xs font-semibold text-ink-muted">Peers</h4>
        {c.peers.read ? (
          <>
            <ul className="text-xs text-ink-secondary">{(c.peers.rows || []).map(p => (
              <li key={p.id}>{p.id} <FencedText f={p.label} />: {p.protocols.join(', ')}; {p.state}
                {p.endpoint && <> at <FencedText f={p.endpoint} /></>}</li>))}
              {(c.peers.rows || []).length === 0 && <li>No peer is listed.</li>}</ul>
            <p className="text-xs text-ink-muted">{c.peers.said}</p>
          </>
        ) : <p className="text-xs text-ink-muted">{c.peers.basis}</p>}
      </section>
      {c.approvals_waiting && <p data-testid="centre-collab-approvals" className="text-xs text-ink-secondary">
        Approvals waiting: {c.approvals_waiting.count} ({c.approvals_waiting.basis})</p>}
      <section data-testid="centre-delegations"><h4 className="text-xs font-semibold text-ink-muted">Delegations live</h4>
        {c.delegations.read
          ? <ul className="text-xs text-ink-secondary">{(c.delegations.live || []).map(d => <li key={d.id}>{d.id}: {d.protocols.join(', ')} until {d.expires_at}</li>)}
            {(c.delegations.live || []).length === 0 && <li>None live.</li>}</ul>
          : <p className="text-xs text-ink-muted">{c.delegations.basis}</p>}
      </section>
      <section data-testid="centre-stops"><h4 className="text-xs font-semibold text-ink-muted">Stops standing</h4>
        {c.stops.read
          ? <><ul className="text-xs text-ink-secondary">{(c.stops.standing || []).map(s => <li key={s.id}>{s.id}: {s.scope} since {s.at}</li>)}
              {(c.stops.standing || []).length === 0 && <li>None standing.</li>}</ul>
            <p className="text-xs text-ink-muted">{c.stops.said}</p></>
          : <p className="text-xs text-ink-muted">{c.stops.basis}</p>}
      </section>
      <StopForm onDone={() => setTick(t => t + 1)} />
      <PeerMoves peerIds={c.peers.read ? (c.peers.rows || []).map(p => p.id) : []} onDone={() => setTick(t => t + 1)} />
      <AgentCardRead />
      <section data-testid="centre-coverage"><h4 className="text-xs font-semibold text-ink-muted">The coverage matrix</h4>
        {c.coverage.read && c.coverage.rows ? (
          <div className="overflow-x-auto">
            <table className="text-xs text-ink-secondary">
              <thead><tr><th className="text-left pr-2">realm</th><th className="text-left pr-2">domain</th>
                {(c.coverage.namespaces || []).map(n => <th key={n} className="text-left pr-2">{n}</th>)}<th className="text-left">rule</th></tr></thead>
              <tbody>{c.coverage.rows.map(r => (
                <tr key={r.realm + r.domain}><td className="pr-2">{r.realm}</td><td className="pr-2">{r.domain}</td>
                  {(c.coverage.namespaces || []).map(n => <td key={n} className="pr-2">{r.cells[n]}</td>)}
                  <td title={r.rule_text}>{r.rule}</td></tr>))}</tbody>
            </table>
          </div>
        ) : null}
        <p className="text-xs text-ink-muted">{c.coverage.basis}</p>
      </section>
    </div>
  );
}

function McpTab() {
  const { data: p, err } = useRead<Panel>('/api/v1/interop/centre/mcp');
  if (err) return <p data-testid="centre-mcp-unread" className="text-xs text-ink-muted">{err}</p>;
  if (!p) return <p className="text-xs text-ink-muted">Reading the MCP governance panel.</p>;
  if (p.held) return <p data-testid="centre-mcp-held" className="text-xs text-ink-muted">{p.said}</p>;
  return (
    <div data-testid="centre-mcp" className="space-y-3 text-xs text-ink-secondary">
      <HoldMark id="H68" />
      <section><h4 className="font-semibold text-ink-muted">Servers</h4>
        <ul>{(p.rows || []).map(r => <li key={r.id}>{r.id}: {r.lifecycle}, {r.tools} tool(s), {r.admitted}</li>)}</ul></section>
      <section><h4 className="font-semibold text-ink-muted">Grants</h4>
        <ul>{(p.grants || []).map(g => <li key={g.id}>{g.id}: {g.scope}, until {g.expires_at}, {g.state}</li>)}
          {(p.grants || []).length === 0 && <li>None.</li>}</ul></section>
      <section><h4 className="font-semibold text-ink-muted">Agreements</h4>
        <ul>{(p.agreements || []).map(a => <li key={a.id}>{a.id}: {a.provider} to {a.consumer} ({a.tools.join(', ')}), {a.state}</li>)}
          {(p.agreements || []).length === 0 && <li>None.</li>}</ul></section>
    </div>
  );
}

function CapabilityTab() {
  //  G88 (FU-2974): the reviewers' read of the lifecycle (states and bases, no evidence), not the administrator's route
  const { data: l, err } = useRead<Lifecycle>('/api/v1/interop/centre/lifecycle');
  if (err) return <p data-testid="centre-capability-unread" className="text-xs text-ink-muted">{err}</p>;
  if (!l) return <p className="text-xs text-ink-muted">Reading the capability register.</p>;
  const by: Record<string, number> = {};
  for (const r of l.leads) by[r.state] = (by[r.state] || 0) + 1;
  return (
    <div data-testid="centre-capability" className="space-y-3 text-xs text-ink-secondary">
      <ul data-testid="centre-capability-counts">{l.states.map(s => <li key={s}>{s}: {by[s] || 0}</li>)}</ul>
      <ul>{l.leads.map(r => <li key={r.lead_id}>{r.lead_id} ({r.kind}): {r.state} <span className="text-ink-muted">({r.basis})</span></li>)}</ul>
      <p className="text-ink-muted">{l.basis}</p>
    </div>
  );
}

export const Centre: React.FC = () => {
  const [sp, setSp] = useSearchParams();
  const asked = sp.get('tab');
  const tab: TabId = (TABS.find(t => t.id === asked)?.id) || 'migration';
  return (
    <div className="p-6 space-y-4">
      <h1 className="text-lg font-semibold text-ink">Centre</h1>
      <p className="text-xs text-ink-muted">Every state is computed with its basis. An act here (the mandate's representative's, a stop or a peer's move)
        is a person's own, sent from their signed-in session and decided by the server's rules; nothing here is decided, approved or sent by a machine.</p>
      <div role="tablist" className="flex flex-wrap gap-2">
        {TABS.map(t => (
          <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} data-testid={`centre-tab-${t.id}`}
            className={`rounded px-2 py-1 text-xs border border-subtle ${tab === t.id ? 'bg-surface-raised text-ink' : 'text-ink-secondary'}`}
            onClick={() => setSp({ tab: t.id })}>{t.label}</button>
        ))}
      </div>
      <Card className="p-5">
        {tab === 'migration' && <MigrationTab />}
        {tab === 'collaboration' && <CollaborationTab />}
        {tab === 'mcp' && <McpTab />}
        {tab === 'capability' && <CapabilityTab />}
      </Card>
    </div>
  );
};

export default Centre;
