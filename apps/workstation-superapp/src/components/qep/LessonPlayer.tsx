import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { ArabicLabel, passageWords } from './ArabicLabel';
import { VerseText } from './VerseText';
import { ReferencePlayer } from './ReferencePlayer';
import { Articulation } from '../immersive/Articulation';   // W1918 (P6.9) - where each letter is said, offered here (held)
import { getPrefs } from '../../lib/userPrefs';   // G49 (FU-2878) - the person's pacing, read here
import { ScreenFontNote } from './ScreenFontNote';   // G184

//  W1906 (P6.3 clause 3) - THE LESSON PLAYER. Everything drawn is the server's answer (GET /api/v1/qep/player/{id};
//  religious_domain/authored_lessons/player.py): a learner is played only the version a scholar on the roster approved,
//  on an open track, part by part in the server's order - the objective, each passage, the tradition, the lesson, the
//  worked example or the reference audio, the activity, and the video or "no licensed video" - and each part carries
//  its text equivalent, drawn beside it. A review account also sees the draft in a reviewer view, banded "draft, not
//  approved by a scholar". A passage is named by its number: its Arabic is drawn from the verified source text by that
//  number (aria-hidden, its label just before it: no synthesised voice reads it) and the named rendering beside it;
//  nothing here types, composes or voices Arabic. Audio plays only where the server says its row permits it, through
//  the one reference player (fetched per request, nothing kept). Every control is a button or a link, reached by Tab.
export type Part = { part: string; text?: string | null; said?: string; text_equivalent: string; ref?: string;
  verse?: string; words?: string | null; source?: string; rendering?: string; permitted?: boolean; refused?: string;
  licensed?: boolean; row?: string };
export type Played = { id: string; version: number; track: string; track_name: string; parts: Part[]; approved?: string;
  newer?: string; marked?: string; band?: string; author: string };
type Answer = { lesson: Played | null; draft?: Played; drafts_basis?: string; basis: string };
type Ayah = { text_arabic: string; credit?: string; edition?: string };
type Rendering = { translation_text: string; label?: string; credit?: string };

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

const Passage: React.FC<{ p: Part; audio: boolean }> = ({ p, audio }) => {
  const [ayah, setAyah] = useState<Ayah | null>(null);
  const [rendering, setRendering] = useState<Rendering | null>(null);
  const [err, setErr] = useState('');
  useEffect(() => {
    let live = true;
    if (p.source) apiJson<Ayah>(p.source).then(a => { if (live) setAyah(a); }).catch(e => { if (live) setErr(said(e)); });
    if (p.rendering) apiJson<Rendering>(p.rendering).then(r => { if (live) setRendering(r); })
      .catch(e => { if (live) setRendering({ translation_text: `The rendering could not be read: ${said(e)}` }); });
    return () => { live = false; };
  }, [p.source, p.rendering]);
  return (
    <div data-testid="player-passage">
      <p className="text-xs text-ink-muted">{passageWords(p.verse ?? '')}{p.words ? `, words ${p.words}` : ''}</p>
      {ayah && (
        <>
          <ArabicLabel passage={passageWords(p.verse ?? '')} />
          <p aria-hidden="true" lang="ar" dir="rtl" className="text-lg text-white leading-verse font-arabic verse-text"><VerseText text={ayah.text_arabic} /></p>
          {ayah.credit && <p className="text-xs text-ink-muted">{ayah.credit}</p>}
          <ScreenFontNote />
        </>
      )}
      {err && <p data-testid="player-passage-err" className="text-xs text-warn">{err}</p>}
      {rendering && <p data-testid="player-rendering" className="text-xs text-ink-secondary">{rendering.translation_text}
        <span className="text-xs text-ink-muted"> ({rendering.label ?? 'a rendering of the meanings'})</span></p>}
      {audio && p.verse && <ReferencePlayer verseRef={p.verse} shownWords={ayah ? ayah.text_arabic.trim().split(/\s+/) : null} />}
    </div>
  );
};

const PartView: React.FC<{ p: Part; audio: string[] }> = ({ p, audio }) => (
  <li data-testid="player-part" data-part={p.part} className="space-y-1">
    <h5 className="text-xs font-semibold text-ink-muted">{p.part}</h5>
    {p.part === 'passage' ? <Passage p={p} audio={!!p.verse && audio.includes(p.verse)} /> : (
      <>
        {p.text && <p className="text-xs text-ink-secondary whitespace-pre-line">{p.text}</p>}
        {p.said && <p className="text-xs text-ink-muted">{p.said}</p>}
        {p.refused && <p data-testid="player-audio-refused" className="text-xs text-warn">{p.refused}</p>}
      </>
    )}
    <p data-testid="player-text-equivalent" className="text-xs text-ink-muted">Text equivalent: {p.text_equivalent}</p>
  </li>
);

//  a permitted audio part sits with its passage: the reference player is drawn under that passage only (and under no
//  other), so the audio part itself draws its text equivalent and the server's sentence only
const audioVerses = (l: Played) => l.parts.filter(p => p.part === 'audio' && p.permitted === true && p.verse).map(p => String(p.verse));

