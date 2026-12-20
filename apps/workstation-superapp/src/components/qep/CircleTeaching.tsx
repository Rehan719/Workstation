import React, { useEffect, useState } from 'react';
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { AskPerson } from '../AskPerson';   // G58 (FU-2703) - a delete asked by its words typed back
import { NOTE_WORDS } from '../../lib/deleteWords';
import { bodyWithCircle, circleAsks, circleFoundNow, useCircleFound, useViewedCircle, withCircle } from './circleFound';   // W2407 first-impression pass (D2)

//  W1828 (merged round M44; P5.17 clause 4) - THE EDUCATOR'S NOTE PINNED TO A WORD, AND THE EDUCATOR'S ATTESTATION, on
//  the Quran platform's studio beside the teaching circle (built, held from the public, ON for the Owner's review
//  accounts). Everything drawn is the server's answer for the account signed in (religious_domain/circle_extras):
//  the educator pins a note to a word of a passage they assigned, by the word's number (never a typed word), and
//  records an attestation under their own name, shown with the platform's sentence around it and "not shown to the
//  learner until a scholar has reviewed this wording" while that wording waits; the learner reads the notes pinned for
//  them beside the passage and may delete one from their view, and sees an attestation only once its wording is
//  reviewed. Nothing here scores, ranks, marks a mistake or judges a recitation.
type WordNote = { id: string; assignment: string; passage: string; word: number; note: string; pinned_on: string;
  from?: string; learner?: string };
type Attestation = { id: string; learner?: string; educator?: string; attested: string; attested_on: string;
  recorded_on?: string; wording: string; said: string; shown_to_learner?: boolean };
type Teaching = { as: 'educator' | 'learner'; word_notes: WordNote[]; attestations: Attestation[];
  assignments?: { id: string; learner: string; passage: string }[]; wording?: string; basis: string };

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

