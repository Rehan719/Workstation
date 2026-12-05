import React, { useEffect, useState } from 'react';
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import {
  ARTICULATION_ROUTE, IMMERSIVE_HELD, glyphOf, readImmersive,
  type ArticulationAnswer, type ImmersiveHold, type Letter, type Teaching,
} from '../../lib/immersive';
import { Scene, type SceneDescription } from './Scene';

//  W1918 (P6.9 clauses 2 and 3) - THE ARTICULATION VIEW OF EACH LETTER. Everything drawn is the server's answer (GET
//  /api/v1/qep/immersive/articulation; religious_domain/immersive/articulation.py): the 28 letters, each glyph built from
//  its code point (aria-hidden, its name beside it for a screen reader: no Arabic is typed here); a letter's teaching -
//  its articulation point, the point's group, a short text and the figure - only in the exact form a scholar on the
//  roster approved. A review account also sees each form not approved, in a reviewer view banded "draft, not approved by
//  a scholar". The figure is drawn by the scene module (a flat view and a text equivalent always; a 3D view where the
//  browser has WebGL) from an authored placeholder model, labelled as one until a supplied model's row exists.
//  TEACH, NEVER ASSESS: this view never listens, records or scores and says nothing about the learner; it is never
//  mounted beside a recording or a recitation score (the lesson player and the studio only). Held (hold H16): the
//  server's answer decides; a held answer draws only its sentence.

//  the authored placeholder figure: a plain side view of a head facing left, in the 200 x 160 plane of the letters' file
export const HEAD_OUTLINE = 'M 150 152 L 150 122 C 162 100 166 70 152 44 C 138 20 100 8 72 16 C 46 24 32 42 30 60 '
  + 'L 18 80 L 27 84 L 24 91 L 31 95 L 27 103 C 31 112 40 116 52 116 L 60 132 L 60 152';

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

/** A letter's teaching as a scene: its group(s) as regions, its point(s), the camera stopping at its own point first. */
export function teachingScene(l: Letter, t: Teaching, label: string | null): SceneDescription {
  const own = t.point.id;
  const points = t.figure.points.map(p => ({
    id: `point:${p.id}`, label: p.name, says: p.id === own ? t.text : 'its nasal sound', kind: 'point' as const,
    flat: { x: p.flat.x, y: p.flat.y }, at: p.at, emphasis: p.id === own,
  }));
  const groups = t.figure.groups.map(g => ({
    id: `group:${g.id}`, label: `The group: ${g.name}`, kind: 'region' as const,
    flat: { x: g.flat.cx, y: g.flat.cy, rx: g.flat.rx, ry: g.flat.ry }, at: g.at,
  }));
  return {
    id: `articulation-${l.letter_id}`, title: `Where ${l.name} is said`,
    summary: `${l.name}: ${t.point.name}.`, objects: [...points, ...groups],
    stops: [...points.map(p => p.id), ...groups.map(g => g.id)], outline: HEAD_OUTLINE, viewBox: '0 0 200 160', label,
  };
}

const TeachingView: React.FC<{ l: Letter; t: Teaching; label: string | null; draft?: boolean }> = ({ l, t, label, draft }) => (
  draft ? (
    <article data-testid="articulation-draft" aria-label="Draft, a reviewer view" className="p-2 rounded border border-amber-700/60 space-y-1">
      <p data-testid="articulation-draft-band" className="text-[8px] font-bold text-amber-300">{t.band}</p>
      <p data-testid="articulation-draft-text" className="text-[11px] text-slate-200">{t.text}</p>
      <Scene scene={teachingScene(l, t, label)} />
    </article>
  ) : (
    <article data-testid="articulation-teaching" aria-label={`Where ${l.name} is said`} className="p-2 rounded border border-slate-800 space-y-1">
      <p data-testid="articulation-approved-text" className="text-[11px] text-slate-200">{t.text}</p>
      {l.approved && <p data-testid="articulation-approved" className="text-[8px] text-slate-500">{l.approved}</p>}
      <Scene scene={teachingScene(l, t, label)} />
    </article>
  )
);

export const Articulation: React.FC<{ compact?: boolean }> = ({ compact }) => {
  const [asked, setAsked] = useState(!compact);
  const [hold, setHold] = useState<ImmersiveHold | null>(null);
  const [answer, setAnswer] = useState<ArticulationAnswer | null>(null);
  const [err, setErr] = useState('');
  const [chosen, setChosen] = useState<string | null>(null);
  useEffect(() => {
    if (!asked) return undefined;
    let live = true;
    void readImmersive().then(h => {
      if (!live) return;
      setHold(h);
      if (h.open) {
        apiJson<ArticulationAnswer>(ARTICULATION_ROUTE).then(a => { if (live) setAnswer(a); })
          .catch(e => { if (live) setErr(said(e)); });
      }
    });
    return () => { live = false; };
  }, [asked]);
  const letter = answer?.letters.find(l => l.letter_id === chosen) ?? null;
  const label = answer?.figure?.placeholder ? (answer.figure.said ?? null) : null;
  if (!asked) {
    return (
      <button type="button" data-testid="articulation-open" onClick={() => setAsked(true)} className="text-[10px] underline text-slate-300">
        Where each letter is said (articulation)
      </button>
    );
  }
  const h = hold ?? IMMERSIVE_HELD;
  return (
    <section data-testid="articulation" aria-label="Where each letter is said" className="mt-2 space-y-2">
      {hold && !h.open && <p data-testid="articulation-held" className="text-[9px] text-slate-400">{h.said}</p>}
      {h.open && <p className="text-[8px] text-slate-500">{h.said}</p>}
      {err && <p data-testid="articulation-err" className="text-[10px] text-amber-300">{err}</p>}
      {answer && (
        <>
          <p data-testid="articulation-said" className="text-[10px] text-slate-400">{answer.said}</p>
          <ul aria-label="The letters" className="flex flex-wrap gap-1">
            {answer.letters.map(l => (
              <li key={l.letter_id}>
                <button type="button" data-testid="articulation-letter" data-letter={l.letter_id} aria-pressed={l.letter_id === chosen}
                  onClick={() => setChosen(l.letter_id)}
                  className={`px-1.5 py-0.5 rounded border text-[10px] ${l.letter_id === chosen ? 'border-amber-400 text-amber-300' : 'border-slate-700 text-slate-300'}`}>
                  <span aria-hidden="true" lang="ar" dir="rtl" className="font-arabic text-sm">{glyphOf(l.code_point)}</span>
                  <span className="ms-1">{l.name}</span>
                </button>
              </li>
            ))}
          </ul>
          {letter && letter.teaching && <TeachingView l={letter} t={letter.teaching} label={label} />}
          {letter && !letter.teaching && (
            <p data-testid="articulation-withheld" className="text-[10px] text-slate-400">{letter.withheld}</p>
          )}
          {letter && !letter.teaching && answer.review_view && letter.draft && (
            <TeachingView l={letter} t={letter.draft} label={label} draft />
          )}
        </>
      )}
    </section>
  );
};

export default Articulation;
