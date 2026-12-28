import React, { useCallback, useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { Card, Button } from '@workstation/ui';
import { apiJson, asClause, errorMessage } from '../../lib/api';
import { ChildrenApprovalPack } from './ChildrenApprovalPack';   // W739 (P5.21)
import { AIAnswersForReview } from './AIAnswersForReview';   // G81 (FU-2997) - the kept AI answers, for a scholar to spot-check
import { EDITION_KEY, EditionActNote } from './ScreenFontNote';   // G184
import { DecisionCard } from '../DecisionCard';   // W1798 (G14) - the scholar's decision is put on a decision card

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
  closed?: string;                          // G184 (W3543) - why nobody can approve it: a model's commentary on a verse
}
interface Footing { authentication: string; who_adds_a_scholar: string; who_decides: string }
//  W1809 (merged round M40, P5.20 clause 8) - THE AUTOMATED SCREEN, BESIDE AN ITEM AND NEVER INTO IT. The queue's answer
//  carries it (held: only where its hold opens): the sources attached, the flags its stated rules raised, each saying it
//  is automated and what it could not check, and the stated order. Drawn under "Automated screen, not a review"; a
//  decision is still a scholar's on the roster, and no word here is the page's own judgment.
interface RowSaid { id: string; held: boolean; status?: string; permits?: string[]; status_said?: string; said?: string }
interface ScreenSource { kind: string; ref?: string; passage_id?: string; edition?: string; basis: string; register_rows: RowSaid[] }
interface ScreenFlag { rule: string; rule_says: string; found: string; automated: string; could_not_check_said: string }
interface Screen { sources: ScreenSource[]; flags: ScreenFlag[]; automated: string; not_a_review: string; could_not_check_said: string; sources_not_listed?: number;
                  rules_not_read?: Record<string, string> }   // F02 (W1971) - a lesson's: the rule its record cannot be read by
//  F02 (W1971; the row W1809 found) - THE LESSONS AWAITING A SCHOLAR, BESIDE THE QUEUE. A lesson record waits in its own
//  store; the queue's answer lists each one awaiting a scholar as the store keeps it, with the same screen beside it
//  (held as the items' screen is). Drawn as the record's own fields and the screen, under the same heading; the screen
//  never orders, approves or changes a lesson, and a lesson is decided only by a scholar rostered for its track.
interface LessonRecord { lesson_id?: string; version?: number; track?: string; passage_id?: string; objective?: string;
                         tradition?: string; activity?: string; author_id?: string; state?: string }
interface Lesson { content_key: string; record: LessonRecord; body_hash?: string }   // G81 (FU-2154) - the record's fingerprint, which a decision on it carries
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
//  review 2 of M36 (a tajwid rule), M44 (W1828, the attestation's sentence), W1905 (a lesson and its explanations) and
//  G54 (FU-2154: every other key) - an item is decided on the text shown: the decision carries its fingerprint
const queueEmptySaid = (basis: string, status: Status | null): string => {
  if (!basis) return NOTHING_SUBMITTED;
  if (!status) return `No item is listed for you. Listed for you: ${asClause(basis)}.`;
  return status.items > 0
    ? `The review store holds ${status.items} item(s), withheld from you. Listed for you: ${asClause(basis)}.`
    : NOTHING_SUBMITTED;
};

//  the automated screen, drawn beside an item or a lesson, never into it (W1809; F02 for the lessons)
const ScreenBeside: React.FC<{ s: Screen; named?: boolean }> = ({ s, named }) => (
  <div className="mt-2 p-2 rounded-lg border border-subtle" data-testid="scholar-item-screen">
    <p className="text-xs font-semibold text-ink-muted">Automated screen, not a review</p>
    <p className="text-xs text-ink-muted">{s.not_a_review}</p>
    {s.flags.length === 0
      ? <p className="text-xs text-ink-muted" data-testid="scholar-item-no-flag">No automated flag was raised; {s.automated}.</p>
      : s.flags.map(f => (
        <p key={f.rule} className="text-xs text-warn mt-1" data-testid="scholar-item-flag">
          Automated flag: {f.rule_says} Found: {f.found}. {f.automated}. {f.could_not_check_said}
        </p>
      ))}
    {s.sources.map((src, i) => (
      <p key={i} className="text-xs text-ink-muted mt-1" data-testid="scholar-item-source">
        Source attached: {src.passage_id ?? src.edition ?? src.ref} · {src.basis} · {src.register_rows.length ? src.register_rows.map(rowSaid).join('; ') : 'no register row'}
      </p>
    ))}
    {s.sources.length === 0 && !named && <p className="text-xs text-ink-muted mt-1">No source is named by this item.</p>}
    {s.sources_not_listed ? <p className="text-xs text-ink-muted">{s.sources_not_listed} more source(s) named, not listed here.</p> : null}
    {Object.values(s.rules_not_read ?? {}).map((said, i) => (
      <p key={i} className="text-xs text-ink-muted mt-1" data-testid="scholar-item-rule-not-read">{said}</p>
    ))}
  </div>
);