export const CircleTeaching: React.FC<{ signedIn: boolean }> = ({ signedIn }) => {
  const [t, setT] = useState<Teaching | null>(null);
  const [asking, setAsking] = useState<string | null>(null);   // G58 (FU-2703)
  const [held, setHeld] = useState('');
  const [msg, setMsg] = useState('');
  const [assignment, setAssignment] = useState('');
  const [word, setWord] = useState('1');
  const [note, setNote] = useState('');
  const [learner, setLearner] = useState('');
  const [attested, setAttested] = useState('');
  const [on, setOn] = useState('');

  const load = async () => {
    try { setT(await apiJson<Teaching>(withCircle('/api/v1/qep/circle/teaching'))); setHeld(''); }
    catch (e) {
      setT(null);
      //  no circle for this account (404) draws nothing; a hold or a refusal is said in the server's words
      setHeld(e instanceof ApiError && e.status === 404 ? '' : said(e));
    }
  };
  //  W2407 (D2) - asked once the circle's read is known, never for an account in no circle (circleFound.ts)
  const circle = useCircleFound();
  const picked = useViewedCircle();   // G51 (FU-2906, FU-2907) - the circle being viewed
  useEffect(() => { if (signedIn && circleAsks(circleFoundNow())) void load(); }, [signedIn, circle, picked]);

  const act = async (url: string, method: 'POST' | 'DELETE', body?: unknown, done?: string) => {
    setMsg('');
    try { await apiJson(url, { method, body }); if (done) setMsg(done); await load(); }
    catch (e) { setMsg(said(e)); }
  };

  if (!signedIn) return null;
  if (held) return <p data-testid="qep-teaching-held" className="text-[10px] text-slate-400">{held}</p>;
  if (!t) return null;
  const learners = Array.from(new Set((t.assignments ?? []).map(a => a.learner)));

  return (
    <div data-testid="qep-teaching" className="space-y-2">
      {msg && <p role="status" data-testid="qep-teaching-msg" className="text-[10px] text-amber-300">{msg}</p>}
      <p className="text-[10px] text-slate-400">{t.basis}</p>
      {t.as === 'educator' && (
        <section data-testid="qep-teaching-educator" className="space-y-2">
          <p className="text-[9px] font-black uppercase tracking-widest text-slate-500">a note pinned to a word</p>
          <select data-testid="qep-word-note-assignment" aria-label="the assigned passage" value={assignment} onChange={e => setAssignment(e.target.value)}>
            <option value="">choose an assigned passage</option>
            {(t.assignments ?? []).map(a => <option key={a.id} value={a.id}>{a.learner} · {a.passage}</option>)}
          </select>
          <input data-testid="qep-word-note-word" type="number" min={1} aria-label="the word's number in the verse" value={word} onChange={e => setWord(e.target.value)} />
          <textarea data-testid="qep-word-note-text" aria-label="your note, in your own words" value={note} onChange={e => setNote(e.target.value)} />
          <button data-testid="qep-word-note-pin" onClick={() => void act('/api/v1/qep/circle/word-notes', 'POST', bodyWithCircle({ assignment, word: Number(word), note }), 'The note is pinned for that learner.')}>Pin the note to the word</button>
          <ul data-testid="qep-word-notes-pinned">
            {t.word_notes.map(n => (
              <li key={n.id} className="text-[10px] text-white">{n.learner} · {n.passage} · word {n.word} · {n.pinned_on}: <span className="text-slate-400">your words: {n.note}</span></li>
            ))}
          </ul>
          <p className="text-[9px] font-black uppercase tracking-widest text-slate-500">an attestation, under your own name</p>
          <select data-testid="qep-attest-learner" aria-label="the learner" value={learner} onChange={e => setLearner(e.target.value)}>
            <option value="">choose a learner</option>
            {learners.map(x => <option key={x} value={x}>{x}</option>)}
          </select>
          <textarea data-testid="qep-attest-text" aria-label="what you attest, in your own words" value={attested} onChange={e => setAttested(e.target.value)} />
          <input data-testid="qep-attest-on" aria-label="the day it was given (YYYY-MM-DD)" value={on} onChange={e => setOn(e.target.value)} />
          <button data-testid="qep-attest-record" onClick={() => void act('/api/v1/qep/circle/attestations', 'POST', bodyWithCircle({ learner, attested, on: on || null }), 'The attestation is kept under your name.')}>Record the attestation</button>
          <ul data-testid="qep-attestations-educator">
            {t.attestations.map(a => (
              <li key={a.id} data-testid="qep-attestation" className="text-[10px] text-white">
                <span className="block text-slate-400">{a.wording}</span>
                {a.learner} · {a.attested_on}: {a.attested}
                <span data-testid="qep-attestation-said" className="block text-amber-300">{a.said}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      {t.as === 'learner' && (
        <section data-testid="qep-teaching-learner" className="space-y-2">
          <p className="text-[9px] font-black uppercase tracking-widest text-slate-500">notes from your educator, beside the passage</p>
          <ul data-testid="qep-word-notes">
            {t.word_notes.map(n => (
              <li key={n.id} data-testid="qep-word-note" className="text-[10px] text-white">
                {n.passage} · word {n.word}: <span className="text-slate-400">your educator's words: {n.note}</span> ({n.from}, {n.pinned_on})
                <button data-testid="qep-word-note-delete" onClick={() => setAsking(n.id)}>Delete from my view</button>
                {asking === n.id && (
                  <AskPerson question="Delete this note?" kind="confirmation"
                    options={[
                      { id: 'delete', label: 'Delete it', differs: 'the note is removed from this platform',
                        undo: 'it cannot be undone: nothing is kept to restore it' },
                      { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
                    ]}
                    typeBack={{ optionId: 'delete', text: NOTE_WORDS, label: `Type "${NOTE_WORDS}" to delete it` }}
                    onChoose={id => { setAsking(null); if (id === 'delete') void act(`/api/v1/qep/circle/word-notes/${n.id}?confirm=${encodeURIComponent(NOTE_WORDS)}`, 'DELETE', undefined, 'The note is deleted from your view.'); }} />
                )}
              </li>
            ))}
          </ul>
          {t.attestations.length > 0 && (
            <ul data-testid="qep-attestations-learner">
              {t.attestations.map(a => (
                <li key={a.id} className="text-[10px] text-white">
                  <span className="block text-slate-400">{a.wording}</span>
                  {a.educator} · {a.attested_on}: {a.attested}
                  <span className="block text-slate-500">{a.said}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
};
