import React, { useEffect, useState } from 'react';
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { ArabicLabel, passageWords } from './ArabicLabel';
import { ReferencePlayer } from './ReferencePlayer';
import { Articulation } from '../immersive/Articulation';   // W1918 (P6.9) - where each letter is said, offered here (held)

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
      <p className="text-[9px] text-slate-500">{passageWords(p.verse ?? '')}{p.words ? `, words ${p.words}` : ''}</p>
      {ayah && (
        <>
          <ArabicLabel passage={passageWords(p.verse ?? '')} />
          <p aria-hidden="true" lang="ar" dir="rtl" className="text-lg text-white leading-loose font-arabic">{ayah.text_arabic}</p>
          {ayah.credit && <p className="text-[8px] text-slate-500">{ayah.credit}</p>}
        </>
      )}
      {err && <p data-testid="player-passage-err" className="text-[9px] text-amber-300">{err}</p>}
      {rendering && <p data-testid="player-rendering" className="text-[10px] text-slate-300">{rendering.translation_text}
        <span className="text-[8px] text-slate-500"> ({rendering.label ?? 'a rendering of the meanings'})</span></p>}
      {audio && p.verse && <ReferencePlayer verseRef={p.verse} shownWords={ayah ? ayah.text_arabic.trim().split(/\s+/) : null} />}
    </div>
  );
};

const PartView: React.FC<{ p: Part; audio: string[] }> = ({ p, audio }) => (
  <li data-testid="player-part" data-part={p.part} className="space-y-1">
    <h5 className="text-[9px] font-black uppercase tracking-widest text-slate-500">{p.part}</h5>
    {p.part === 'passage' ? <Passage p={p} audio={!!p.verse && audio.includes(p.verse)} /> : (
      <>
        {p.text && <p className="text-[11px] text-slate-200 whitespace-pre-line">{p.text}</p>}
        {p.said && <p className="text-[10px] text-slate-400">{p.said}</p>}
        {p.refused && <p data-testid="player-audio-refused" className="text-[10px] text-amber-300">{p.refused}</p>}
      </>
    )}
    <p data-testid="player-text-equivalent" className="text-[9px] text-slate-500">Text equivalent: {p.text_equivalent}</p>
  </li>
);

//  a permitted audio part sits with its passage: the reference player is drawn under that passage only (and under no
//  other), so the audio part itself draws its text equivalent and the server's sentence only
const audioVerses = (l: Played) => l.parts.filter(p => p.part === 'audio' && p.permitted === true && p.verse).map(p => String(p.verse));

export const PlayedLesson: React.FC<{ l: Played; draft?: boolean }> = ({ l, draft }) => {
  const body = (
    <>
      {draft && <p data-testid="player-draft-band" className="text-[8px] font-bold text-amber-300">{l.band} · {l.marked}</p>}
      <p className="text-[9px] text-slate-500">{l.track_name} · version {l.version} · {l.author}</p>
      {l.approved && <p data-testid="player-approved" className="text-[8px] text-slate-500">{l.approved}</p>}
      {l.newer && <p className="text-[8px] text-amber-300/90">{l.newer}</p>}
      <ol className="space-y-2">{l.parts.map((p, i) => <PartView key={`${p.part}-${i}`} p={p} audio={audioVerses(l)} />)}</ol>
    </>
  );
  return draft
    ? <article data-testid="player-draft" aria-label="Draft, a reviewer view" className="p-2 rounded border border-amber-700/60 space-y-2">{body}</article>
    : <article data-testid="player-lesson" aria-label="Lesson" className="p-2 rounded border border-slate-800 space-y-2">{body}</article>;
};

export const LessonPlayer: React.FC<{ lessonId: string; onClose?: () => void }> = ({ lessonId, onClose }) => {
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
    } catch (e) { setMsg(said(e)); }
  };
  return (
    <section data-testid="lesson-player" aria-label="Lesson player" className="space-y-2">
      {err && <p data-testid="lesson-player-err" className="text-[10px] text-slate-400">{err}</p>}
      {answer?.lesson && (
        <>
          <PlayedLesson l={answer.lesson} />
          <button type="button" data-testid="lesson-player-finish" onClick={() => void finish()}
            className="text-[10px] underline">I finished this lesson's activity</button>
        </>
      )}
      {answer?.draft && (
        <>
          <p className="text-[9px] text-slate-500">{answer.drafts_basis}</p>
          <PlayedLesson l={answer.draft} draft />
        </>
      )}
      {(answer?.lesson || answer?.draft) && <Articulation compact />}{/* W1918 - offered beside a lesson, never a recording or a score */}
      {msg && <p role="status" data-testid="lesson-player-msg" className="text-[10px] text-amber-300">{msg}</p>}
      {onClose && <button type="button" data-testid="lesson-player-close" onClick={onClose} className="text-[10px] underline">Close the lesson</button>}
    </section>
  );
};

export default LessonPlayer;