//  G49 (FU-2878) - THE PACING THE PERSON CHOSE (lib/userPrefs.ts, worked out in Settings from what they stated, G47's
//  W1903): "unhurried" plays a lesson one part at a time, each after "Next part"; anything else (or none) shows every
//  part at once, as before. Read from the person's own preferences in this browser, never inferred.
export const pacingNow = (): 'unhurried' | 'standard' =>
  (getPrefs() as { pacing?: string }).pacing === 'unhurried' ? 'unhurried' : 'standard';

export const PlayedLesson: React.FC<{ l: Played; draft?: boolean; pacing?: 'unhurried' | 'standard' }> = ({ l, draft, pacing = 'standard' }) => {
  const [upTo, setUpTo] = useState(0);
  useEffect(() => { setUpTo(0); }, [l.id, l.version]);
  const parts = pacing === 'unhurried' ? l.parts.slice(0, upTo + 1) : l.parts;
  const body = (
    <>
      {draft && <p data-testid="player-draft-band" className="text-xs font-bold text-warn">{l.band} · {l.marked}</p>}
      <p className="text-xs text-ink-muted">{l.track_name} · version {l.version} · {l.author}</p>
      {l.approved && <p data-testid="player-approved" className="text-xs text-ink-muted">{l.approved}</p>}
      {l.newer && <p className="text-xs text-warn">{l.newer}</p>}
      <ol className="space-y-2">{parts.map((p, i) => <PartView key={`${p.part}-${i}`} p={p} audio={audioVerses(l)} />)}</ol>
      {pacing === 'unhurried' && upTo < l.parts.length - 1 && (
        <button type="button" data-testid="player-next-part" onClick={() => setUpTo(n => n + 1)} className="text-xs underline">
          Next part ({upTo + 2} of {l.parts.length})
        </button>
      )}
    </>
  );
  return draft
    ? <article data-testid="player-draft" aria-label="Draft, a reviewer view" className="p-2 rounded border border-amber-700/60 space-y-2">{body}</article>
    : <article data-testid="player-lesson" aria-label="Lesson" className="p-2 rounded border border-subtle space-y-2">{body}</article>;
};

//  G49 (W1907, P6.3 clause 4) - THE LESSON'S QUIZ: the server's answer (GET /api/v1/qep/lesson-quizzes/{id}), shown
//  only in a version a scholar approved, never with its key; a choice per question, checked by the server against the
//  approved key and said question by question with the server's sentence that it says nothing about recitation. A
//  verse in a question is drawn from the verified source text by its number (the passage view above), never typed.
type QuizQ = { n: number; prompt: string; choices: string[]; passage?: string; source?: string; rendering?: string };
type QuizAnswer = { quiz: { version: number; questions: QuizQ[]; approved: string; said: string } | null; said: string;
  withheld?: string; draft?: { version: number; questions: QuizQ[]; marked: string; band?: string } };
type Checked = { each: { n: number; matches_key: boolean }[]; said: string; kept_said: string };

const Quiz: React.FC<{ lessonId: string }> = ({ lessonId }) => {
  const [q, setQ] = useState<QuizAnswer | null>(null);
  const [chosen, setChosen] = useState<Record<number, number>>({});
  const [checked, setChecked] = useState<Checked | null>(null);
  const [err, setErr] = useState('');
  useEffect(() => {
    let live = true;
    setQ(null); setChosen({}); setChecked(null); setErr('');
    apiJson<QuizAnswer>(`/api/v1/qep/lesson-quizzes/${lessonId}`).then(a => { if (live) setQ(a); })
      .catch(e => { if (live) setErr(e instanceof ApiError && e.status === 404 ? '' : said(e)); });
    return () => { live = false; };
  }, [lessonId]);
  const quiz = q?.quiz;
  const send = async () => {
    if (!quiz) return;
    setErr('');
    try {
      setChecked(await apiJson<Checked>(`/api/v1/qep/lesson-quizzes/${lessonId}/answers`, { method: 'POST',
        body: { version: quiz.version, answers: quiz.questions.map(x => chosen[x.n] ?? -1) } }));
    } catch (e) { setErr(said(e)); }
  };
  if (!q && !err) return null;
  return (
    <section data-testid="lesson-quiz" aria-label="The lesson's quiz" className="space-y-2">
      <h5 className="text-xs font-semibold text-ink-muted">quiz</h5>
      <p data-testid="lesson-quiz-said" className="text-xs text-ink-muted">{q?.said}</p>
      {q?.withheld && !quiz && <p data-testid="lesson-quiz-withheld" className="text-xs text-ink-muted">{q.withheld}</p>}
      {quiz && (
        <>
          <p className="text-xs text-ink-muted">{quiz.approved}</p>
          <ol className="space-y-2">
            {quiz.questions.map(x => (
              <li key={x.n} data-testid="lesson-quiz-question">
                {x.passage && <Passage p={{ part: 'passage', verse: x.passage, source: x.source, rendering: x.rendering, text_equivalent: '' }} audio={false} />}
                <fieldset>
                  <legend className="text-xs text-ink-secondary">{x.n}. {x.prompt}</legend>
                  {x.choices.map((c, i) => (
                    <label key={i} className="block text-xs text-ink-secondary">
                      <input type="radio" name={`q-${lessonId}-${x.n}`} checked={chosen[x.n] === i}
                        onChange={() => setChosen({ ...chosen, [x.n]: i })} /> {c}
                    </label>
                  ))}
                </fieldset>
                {checked && <p data-testid="lesson-quiz-each" className="text-xs text-ink-secondary">
                  {checked.each.find(e => e.n === x.n)?.matches_key ? 'Matches the key a scholar approved.' : 'Does not match the key a scholar approved.'}
                </p>}
              </li>
            ))}
          </ol>
          <button type="button" data-testid="lesson-quiz-send" onClick={() => void send()} className="text-xs underline">Check my answers</button>
        </>
      )}
      {q?.draft && (
        <div data-testid="lesson-quiz-draft" aria-label="Draft, a reviewer view" className="p-2 rounded border border-amber-700/60">
          <p className="text-xs font-bold text-warn">{q.draft.band} · {q.draft.marked}</p>
          <ol>{q.draft.questions.map(x => <li key={x.n} className="text-xs text-ink-secondary">{x.n}. {x.prompt} ({x.choices.join(' / ')})</li>)}</ol>
        </div>
      )}
      {checked && <p role="status" data-testid="lesson-quiz-result" className="text-xs text-warn">{checked.said} {checked.kept_said}</p>}
      {err && <p data-testid="lesson-quiz-err" className="text-xs text-ink-muted">{err}</p>}
    </section>
  );
};

