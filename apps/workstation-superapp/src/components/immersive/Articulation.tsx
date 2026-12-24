import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import {
  ARTICULATION_ROUTE, IMMERSIVE_HELD, glyphOf, readImmersive,
  type ArticulationAnswer, type ImmersiveHold, type Letter, type Teaching,
} from '../../lib/immersive';
import { Scene, type SceneDescription } from './Scene';
import { useListening } from '../../lib/listening';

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
//  Review 2 - and it is CLOSED while a recording is made or a take is held, or a recitation score is sent or shown,
//  anywhere on the page (lib/listening.ts): the studio holds the recorder and the scoring further down, so the view
//  draws only CLOSED_SAID until both have stopped, and nothing of a letter's teaching meanwhile.

//  the authored placeholder figure: a plain side view of a head facing left, in the 200 x 160 plane of the letters' file
export const HEAD_OUTLINE = 'M 150 152 L 150 122 C 162 100 166 70 152 44 C 138 20 100 8 72 16 C 46 24 32 42 30 60 '
  + 'L 18 80 L 27 84 L 24 91 L 31 95 L 27 103 C 31 112 40 116 52 116 L 60 132 L 60 152';

export const CLOSED_SAID = 'This view is closed while you record yourself, keep a take, or a recitation score is shown: it teaches where a letter is said and never sits beside an assessment. It opens again when the recording is discarded and the score is gone.';

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

/** A letter's teaching as a scene: its group(s) as regions, its point(s), the camera stopping at its own point first. */
export function teachingScene(l: Letter, t: Teaching, label: string | null): SceneDescription {
  const own = t.point.id;
  const points = t.figure.points.map(p => ({
    //  review 1 - only the approved form's words: the letter's own point says its text, another point (the nasal passage
    //  of mim and nun) only its approved name; the page adds no teaching words of its own
    id: `point:${p.id}`, label: p.name, says: p.id === own ? t.text : undefined, kind: 'point' as const,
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
      <p data-testid="articulation-draft-band" className="text-xs font-bold text-warn">{t.band}</p>
      {/* review 2 - a draft is shown as an AI build session's, never as a person's or an approved text, with the question
          it leaves open for the scholar (the server's words) */}
      <p data-testid="articulation-draft-by" className="text-xs text-warn">Drafted by {t.drafted_by ?? 'an AI build session (not said by the server)'}</p>
      {t.for_the_scholar && <p data-testid="articulation-draft-question" className="text-xs text-ink-muted">For the scholar: {t.for_the_scholar}</p>}
      <p data-testid="articulation-draft-text" className="text-xs text-ink-secondary">{t.text}</p>
      <Scene scene={teachingScene(l, t, label)} />
    </article>
  ) : (
    <article data-testid="articulation-teaching" aria-label={`Where ${l.name} is said`} className="p-2 rounded border border-subtle space-y-1">
      <p data-testid="articulation-approved-text" className="text-xs text-ink-secondary">{t.text}</p>
      {l.approved && <p data-testid="articulation-approved" className="text-xs text-ink-muted">{l.approved}</p>}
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
  const listening = useListening();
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
  if (listening) {
    return <p data-testid="articulation-closed" role="status" className="text-xs text-ink-muted">{CLOSED_SAID}</p>;
  }
  if (!asked) {
    return (
      <button type="button" data-testid="articulation-open" onClick={() => setAsked(true)} className="text-xs underline text-ink-secondary">
        Where each letter is said (articulation)
      </button>
    );
  }
  const h = hold ?? IMMERSIVE_HELD;
  return (
    <section data-testid="articulation" aria-label="Where each letter is said" className="mt-2 space-y-2">
      <HoldMark id="H16" />
      {hold && !h.open && <p data-testid="articulation-held" className="text-xs text-ink-muted">{h.said}</p>}
      {h.open && <p className="text-xs text-ink-muted">{h.said}</p>}
      {err && <p data-testid="articulation-err" className="text-xs text-warn">{err}</p>}
      {answer && (
        <>
          <p data-testid="articulation-said" className="text-xs text-ink-muted">{answer.said}</p>
          <ul aria-label="The letters" className="flex flex-wrap gap-1">
            {answer.letters.map(l => (
              <li key={l.letter_id}>
                <button type="button" data-testid="articulation-letter" data-letter={l.letter_id} aria-pressed={l.letter_id === chosen}
                  onClick={() => setChosen(l.letter_id)}
                  className={`px-1.5 py-0.5 rounded border text-xs ${l.letter_id === chosen ? 'border-amber-400 text-warn' : 'border-subtle text-ink-secondary'}`}>
                  <span aria-hidden="true" lang="ar" dir="rtl" className="font-arabic text-sm">{glyphOf(l.code_point)}</span>
                  <span className="ms-1">{l.name}</span>
                </button>
              </li>
            ))}
          </ul>
          {letter && letter.teaching && <TeachingView l={letter} t={letter.teaching} label={label} />}
          {letter && !letter.teaching && (
            <p data-testid="articulation-withheld" className="text-xs text-ink-muted">{letter.withheld}</p>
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
