import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { AskPerson } from '../AskPerson';   // G58 (FU-2703) - a delete asked by its words typed back
import { NOTE_WORDS } from '../../lib/deleteWords';
import { setCircleFound, setViewedCircle, useViewedCircle, viewedCircle, withCircle } from './circleFound';   // W2407 first-impression pass (D2): what this read found
import { offerRecordingShare } from '../../lib/circleRecordingShare';   // G49 (FU-2140) - the take's share, where open
import { SpotChecks } from './SpotChecks';   // G81 (FU-2936) - results kept for the teacher, and their optional spot-check
import { CircleCoursework } from './CircleCoursework';   // G49 (W1909) - lessons, announcements, feedback; the board

//  W1777 and W1778 (merged round M33; P5.17 clause 4) - THE TEACHING CIRCLE, on the Quran platform's studio (hold H28:
//  built, held from the public, ON for the Owner's review accounts). Everything drawn here is the server's answer for
//  the account signed in (religious_domain/circle.py): the educator the Owner named sees their own circle's learners,
//  the dated facts of what they assigned (assigned, opened, marked done: never a score, a duration or a ranking) and
//  what each learner chose to share; a learner sees their own assignments, practise again on a done one (the studio's
//  own practice door), what they share and "Stop sharing"; anyone else sees nothing. A private pinned note is the
//  learner's alone. The sentences are the server's. Nothing here listens, records or scores.
type Fact = { id: string; learner?: string; passage: string; instruction: string | null; assigned_on: string;
  opened_on: string | null; done_on: string | null; practise_again?: { ref: string; door: string } };
type Share = { id: string; what: string; shared_on: string; until: string | null; until_said: string;
  assignment?: string | null; note?: string | null; recording?: { read: string; kind: string; bytes: number };
  with?: string; from?: string };
type Circle = { as: 'educator' | 'learner'; circle: any; facts?: Fact[]; assignments?: Fact[];
  shared_with_you?: Share[]; shares?: Share[]; facts_basis?: string; recording_said?: string; basis: string;
  may_make_circle?: boolean; recording_open?: boolean; closed?: { on: string; said: string };
  circles?: { id: string; made_on: string; learners: number }[] };   // G51 (FU-2907) - the educator's own circles
type Note = { id: string; passage: string; note: string; pinned_on: string };

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