const ScholarReviewPanel: React.FC = () => {
  //  W1069 - the status and the queue are read on their own, and each is held as unread (null) until its read
  //  answers. They were read together: one refused read took the other's answer down, and an unread roster and
  //  queue were said as empty
  const [status, setStatus] = useState<Status | null>(null);
  const [statusErr, setStatusErr] = useState('');
  const [items, setItems] = useState<Item[] | null>(null);
  const [queueErr, setQueueErr] = useState('');
  const [itemsBasis, setItemsBasis] = useState('');   // W1706 - whose items the queue lists, when it says (sign-in on)
  const [deciding, setDeciding] = useState<string | null>(null);   // W1798 (G14; P5.14 clause 6)
  const [screens, setScreens] = useState<Record<string, Screen>>({});   // W1809 - the automated screen, when it opens
  const [screening, setScreening] = useState<Screening | null>(null);
  const [lessons, setLessons] = useState<Lesson[]>([]);                              // F02 (W1971) - held as the screen is
  const [lessonScreens, setLessonScreens] = useState<Record<string, Screen>>({});
  const [lessonsSaid, setLessonsSaid] = useState('');
  const [msg, setMsg] = useState('');
  const [form, setForm] = useState({ scholar_id: '', name: '', credential: '' });
  const [chosen, setChosen] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    await Promise.all([
      apiJson<Status>('/api/v1/scholar-review/status')
        .then(s => { setStatus(s); setStatusErr(''); })
        .catch(e => { setStatus(null); setStatusErr(`The scholar review status could not be read: ${errorMessage(e)}`); }),
      apiJson<{ items: Item[]; items_basis?: string; screens?: Record<string, Screen>; screening?: Screening;
                lessons?: Lesson[]; lesson_screens?: Record<string, Screen>; lessons_said?: string }>('/api/v1/scholar-review/queue')
        .then(q => { setItemsBasis(typeof q.items_basis === 'string' ? q.items_basis : ''); return q; })   // W1706
        .then(q => { setScreens(q.screens ?? {}); setScreening(q.screening ?? null); return q; })   // W1809
        .then(q => {   // F02 (W1971) - the lessons awaiting a scholar, with their screens, where the screen opens
          setLessons(Array.isArray(q.lessons) ? q.lessons : []);
          setLessonScreens(q.lesson_screens ?? {});
          setLessonsSaid(typeof q.lessons_said === 'string' ? q.lessons_said : '');
          return q;
        })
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
    setDeciding(null);
    setBusy(true); setMsg('');
    try {
      //  G54 (FU-2154, the panel's part) - every item is decided on the text shown: its fingerprint is sent for every key
      //  the queue lists one for (the server refuses a decision whose fingerprint is not the text's now)
      const seen = seen_hash ? { seen_hash } : {};
      await apiJson('/api/v1/scholar-review/decide', { method: 'POST', body: { content_key, scholar_id: chosen, approve, ...seen } });
      setMsg(approve ? 'Approval recorded.' : 'Rejection recorded.');
      await load();
    } catch (e) { setMsg(`Not decided. ${errorMessage(e)}`); }
    setBusy(false);
  };

  const roster = Object.entries(status?.roster || {});
  return (
    <div className="space-y-6" data-testid="scholar-review-panel">
      <Card className="p-6 border-subtle bg-surface/40">
        <h3 className="text-xs font-semibold text-accent mb-2">Scholar review</h3>
        {statusErr && <p role="alert" data-testid="scholar-status-unread" className="text-xs text-danger font-semibold mb-2">{statusErr}</p>}
        <p className="text-xs text-ink-muted leading-relaxed">{status?.basis}</p>
        {status && (
          <p className="text-xs text-warn font-semibold leading-relaxed mt-2" data-testid="scholar-footing">
            Authentication is {status.footing.authentication}. Who adds a scholar: {status.footing.who_adds_a_scholar}. Who decides: {status.footing.who_decides}.
          </p>
        )}
      </Card>

      {/* W739 (P5.21) - the children's tools as ONE pack, decided as a whole, above the item-by-item queue */}
      <ChildrenApprovalPack roster={status ? roster : null} chosen={chosen} />

      <Card className="p-6 border-subtle bg-surface/40">
        <h4 className="text-xs font-semibold text-ink-muted mb-3">Roster{status ? ` (${roster.length})` : ''}</h4>
        {status === null
          ? (statusErr
              ? <p className="text-xs text-ink-muted" data-testid="scholar-roster-unread">Who is on the roster is not known: the status could not be read.</p>
              : <p className="text-xs text-ink-muted">Reading the roster…</p>)
          : roster.length === 0
          ? <p className="text-xs text-ink-muted" data-testid="scholar-roster-empty">No scholar is recorded, so nothing can be approved and every item stays withheld.</p>
          : roster.map(([id, s]) => (
            <p key={id} className="text-xs text-ink-secondary mb-1">
              <span className="font-bold text-ink">{s.name}</span> <span className="text-ink-muted">({id})</span> — {s.credential}
              <span className="text-ink-muted"> · credential as stated, not verified · added by {s.added_by} on {String(s.added_at).slice(0, 10)}</span>
            </p>
          ))}
        <div className="grid grid-cols-1 @[560px]:grid-cols-3 gap-2 mt-4">
          <input aria-label="Scholar id" placeholder="id (e.g. a short handle)" value={form.scholar_id} onChange={e => setForm({ ...form, scholar_id: e.target.value })} className="bg-overlay border border-subtle rounded-lg px-3 py-2 text-xs text-ink" />
          <input aria-label="Scholar name" placeholder="full name" value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} className="bg-overlay border border-subtle rounded-lg px-3 py-2 text-xs text-ink" />
          <input aria-label="Stated credential" placeholder="stated credential" value={form.credential} onChange={e => setForm({ ...form, credential: e.target.value })} className="bg-overlay border border-subtle rounded-lg px-3 py-2 text-xs text-ink" />
        </div>
        <Button type="button" onClick={addScholar} disabled={busy || !form.scholar_id.trim() || !form.name.trim() || !form.credential.trim()} className="mt-3 text-xs">Add scholar</Button>
      </Card>

      <Card className="p-6 border-subtle bg-surface/40">
        <h4 className="text-xs font-semibold text-ink-muted mb-3">Awaiting or decided{items ? ` (${items.length})` : ''}</h4>
        {roster.length > 0 && (
          <label className="block text-xs text-ink-muted mb-3">Decision entered for
            <select aria-label="Scholar deciding" value={chosen} onChange={e => setChosen(e.target.value)} className="ml-2 bg-overlay border border-subtle rounded-lg px-2 py-1 text-xs text-ink">
              <option value="">— choose a scholar —</option>
              {roster.map(([id, s]) => <option key={id} value={id}>{s.name}</option>)}
            </select>
          </label>
        )}
        {queueErr && <p role="alert" data-testid="scholar-queue-unread" className="text-xs text-danger font-semibold">{queueErr}</p>}
        {!queueErr && items === null && <p className="text-xs text-ink-muted">Reading the review queue…</p>}
        {items && items.length === 0 && <p className="text-xs text-ink-muted" data-testid="scholar-queue-empty">{queueEmptySaid(itemsBasis, status)}</p>}
        {/* W1706 - the items listed, and whose they are in the route's words (sign-in on) */}
        {items && items.length > 0 && itemsBasis && (
          <p className="text-xs text-ink-muted mb-2" data-testid="scholar-queue-basis">Listed for you: {asClause(itemsBasis)}.</p>
        )}
        {/* W1809 - the queue's stated order and what the screen is not, in the server's words */}
        {items && items.length > 0 && screening && (
          <p className="text-xs text-ink-muted mb-2" data-testid="scholar-queue-order"><HoldMark id="H30" />Order: {screening.order_rule} {screening.not_a_review}</p>
        )}
        {(items ?? []).map(it => (
          <div key={it.content_key} className="p-3 rounded-xl bg-overlay border border-subtle mb-2" data-testid="scholar-item">
            <p className="text-xs font-semibold text-ink-muted">{it.surface} · {it.reference || it.content_key} · <span className="text-ink">{it.state}</span></p>
            {/* REL — the key names the surface, the tool and the text's hash; shown when the line above shows the reference instead */}
            {it.reference && <p className="text-xs text-ink-muted break-all" data-testid="scholar-item-key">{it.content_key}</p>}
            {/* W796 (FU-980 R1[3]) - what composed the item, so a floor frame is never read as a draft to approve */}
            {it.served_by_basis && <p className="text-xs text-warn mt-1" data-testid="scholar-item-served-by">{it.served_by_basis}</p>}
            <pre className="text-xs text-ink-secondary whitespace-pre-wrap mt-2 max-h-48 overflow-auto">{it.body}</pre>
            {/* W1809 (M40, P5.20 clause 8) - the automated screen, beside the item: labelled automated, never a review */}
            {/* G184 review 2 - the statement on the text's edition names its source itself (the line above gives its page) */}
            {screens[it.content_key] && <ScreenBeside s={screens[it.content_key]} named={it.content_key.startsWith(EDITION_KEY)} />}
            {it.reviewer_id && (
              <p className="text-xs text-warn mt-2" data-testid="scholar-decision">
                {it.state} for {status?.roster?.[it.reviewer_id]?.name || it.reviewer_id} on {String(it.reviewed_at).slice(0, 10)}
                {it.attestation ? ` — ${it.attestation}` : ''}{it.decision_note ? ` · note: ${it.decision_note}` : ''}
              </p>
            )}
            <EditionActNote contentKey={it.content_key} />
            {it.closed && <p className="text-xs text-warn font-semibold mt-2" data-testid="scholar-item-closed">{it.closed}</p>}
            {!it.closed && <div className="flex gap-2 mt-2">
              <Button type="button" disabled={busy || !chosen} onClick={() => setDeciding(it.content_key)} className="text-xs">Approve</Button>
              <Button type="button" disabled={busy || !chosen} onClick={() => setDeciding(it.content_key)} className="text-xs">Reject</Button>
            </div>}
            {deciding === it.content_key && chosen && !it.closed && (
              <DecisionCard question={`Decide this item as ${status?.roster?.[chosen]?.name || chosen}?`}
                why="the decision is the scholar's own, on the text shown above; the platform neither approves nor leans either way"
                options={[{ id: 'approve', label: 'Approve', differs: 'the text shown is recorded as approved by this scholar, on its fingerprint', undo: 'a later change to the text puts it to review again; the decision stays recorded' },
                          { id: 'reject', label: 'Reject', differs: 'the text shown is recorded as rejected by this scholar and stays withheld', undo: 'it can be decided again; the decision stays recorded' }]}
                onChoose={id => void decide(it.content_key, id === 'approve', it.body_hash)} onNotNow={() => setDeciding(null)} />
            )}
          </div>
        ))}
        {msg && <p role="status" className="text-xs text-ink-secondary mt-3">{msg}</p>}
      </Card>

      {/* G81 (FU-2997) - the kept AI Ask-a-Scholar answers, where the server lists them for a scholar on the roster */}
      <AIAnswersForReview chosen={chosen} chosenName={status?.roster?.[chosen]?.name ?? ''} />

      {/* F02 (W1971) - the lessons awaiting a scholar, each as its store keeps it, the automated screen beside it */}
      {lessonsSaid && (
        <div data-testid="scholar-lessons"><Card className="p-6 border-subtle bg-surface/40">
          <h4 className="text-xs font-semibold text-ink-muted mb-3">Lessons awaiting a scholar{lessons.length ? ` (${lessons.length})` : ''}</h4>
          <p className="text-xs text-ink-muted mb-2" data-testid="scholar-lessons-said">{lessonsSaid}</p>
          {lessons.map(l => (
            <div key={l.content_key} className="p-3 rounded-xl bg-overlay border border-subtle mb-2" data-testid="scholar-lesson">
              <p className="text-xs font-semibold text-ink-muted">lesson · {l.record.passage_id ?? 'no passage named'} · track {l.record.track ?? 'not named'} · version {String(l.record.version ?? '')} · <span className="text-ink">{l.record.state}</span></p>
              <p className="text-xs text-ink-muted break-all" data-testid="scholar-lesson-key">{l.content_key}</p>
              <p className="text-xs text-ink-secondary mt-1">Objective: {l.record.objective}</p>
              <p className="text-xs text-ink-secondary">Activity: {l.record.activity} · Tradition: {l.record.tradition}</p>
              {l.body_hash && <p className="text-xs text-ink-muted break-all" data-testid="scholar-lesson-fingerprint">Fingerprint a decision on this lesson carries: {l.body_hash}</p>}
              {lessonScreens[l.content_key] && <ScreenBeside s={lessonScreens[l.content_key]} />}
            </div>
          ))}
        </Card></div>
      )}
    </div>
  );
};

export default ScholarReviewPanel;
