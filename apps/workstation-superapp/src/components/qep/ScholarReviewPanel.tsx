import React, { useCallback, useEffect, useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { apiJson, asClause, errorMessage } from '../../lib/api';
import { ChildrenApprovalPack } from './ChildrenApprovalPack';   // W739 (P5.21)

// W669 (FU-693, Owner ruling 2026-10-11) - THE REVIEWING HALF OF THE SCHOLAR GATE, ON A SCREEN.
// Religious teaching content is composed and WITHHELD until a named scholar approves it. Until this panel
// nothing could add a scholar, show what awaits review, or record a decision, so the gate could only withhold.
// With authentication off, the Owner adds named scholars and enters a scholar's decision on their behalf; every
// such decision is shown with its footing - attested, not verified - exactly as the server recorded it.

interface Scholar { name: string; credential: string; added_by: string; added_at: string }
interface Item {
  content_key: string; surface: string; reference: string; body: string; state: string;
  submitted_at?: string; reviewer_id?: string | null; reviewed_at?: string | null; served_by?: string | null; served_by_basis?: string;
  decision_note?: string | null; entered_by?: string | null; attestation?: string | null;
  body_hash?: string;                       // review 2 of M36 - the fingerprint of the text shown
}
interface Footing { authentication: string; who_adds_a_scholar: string; who_decides: string }
//  W1809 (merged round M40, P5.20 clause 8) - THE AUTOMATED SCREEN, BESIDE AN ITEM AND NEVER INTO IT. The queue's answer
//  carries it (held: only where its hold opens): the sources attached, the flags its stated rules raised, each saying it
//  is automated and what it could not check, and the stated order. Drawn under "Automated screen, not a review"; a
//  decision is still a scholar's on the roster, and no word here is the page's own judgment.
interface RowSaid { id: string; held: boolean; status?: string; permits?: string[]; status_said?: string; said?: string }
interface ScreenSource { kind: string; ref?: string; passage_id?: string; edition?: string; basis: string; register_rows: RowSaid[] }
interface ScreenFlag { rule: string; rule_says: string; found: string; automated: string; could_not_check_said: string }
interface Screen { sources: ScreenSource[]; flags: ScreenFlag[]; automated: string; not_a_review: string; could_not_check_said: string; sources_not_listed?: number }
interface Screening { automated: string; not_a_review: string; order_rule: string; held_text: string }
const rowSaid = (r: RowSaid) => r.held
  ? `${r.id} (${r.status ?? 'status not stated'}${r.permits && r.permits.length ? `: permits ${r.permits.join(', ')}` : r.status_said ? `: ${r.status_said}` : ''})`
  : `${r.id} (${r.said ?? 'not held'})`;
interface Status { scholars_on_roster: number; roster_is_empty: boolean; items: number; basis: string;
                   roster: Record<string, Scholar>; footing: Footing }

//  W1706 - AN EMPTY QUEUE, AS ITS READER MAY READ IT. With sign-in on the queue says whose items it lists (items_basis):
//  a person who is neither a scholar on the roster nor an administrator is listed none of the review store's items.
//  The status's count of the store's items is the whole store's (W1698 declares it platform-wide), so an empty list
//  over a store that holds items is said as items withheld from this reader, with the route's reason; with sign-in off
//  (no basis), or over a store that holds none, it is nothing submitted, as before.
const NOTHING_SUBMITTED = 'Nothing has been composed and submitted for review.';
//  review 2 of M36 - a tajwid rule (W1814) is decided on the text shown: the decision carries its fingerprint
const TAJWID_KEY = 'children-tajwid:';
//  M44 (W1828), review 2: the sentence around an educator's attestation is decided on the text shown, as a rule is
const WORDING_KEY = 'circle-attestation-wording:';
//  W1905 - a named author's lesson and its explanations: decided on the version shown, by its fingerprint
const AUTHORED_KEYS = ['lesson:', 'explanation:'];
const queueEmptySaid = (basis: string, status: Status | null): string => {
  if (!basis) return NOTHING_SUBMITTED;
  if (!status) return `No item is listed for you. Listed for you: ${asClause(basis)}.`;
  return status.items > 0
    ? `The review store holds ${status.items} item(s), withheld from you. Listed for you: ${asClause(basis)}.`
    : NOTHING_SUBMITTED;
};

const ScholarReviewPanel: React.FC = () => {
  //  W1069 - the status and the queue are read on their own, and each is held as unread (null) until its read
  //  answers. They were read together: one refused read took the other's answer down, and an unread roster and
  //  queue were said as empty
  const [status, setStatus] = useState<Status | null>(null);
  const [statusErr, setStatusErr] = useState('');
  const [items, setItems] = useState<Item[] | null>(null);
  const [queueErr, setQueueErr] = useState('');
  const [itemsBasis, setItemsBasis] = useState('');   // W1706 - whose items the queue lists, when it says (sign-in on)
  const [screens, setScreens] = useState<Record<string, Screen>>({});   // W1809 - the automated screen, when it opens
  const [screening, setScreening] = useState<Screening | null>(null);
  const [msg, setMsg] = useState('');
  const [form, setForm] = useState({ scholar_id: '', name: '', credential: '' });
  const [chosen, setChosen] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    await Promise.all([
      apiJson<Status>('/api/v1/scholar-review/status')
        .then(s => { setStatus(s); setStatusErr(''); })
        .catch(e => { setStatus(null); setStatusErr(`The scholar review status could not be read: ${errorMessage(e)}`); }),
      apiJson<{ items: Item[]; items_basis?: string; screens?: Record<string, Screen>; screening?: Screening }>('/api/v1/scholar-review/queue')
        .then(q => { setItemsBasis(typeof q.items_basis === 'string' ? q.items_basis : ''); return q; })   // W1706
        .then(q => { setScreens(q.screens ?? {}); setScreening(q.screening ?? null); return q; })   // W1809
        .then(q => { setItems(q.items || []); setQueueErr(''); })
        .catch(e => { setItems(null); setQueueErr(`The review queue could not be read: ${errorMessage(e)}`); }),
    ]);
  }, []);
  useEffect(() => { void load(); }, [load]);

  const addScholar = async () => {
    setBusy(true); setMsg('');
    try {
      await apiJson('/api/v1/scholar-review/roster', { method: 'POST', body: form });
      setMsg(`Recorded ${form.name}. The credential is stored as stated; nothing here verified it.`);
      setForm({ scholar_id: '', name: '', credential: '' });
      await load();
    } catch (e) { setMsg(`Not recorded. ${errorMessage(e)}`); }
    setBusy(false);
  };

  const decide = async (content_key: string, approve: boolean, seen_hash?: string) => {
    setBusy(true); setMsg('');
    try {
      const seen = (content_key.startsWith(TAJWID_KEY) || content_key.startsWith(WORDING_KEY)) && seen_hash
        ? { seen_hash } : AUTHORED_KEYS.some(k => content_key.startsWith(k)) && seen_hash ? { seen_hash } : {};
      await apiJson('/api/v1/scholar-review/decide', { method: 'POST', body: { content_key, scholar_id: chosen, approve, ...seen } });
      setMsg(approve ? 'Approval recorded.' : 'Rejection recorded.');
      await load();
    } catch (e) { setMsg(`Not decided. ${errorMessage(e)}`); }
    setBusy(false);
  };

  const roster = Object.entries(status?.roster || {});
  return (
    <div className="space-y-6" data-testid="scholar-review-panel">
      <Card className="p-6 border-slate-800 bg-slate-900/40">
        <h3 className="text-xs font-black uppercase tracking-widest text-aura mb-2">Scholar review</h3>
        {statusErr && <p role="alert" data-testid="scholar-status-unread" className="text-xs text-vital font-semibold mb-2">{statusErr}</p>}
        <p className="text-[11px] text-slate-400 leading-relaxed">{status?.basis}</p>
        {status && (
          <p className="text-[11px] text-amber-400 font-semibold leading-relaxed mt-2" data-testid="scholar-footing">
            Authentication is {status.footing.authentication}. Who adds a scholar: {status.footing.who_adds_a_scholar}. Who decides: {status.footing.who_decides}.
          </p>
        )}
      </Card>

      {/* W739 (P5.21) - the children's tools as ONE pack, decided as a whole, above the item-by-item queue */}
      <ChildrenApprovalPack roster={status ? roster : null} chosen={chosen} />

      <Card className="p-6 border-slate-800 bg-slate-900/40">
        <h4 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-3">Roster{status ? ` (${roster.length})` : ''}</h4>
        {status === null
          ? (statusErr
              ? <p className="text-[11px] text-slate-500" data-testid="scholar-roster-unread">Who is on the roster is not known: the status could not be read.</p>
              : <p className="text-[11px] text-slate-500">Reading the roster…</p>)
          : roster.length === 0
          ? <p className="text-[11px] text-slate-500" data-testid="scholar-roster-empty">No scholar is recorded, so nothing can be approved and every item stays withheld.</p>
          : roster.map(([id, s]) => (
            <p key={id} className="text-[11px] text-slate-300 mb-1">
              <span className="font-bold text-white">{s.name}</span> <span className="text-slate-500">({id})</span> — {s.credential}
              <span className="text-slate-600"> · credential as stated, not verified · added by {s.added_by} on {String(s.added_at).slice(0, 10)}</span>
            </p>
          ))}
        <div className="grid grid-cols-1 @[560px]:grid-cols-3 gap-2 mt-4">
          <input aria-label="Scholar id" placeholder="id (e.g. a short handle)" value={form.scholar_id} onChange={e => setForm({ ...form, scholar_id: e.target.value })} className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-white" />
          <input aria-label="Scholar name" placeholder="full name" value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-white" />
          <input aria-label="Stated credential" placeholder="stated credential" value={form.credential} onChange={e => setForm({ ...form, credential: e.target.value })} className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-white" />
        </div>
        <Button type="button" onClick={addScholar} disabled={busy || !form.scholar_id.trim() || !form.name.trim() || !form.credential.trim()} className="mt-3 text-xs">Add scholar</Button>
      </Card>

      <Card className="p-6 border-slate-800 bg-slate-900/40">
        <h4 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-3">Awaiting or decided{items ? ` (${items.length})` : ''}</h4>
        {roster.length > 0 && (
          <label className="block text-[10px] text-slate-500 mb-3">Decision entered for
            <select aria-label="Scholar deciding" value={chosen} onChange={e => setChosen(e.target.value)} className="ml-2 bg-slate-950 border border-slate-800 rounded-lg px-2 py-1 text-xs text-white">
              <option value="">— choose a scholar —</option>
              {roster.map(([id, s]) => <option key={id} value={id}>{s.name}</option>)}
            </select>
          </label>
        )}
        {queueErr && <p role="alert" data-testid="scholar-queue-unread" className="text-[11px] text-vital font-semibold">{queueErr}</p>}
        {!queueErr && items === null && <p className="text-[11px] text-slate-500">Reading the review queue…</p>}
        {items && items.length === 0 && <p className="text-[11px] text-slate-500" data-testid="scholar-queue-empty">{queueEmptySaid(itemsBasis, status)}</p>}
        {/* W1706 - the items listed, and whose they are in the route's words (sign-in on) */}
        {items && items.length > 0 && itemsBasis && (
          <p className="text-[11px] text-slate-400 mb-2" data-testid="scholar-queue-basis">Listed for you: {asClause(itemsBasis)}.</p>
        )}
        {/* W1809 - the queue's stated order and what the screen is not, in the server's words */}
        {items && items.length > 0 && screening && (
          <p className="text-[10px] text-slate-400 mb-2" data-testid="scholar-queue-order">Order: {screening.order_rule} {screening.not_a_review}</p>
        )}
        {(items ?? []).map(it => (
          <div key={it.content_key} className="p-3 rounded-xl bg-slate-950 border border-slate-900 mb-2" data-testid="scholar-item">
            <p className="text-[10px] font-black uppercase tracking-widest text-slate-500">{it.surface} · {it.reference || it.content_key} · <span className="text-white">{it.state}</span></p>
            {/* REL — the key names the surface, the tool and the text's hash; shown when the line above shows the reference instead */}
            {it.reference && <p className="text-[9px] text-slate-600 break-all" data-testid="scholar-item-key">{it.content_key}</p>}
            {/* W796 (FU-980 R1[3]) - what composed the item, so a floor frame is never read as a draft to approve */}
            {it.served_by_basis && <p className="text-[10px] text-amber-400/80 mt-1" data-testid="scholar-item-served-by">{it.served_by_basis}</p>}
            <pre className="text-[11px] text-slate-300 whitespace-pre-wrap mt-2 max-h-48 overflow-auto">{it.body}</pre>
            {/* W1809 (M40, P5.20 clause 8) - the automated screen, beside the item: labelled automated, never a review */}
            {screens[it.content_key] && (
              <div className="mt-2 p-2 rounded-lg border border-slate-800" data-testid="scholar-item-screen">
                <p className="text-[9px] font-black uppercase tracking-widest text-slate-500">Automated screen, not a review</p>
                <p className="text-[9px] text-slate-500">{screens[it.content_key].not_a_review}</p>
                {screens[it.content_key].flags.length === 0
                  ? <p className="text-[9px] text-slate-500" data-testid="scholar-item-no-flag">No automated flag was raised; {screens[it.content_key].automated}.</p>
                  : screens[it.content_key].flags.map(f => (
                    <p key={f.rule} className="text-[10px] text-amber-300/90 mt-1" data-testid="scholar-item-flag">
                      Automated flag: {f.rule_says} Found: {f.found}. {f.automated}. {f.could_not_check_said}
                    </p>
                  ))}
                {screens[it.content_key].sources.map((s, i) => (
                  <p key={i} className="text-[9px] text-slate-500 mt-1" data-testid="scholar-item-source">
                    Source attached: {s.passage_id ?? s.edition ?? s.ref} · {s.basis} · {s.register_rows.length ? s.register_rows.map(rowSaid).join('; ') : 'no register row'}
                  </p>
                ))}
                {screens[it.content_key].sources.length === 0 && <p className="text-[9px] text-slate-600 mt-1">No source is named by this item.</p>}
                {screens[it.content_key].sources_not_listed ? <p className="text-[9px] text-slate-600">{screens[it.content_key].sources_not_listed} more source(s) named, not listed here.</p> : null}
              </div>
            )}
            {it.reviewer_id && (
              <p className="text-[10px] text-amber-400 mt-2" data-testid="scholar-decision">
                {it.state} for {status?.roster?.[it.reviewer_id]?.name || it.reviewer_id} on {String(it.reviewed_at).slice(0, 10)}
                {it.attestation ? ` — ${it.attestation}` : ''}{it.decision_note ? ` · note: ${it.decision_note}` : ''}
              </p>
            )}
            <div className="flex gap-2 mt-2">
              <Button type="button" disabled={busy || !chosen} onClick={() => decide(it.content_key, true, it.body_hash)} className="text-xs">Approve</Button>
              <Button type="button" disabled={busy || !chosen} onClick={() => decide(it.content_key, false, it.body_hash)} className="text-xs">Reject</Button>
            </div>
          </div>
        ))}
        {msg && <p role="status" className="text-[11px] text-slate-300 mt-3">{msg}</p>}
      </Card>
    </div>
  );
};

export default ScholarReviewPanel;