export const CirclePanel: React.FC<{ signedIn: boolean; onPractise: (ref: string) => void }> = ({ signedIn, onPractise }) => {
  const [circle, setCircle] = useState<Circle | null>(null);
  const [held, setHeld] = useState('');
  const [asking, setAsking] = useState<string | null>(null);   // G58 (FU-2703)
  const [notes, setNotes] = useState<Note[] | null>(null);
  const [msg, setMsg] = useState('');
  const [account, setAccount] = useState('');
  const [learner, setLearner] = useState('');
  const [passage, setPassage] = useState('');
  const [instruction, setInstruction] = useState('');
  const [shareNote, setShareNote] = useState('');
  const [notePassage, setNotePassage] = useState('');
  const [noteText, setNoteText] = useState('');

  const picked = useViewedCircle();   // G51 (FU-2907) - the circle being viewed, held for this session

  const load = async () => {
    try {
      const c = await apiJson<Circle>(withCircle('/api/v1/qep/circle'));
      //  a choice the server's answer does not list as the educator's own is dropped (a learner never picks)
      const mine = c.as === 'educator' ? (c.circles ?? []).map(x => x.id) : [];
      if (viewedCircle() && !mine.includes(viewedCircle()!)) { setViewedCircle(null); return; }
      setCircle(c); setHeld('');
      offerRecordingShare(c.as === 'learner' && c.recording_open === true);   // G49 (FU-2140) - the server's word
      setCircleFound((c as { circle?: unknown } | null)?.circle ? 'in' : 'none');
    }
    catch (e) {
      if (viewedCircle() && e instanceof ApiError && e.status === 404) { setViewedCircle(null); return; }   // G51 (FU-2907)
      setCircle(null);
      offerRecordingShare(false);
      //  no circle for this account (404) draws nothing; a hold or a refusal is said in the server's words
      const none = e instanceof ApiError && e.status === 404;
      setHeld(none ? '' : said(e));
      setCircleFound(none ? 'none' : 'other');
    }
    try { setNotes((await apiJson<{ notes: Note[] }>('/api/v1/qep/notes')).notes); }
    catch { setNotes(null); }
  };
  useEffect(() => {
    if (!signedIn) return undefined;
    setCircleFound('unread');   // W2407 (D2) - before the panels beside it would ask the circle
    void load();
    return () => { setCircleFound('other'); offerRecordingShare(false); };
  }, [signedIn, picked]);

  const act = async (url: string, method: 'POST' | 'DELETE', body?: unknown, done?: string) => {
    setMsg('');
    try { await apiJson(url, { method, body }); if (done) setMsg(done); await load(); }
    catch (e) { setMsg(said(e)); }
  };

  if (!signedIn) return null;
  if (held) return <p data-testid="qep-circle-held" className="text-xs text-ink-muted">{held}</p>;
  const learners: { account: string; added_on: string }[] = circle?.circle?.learners ?? [];

  return (
    <div data-testid="qep-circle" className="space-y-3">
      <HoldMark id="H28" />
      {msg && <p role="status" data-testid="qep-circle-msg" className="text-xs text-warn">{msg}</p>}
      {circle?.as === 'educator' && (
        <section data-testid="qep-circle-educator" className="space-y-2">
          <p className="text-xs font-semibold text-ink-muted">your circle</p>
          <p className="text-xs text-ink-muted">{circle.basis}</p>
          {(circle.circles?.length ?? 0) > 1 && (
            //  G51 (FU-2907) - more than one circle of their own (H11): the educator picks which one this page shows
            <label className="block text-xs text-ink-muted"><HoldMark id="H11" />the circle shown
              <select data-testid="qep-circle-pick" aria-label="the circle shown" value={circle.circle?.id ?? ''}
                onChange={e => setViewedCircle(e.target.value || null)}>
                {circle.circles!.map((x, i) => <option key={x.id} value={x.id}>{`circle ${i + 1} · made ${x.made_on} · ${x.learners} learner(s)`}</option>)}
              </select>
            </label>
          )}
          {!circle.circle && circle.may_make_circle && (
            <button data-testid="qep-circle-make" onClick={() => void act('/api/v1/qep/circle', 'POST', {}, 'Your circle is made.')}>Make the circle</button>
          )}
          {circle.circle && (<>
            <ul data-testid="qep-circle-learners">
              {learners.map(x => <li key={x.account} className="text-xs text-ink">{x.account} · added {x.added_on}</li>)}
            </ul>
            <input data-testid="qep-circle-add-account" aria-label="the learner's account" value={account} onChange={e => setAccount(e.target.value)} />
            <button data-testid="qep-circle-add" onClick={() => void act('/api/v1/qep/circle/learners', 'POST', { account, ...(viewedCircle() ? { circle: viewedCircle() } : {}) }, 'The learner is added.')}>Add a learner</button>
            <select data-testid="qep-circle-assign-learner" aria-label="the learner" value={learner} onChange={e => setLearner(e.target.value)}>
              <option value="">choose a learner</option>
              {learners.map(x => <option key={x.account} value={x.account}>{x.account}</option>)}
            </select>
            <input data-testid="qep-circle-assign-passage" aria-label="the passage id" value={passage} onChange={e => setPassage(e.target.value)} />
            <textarea data-testid="qep-circle-assign-instruction" aria-label="your instruction, in your own words" value={instruction} onChange={e => setInstruction(e.target.value)} />
            <button data-testid="qep-circle-assign" onClick={() => void act('/api/v1/qep/circle/assignments', 'POST', { learner, passage, instruction: instruction || null }, 'The passage is assigned.')}>Assign the passage</button>
            <p className="text-xs text-ink-muted">{circle.facts_basis}</p>
            <ul data-testid="qep-circle-facts">
              {(circle.facts ?? []).map(f => (
                <li key={f.id} data-testid="qep-circle-fact" className="text-xs text-ink">
                  {f.learner} · {f.passage} · assigned {f.assigned_on} · opened {f.opened_on ?? 'not yet'} · marked done {f.done_on ?? 'not yet'}
                  {f.instruction && <span className="block text-ink-muted">your words: {f.instruction}</span>}
                </li>
              ))}
            </ul>
            <ul data-testid="qep-circle-shared">
              {(circle.shared_with_you ?? []).map(s => (
                <li key={s.id} className="text-xs text-ink">
                  {s.from} shared {s.what} on {s.shared_on} ({s.until_said}){s.note ? `: ${s.note}` : ''}
                  {s.recording && <a href={s.recording.read} className="ml-1 underline">the recording</a>}
                </li>
              ))}
            </ul>
          </>)}
        </section>
      )}
      {circle?.closed && <p data-testid="qep-circle-closed" className="text-xs text-ink-muted">{circle.closed.said}</p>}
      {circle?.circle && (
        <CircleCoursework key={circle.circle?.id ?? ''} learners={learners.map(x => x.account)}
          shares={(circle.shared_with_you ?? []).map(s => ({ id: s.id, from: s.from, what: s.what }))} />
      )}
      {circle?.circle && <SpotChecks key={`sc-${circle.circle?.id ?? ''}`} />}
      {circle?.as === 'learner' && circle.circle && (
        <section data-testid="qep-circle-learner" className="space-y-2">
          <p className="text-xs font-semibold text-ink-muted">your circle · educator {circle.circle?.educator}</p>
          <p className="text-xs text-ink-muted">{circle.facts_basis}</p>
          <ul data-testid="qep-circle-assignments">
            {(circle.assignments ?? []).map(a => {
              const ref = a.passage.split('/').pop() ?? '';
              return (
                <li key={a.id} data-testid="qep-circle-assignment" className="text-xs text-ink">
                  {a.passage} · assigned {a.assigned_on} · opened {a.opened_on ?? 'not yet'} · marked done {a.done_on ?? 'not yet'}
                  {a.instruction && <span className="block text-ink-muted">your educator's words: {a.instruction}</span>}
                  <button data-testid="qep-circle-open" onClick={() => { void act(`/api/v1/qep/circle/assignments/${a.id}/opened`, 'POST'); onPractise(ref); }}>Open the passage</button>
                  {!a.done_on && <button data-testid="qep-circle-done" onClick={() => void act(`/api/v1/qep/circle/assignments/${a.id}/done`, 'POST', undefined, 'Marked done.')}>Mark done</button>}
                  {a.practise_again && <button data-testid="qep-circle-practise-again" onClick={() => onPractise(a.practise_again!.ref)}>Practise again</button>}
                  <button data-testid="qep-circle-share-facts" onClick={() => void act('/api/v1/qep/circle/shares', 'POST', { what: 'facts', assignment: a.id }, 'Shared with your educator.')}>Share these facts</button>
                </li>
              );
            })}
          </ul>
          <textarea data-testid="qep-circle-share-note" aria-label="a note for your educator" value={shareNote} onChange={e => setShareNote(e.target.value)} />
          <button data-testid="qep-circle-share-note-send" onClick={() => void act('/api/v1/qep/circle/shares', 'POST', { what: 'note', note: shareNote }, 'Shared with your educator.')}>Share this note with your educator</button>
          <p data-testid="qep-circle-recording-said" className="text-xs text-ink-muted">{circle.recording_said}</p>
          <ul data-testid="qep-circle-shares">
            {(circle.shares ?? []).map(s => (
              <li key={s.id} className="text-xs text-ink">
                {s.what} shared with {s.with} on {s.shared_on} · {s.until_said}
                <button data-testid="qep-circle-stop" onClick={() => void act(`/api/v1/qep/circle/shares/${s.id}`, 'DELETE', undefined, 'You stopped sharing it.')}>Stop sharing</button>
              </li>
            ))}
          </ul>
          <button data-testid="qep-circle-leave" onClick={() => void act('/api/v1/qep/circle/leave', 'POST', undefined, 'You left the circle.')}>Leave the circle</button>
        </section>
      )}
      {notes && (
        <section data-testid="qep-notes" className="space-y-2">
          <p className="text-xs font-semibold text-ink-muted">your private notes · only you read them</p>
          <input data-testid="qep-note-passage" aria-label="the passage id" value={notePassage} onChange={e => setNotePassage(e.target.value)} />
          <textarea data-testid="qep-note-text" aria-label="your note" value={noteText} onChange={e => setNoteText(e.target.value)} />
          <button data-testid="qep-note-pin" onClick={() => void act('/api/v1/qep/notes', 'POST', { passage: notePassage, note: noteText }, 'Your note is pinned.')}>Pin the note</button>
          <ul>
            {notes.map(n => (
              <li key={n.id} data-testid="qep-note" className="text-xs text-ink">
                {n.passage} · {n.pinned_on} · {n.note}
                <button data-testid="qep-note-delete" onClick={() => setAsking(n.id)}>Delete</button>
                {asking === n.id && (
                  <AskPerson question="Delete this note?" kind="confirmation"
                    options={[
                      { id: 'delete', label: 'Delete it', differs: 'the note is removed from this platform',
                        undo: 'it cannot be undone: nothing is kept to restore it' },
                      { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
                    ]}
                    typeBack={{ optionId: 'delete', text: NOTE_WORDS, label: `Type "${NOTE_WORDS}" to delete it` }}
                    onChoose={id => { setAsking(null); if (id === 'delete') void act(`/api/v1/qep/notes/${n.id}?confirm=${encodeURIComponent(NOTE_WORDS)}`, 'DELETE', undefined, 'Your note is deleted.'); }} />
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
};