//  G49 (W1907, P6.3 clause 8) - THE LEARNER'S OWN BADGES, read after they finish a lesson (GET /api/v1/qep/badges, held:
//  shown only where the server answers): each names a fact they recorded, none is for recitation, none is compared.
const Badges: React.FC<{ asked: number }> = ({ asked }) => {
  const [b, setB] = useState<{ badges: { badge: string; of: string; on: string }[]; said: string } | null>(null);
  useEffect(() => {
    if (!asked) return undefined;
    let live = true;
    apiJson<{ badges: { badge: string; of: string; on: string }[]; said: string }>('/api/v1/qep/badges')
      .then(a => { if (live) setB(a); }).catch(() => { if (live) setB(null); });
    return () => { live = false; };
  }, [asked]);
  if (!b) return null;
  return (
    <section data-testid="lesson-badges" aria-label="Your badges" className="space-y-1">
      <HoldMark id="H61" />
      <p className="text-xs text-ink-muted">{b.said}</p>
      <ul>{b.badges.map(x => <li key={`${x.badge}-${x.of}`} className="text-xs text-ink-secondary">{x.badge} · {x.of} · {x.on}</li>)}</ul>
    </section>
  );
};

export const LessonPlayer: React.FC<{ lessonId: string; onClose?: () => void }> = ({ lessonId, onClose }) => {
  const [pacing] = useState(pacingNow);
  const [asked, setAsked] = useState(0);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [err, setErr] = useState('');
  const [msg, setMsg] = useState('');
  useEffect(() => {
    let live = true;
    setAnswer(null); setErr(''); setMsg('');
    apiJson<Answer>(`/api/v1/qep/player/${lessonId}`).then(a => { if (live) setAnswer(a); })
      .catch(e => { if (live) setErr(said(e)); });
    return () => { live = false; };
  }, [lessonId]);
  const finish = async () => {
    setMsg('');
    try {
      const r = await apiJson<{ said: string }>(`/api/v1/qep/player/${lessonId}/completion`, { method: 'POST' });
      setMsg(r.said);
      setAsked(n => n + 1);
    } catch (e) { setMsg(said(e)); }
  };
  return (
    <section data-testid="lesson-player" aria-label="Lesson player" className="space-y-2">
      <HoldMark id="H37" />
      {err && <p data-testid="lesson-player-err" className="text-xs text-ink-muted">{err}</p>}
      {answer?.lesson && (
        <>
          <PlayedLesson l={answer.lesson} pacing={pacing} />
          <button type="button" data-testid="lesson-player-finish" onClick={() => void finish()}
            className="text-xs underline">I finished this lesson's activity</button>
        </>
      )}
      {answer?.draft && (
        <>
          <p className="text-xs text-ink-muted">{answer.drafts_basis}</p>
          <PlayedLesson l={answer.draft} draft />
        </>
      )}
      {(answer?.lesson || answer?.draft) && <Articulation compact />}{/* W1918 - offered beside a lesson, never a recording or a score */}
      {msg && <p role="status" data-testid="lesson-player-msg" className="text-xs text-warn">{msg}</p>}
      {(answer?.lesson || answer?.draft) && <Quiz lessonId={lessonId} />}
      <Badges asked={asked} />
      {onClose && <button type="button" data-testid="lesson-player-close" onClick={onClose} className="text-xs underline">Close the lesson</button>}
    </section>
  );
};

export default LessonPlayer;
