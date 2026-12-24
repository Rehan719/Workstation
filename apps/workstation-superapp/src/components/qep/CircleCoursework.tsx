import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { bodyWithCircle, withCircle } from './circleFound';   // G51 (FU-2906, FU-2907) - the circle being viewed

//  G49 (W1909, P6.5 clauses 1 and 3) - TEACHING BEYOND THE FIRST SLICE, inside the teaching circle (hold H28), and the
//  circle's effort board (hold H12). Everything drawn is the server's answer for the account signed in
//  (religious_domain/circle_extras/coursework.py and board.py): the educator assigns a lesson or its quiz (by the
//  lesson's id: only one a scholar approved is taken), posts an announcement and writes feedback on what a learner
//  shared - written words only, never a grade (no control here offers one); a learner sees their own assignments, the
//  announcements and the feedback written to them, and chooses whether to be on the circle's board. The board is
//  shown only where the server shows it: adults only, private to the circle, effort as dated facts, never a recitation
//  score, no badge or streak on it. Nothing here listens, records or scores.
type LessonAssignment = { id: string; lesson: string; quiz: boolean; instruction: string | null; assigned_on: string;
  done_on: string | null; learner?: string; open?: string };
type Coursework = { as: 'educator' | 'learner'; circle: string; lesson_assignments: LessonAssignment[];
  announcements: { id: string; text: string; posted_on: string }[];
  feedback: { id: string; share: string; text: string; written_on: string; learner?: string }[]; feedback_basis: string;
  basis: string };
type Board = { as: string; on: boolean; board: { learner: string; done_this_week: number }[] | null; said: string;
  week_of?: string };

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

export const CircleCoursework: React.FC<{ learners: string[]; shares: { id: string; from?: string; what: string }[] }> = ({ learners, shares }) => {
  const [cw, setCw] = useState<Coursework | null>(null);
  const [board, setBoard] = useState<Board | null>(null);
  const [boardHeld, setBoardHeld] = useState('');
  const [msg, setMsg] = useState('');
  const [learner, setLearner] = useState('');
  const [lesson, setLesson] = useState('');
  const [quiz, setQuiz] = useState(false);
  const [text, setText] = useState('');
  const [fb, setFb] = useState<Record<string, string>>({});

  const load = async () => {
    try { setCw(await apiJson<Coursework>(withCircle('/api/v1/qep/circle/coursework'))); } catch { setCw(null); }
    try { setBoard(await apiJson<Board>(withCircle('/api/v1/qep/circle/board'))); setBoardHeld(''); }
    catch (e) { setBoard(null); setBoardHeld(said(e)); }
  };
  useEffect(() => { void load(); }, []);

  const act = async (url: string, body: unknown, done: string) => {
    setMsg('');
    try { await apiJson(url, { method: 'POST', body }); setMsg(done); await load(); }
    catch (e) { setMsg(said(e)); }
  };

  if (!cw) return null;
  return (
    <section data-testid="qep-coursework" className="space-y-2">
      <p className="text-[9px] font-black uppercase tracking-widest text-ink-muted">lessons, announcements and feedback</p>
      <p className="text-[10px] text-ink-muted">{cw.basis}</p>
      {msg && <p role="status" data-testid="qep-coursework-msg" className="text-[10px] text-ink font-bold">{msg}</p>}
      <ul data-testid="qep-announcements">
        {cw.announcements.map(a => <li key={a.id} className="text-[10px] text-ink">{a.posted_on} · {a.text}</li>)}
      </ul>
      {cw.as === 'educator' && (
        <div data-testid="qep-coursework-educator" className="space-y-1">
          <textarea data-testid="qep-announce-text" aria-label="an announcement, in your own words" value={text} onChange={e => setText(e.target.value)} />
          <button type="button" data-testid="qep-announce" onClick={() => void act('/api/v1/qep/circle/announcements', bodyWithCircle({ text }), 'Announced to your circle.')}>Post the announcement</button>
          <select data-testid="qep-la-learner" aria-label="the learner" value={learner} onChange={e => setLearner(e.target.value)}>
            <option value="">choose a learner</option>
            {learners.map(x => <option key={x} value={x}>{x}</option>)}
          </select>
          <input data-testid="qep-la-lesson" aria-label="the lesson's id" value={lesson} onChange={e => setLesson(e.target.value)} />
          <label className="text-[10px] text-ink"><input type="checkbox" checked={quiz} onChange={e => setQuiz(e.target.checked)} /> its quiz</label>
          <button type="button" data-testid="qep-la-assign" onClick={() => void act('/api/v1/qep/circle/lesson-assignments', { learner, lesson, quiz }, 'Assigned.')}>Assign the lesson</button>
          <ul>
            {shares.map(s => (
              <li key={s.id} className="text-[10px] text-ink">
                {s.from} shared {s.what}
                <textarea data-testid="qep-feedback-text" aria-label="written feedback, in your own words" value={fb[s.id] ?? ''} onChange={e => setFb({ ...fb, [s.id]: e.target.value })} />
                <button type="button" data-testid="qep-feedback" onClick={() => void act(`/api/v1/qep/circle/shares/${s.id}/feedback`, { text: fb[s.id] ?? '' }, 'Your feedback is kept for that learner.')}>Write feedback</button>
              </li>
            ))}
          </ul>
        </div>
      )}
      <ul data-testid="qep-lesson-assignments">
        {cw.lesson_assignments.map(a => (
          <li key={a.id} data-testid="qep-lesson-assignment" className="text-[10px] text-ink">
            {a.learner ? `${a.learner} · ` : ''}{a.quiz ? 'the quiz of ' : ''}lesson {a.lesson} · assigned {a.assigned_on} · marked done {a.done_on ?? 'not yet'}
            {a.instruction && <span className="block text-ink-muted">{a.instruction}</span>}
            {cw.as === 'learner' && !a.done_on && (
              <button type="button" data-testid="qep-la-done" onClick={() => void act(`/api/v1/qep/circle/lesson-assignments/${a.id}/done`, undefined, 'Marked done.')}>Mark done</button>
            )}
          </li>
        ))}
      </ul>
      <p className="text-[10px] text-ink-muted">{cw.feedback_basis}</p>
      <ul data-testid="qep-feedback-list">
        {cw.feedback.map(f => <li key={f.id} className="text-[10px] text-ink">{f.learner ? `${f.learner} · ` : ''}{f.written_on} · {f.text}</li>)}
      </ul>
      <div data-testid="qep-board" className="space-y-1">
        <p className="text-[9px] font-black uppercase tracking-widest text-ink-muted">the circle's board</p>
        {boardHeld && <p data-testid="qep-board-held" className="text-[10px] text-ink-muted">{boardHeld}</p>}
        {board && <HoldMark id="H12" />}
        {board && <p data-testid="qep-board-said" className="text-[10px] text-ink-muted">{board.said}</p>}
        {board?.board && (
          <ol data-testid="qep-board-rows">
            {board.board.map(r => <li key={r.learner} className="text-[10px] text-ink">{r.learner} · {r.done_this_week} marked done this week</li>)}
          </ol>
        )}
        {board && board.as === 'learner' && (
          <button type="button" data-testid="qep-board-choose" onClick={() => void act('/api/v1/qep/circle/board', { on: !board.on }, board.on ? 'You left the board.' : 'You are on the board.')}>
            {board.on ? 'Leave the board' : 'Be on the board'}
          </button>
        )}
      </div>
    </section>
  );
};

export default CircleCoursework;
