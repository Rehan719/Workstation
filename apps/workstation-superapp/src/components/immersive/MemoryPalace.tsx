import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { IMMERSIVE_HELD, PALACE_ROUTE, readImmersive, type ImmersiveHold, type PalaceAnswer, type WalkStep } from '../../lib/immersive';
import { ArabicLabel, passageWords } from '../qep/ArabicLabel';
import { VerseText } from '../qep/VerseText';
import { NOT_CONFIRMED, SourceCredit } from '../qep/QuotedText';
import { Scene, type SceneDescription } from './Scene';
import { ScreenFontNote } from '../qep/ScreenFontNote';   // G184

//  W1918 (P6.9 clause 4) - THE MEMORY PALACE: the learner's own private scene of fixed rooms and places (loci), where
//  they place the passages they memorise, by number only (a surah and an ayah range), and walk through it in order.
//  Everything drawn is the server's answer (GET/POST /api/v1/qep/immersive/palace, PUT and DELETE of a place;
//  religious_domain/immersive/palace.py). A verse is shown only in the verified dataset's bytes at its id, as the server
//  sends them (aria-hidden, its label just before it: no synthesised voice reads it); nothing here types, composes or
//  voices Arabic. The scene module draws the palace (a flat plan and its text equivalent always - the places and their
//  passages as a list - and a 3D view where the browser has WebGL). "A memory aid, not a hifz certification": the
//  server's sentence, shown with it. Held (hold H16) and a signed-in learner's own: with no sign-in nothing is asked.

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

export function palaceScene(a: PalaceAnswer): SceneDescription {
  const rooms = a.rooms.map(r => ({
    id: `room:${r.id}`, label: `Room: ${r.name}`, kind: 'room' as const,
    flat: { x: r.flat.x, y: r.flat.y, w: r.flat.w, h: r.flat.h },
    at: [((r.flat.x + r.flat.w / 2) - 100) / 20, -0.6, 0] as [number, number, number],
  }));
  const places = a.walk.map(s => ({
    id: s.locus_id, label: `${s.room_name}, ${s.name}`, says: s.passage ? s.passage.said : 'nothing placed here',
    kind: 'locus' as const, flat: s.flat, at: s.at, emphasis: !!s.passage,
  }));
  return {
    id: 'memory-palace', title: 'Your memory palace', summary: `${a.walk.length} places in ${a.rooms.length} rooms, walked in order. ${a.said}.`,
    objects: [...places, ...rooms], stops: places.map(p => p.id), viewBox: '0 0 200 160',
  };
}

//  G187 review 2 - a verse of the pinned file is never drawn without its publisher's credit, notice and link
const Verses: React.FC<{ s: WalkStep; source: PalaceAnswer['source'] }> = ({ s, source }) => (
  <div data-testid="memory-palace-verses" className="space-y-1">
    {(s.verses ?? []).map(v => (
      <div key={v.ref} data-testid="memory-palace-verse">
        <p className="text-xs text-ink-muted">{passageWords(v.ref)}</p>
        {v.text_arabic
          ? (<><ArabicLabel passage={passageWords(v.ref)} />
            <p aria-hidden="true" lang="ar" dir="rtl" className="text-lg text-white leading-verse font-arabic verse-text"><VerseText text={v.text_arabic} /></p>
            <p data-testid="memory-palace-not-confirmed" className="text-xs text-warn">{v.confirmed || v.not_confirmed || NOT_CONFIRMED}</p></>)
          : <p className="text-xs text-ink-muted">{v.said}</p>}
      </div>
    ))}
    {(s.verses ?? []).some(v => v.text_arabic) && <ScreenFontNote />}
    {source && (s.verses ?? []).some(v => v.text_arabic) && <p data-testid="memory-palace-source" className="text-xs text-ink-muted"><SourceCredit source={source} /></p>}
  </div>
);

export const MemoryPalace: React.FC<{ signedIn: boolean }> = ({ signedIn }) => {
  const [hold, setHold] = useState<ImmersiveHold | null>(null);
  const [answer, setAnswer] = useState<PalaceAnswer | null>(null);
  const [err, setErr] = useState('');
  const [chosen, setChosen] = useState<string | null>(null);
  const [walking, setWalking] = useState(false);
  const [form, setForm] = useState({ surah: '', from: '', to: '' });
  useEffect(() => {
    if (!signedIn) return undefined;
    let live = true;
    void readImmersive().then(h => {
      if (!live) return;
      setHold(h);
      if (h.open) apiJson<PalaceAnswer>(PALACE_ROUTE).then(a => { if (live) setAnswer(a); }).catch(e => { if (live) setErr(said(e)); });
    });
    return () => { live = false; };
  }, [signedIn]);
  if (!signedIn) return null;
  const h = hold ?? IMMERSIVE_HELD;
  const act = async (fn: () => Promise<PalaceAnswer>) => {
    setErr('');
    try { setAnswer(await fn()); } catch (e) { setErr(said(e)); }
  };
  const id = answer?.palace?.palace_id ?? '';
  const step = answer?.walk.find(s => s.locus_id === chosen) ?? null;
  const at = answer ? answer.walk.findIndex(s => s.locus_id === chosen) : -1;
  const go = (k: number) => { if (answer && answer.walk[k]) setChosen(answer.walk[k].locus_id); };
  const place = () => act(() => apiJson<PalaceAnswer>(`${PALACE_ROUTE}/${id}/loci/${chosen}`, {
    method: 'PUT', body: { surah: Number(form.surah), ayah_from: Number(form.from), ayah_to: Number(form.to || form.from) } }));
  return (
    <section data-testid="memory-palace" aria-label="Your memory palace" className="mt-3 p-2 rounded border border-subtle space-y-2">
      <HoldMark id="H16" />
      {hold && !h.open && <p data-testid="memory-palace-held" className="text-xs text-ink-muted">{h.said}</p>}
      {h.open && <p className="text-xs text-ink-muted">{h.said}</p>}
      {answer && <p data-testid="memory-palace-said" className="text-xs text-ink-secondary">{answer.said}</p>}
      {err && <p role="alert" data-testid="memory-palace-err" className="text-xs text-warn">{err}</p>}
      {answer && !answer.palace && (
        <button type="button" data-testid="memory-palace-make" onClick={() => void act(() => apiJson<PalaceAnswer>(PALACE_ROUTE, { method: 'POST' }))}
          className="text-xs underline text-ink-secondary">Make my memory palace</button>
      )}
      {answer && answer.palace && (
        <>
          <div className="flex flex-wrap gap-2">
            <button type="button" data-testid="memory-palace-walk" onClick={() => { setWalking(true); go(0); }}
              className="text-xs underline text-ink-secondary">Walk the palace in order</button>
            {walking && (
              <>
                <button type="button" data-testid="memory-palace-prev" disabled={at <= 0} onClick={() => go(at - 1)}
                  className="text-xs underline text-ink-secondary">Previous place</button>
                <button type="button" data-testid="memory-palace-next" disabled={at >= answer.walk.length - 1} onClick={() => go(at + 1)}
                  className="text-xs underline text-ink-secondary">Next place</button>
              </>
            )}
          </div>
          <Scene scene={palaceScene(answer)} selected={chosen} onSelect={setChosen}>
            {step && (
              <div data-testid="memory-palace-place" className="space-y-1">
                <p className="text-xs text-ink-secondary">Place {step.step}: {step.room_name}, {step.name}. {step.passage ? step.passage.said : 'Nothing is placed here.'}</p>
                {step.passage && <Verses s={step} source={answer.source} />}
                <fieldset className="flex flex-wrap items-end gap-1 text-xs text-ink-secondary">
                  <legend className="text-xs text-ink-muted">Place a passage here, by its numbers</legend>
                  <label>Surah <input data-testid="palace-surah" type="number" min={1} max={114} value={form.surah}
                    onChange={e => setForm({ ...form, surah: e.target.value })} className="w-14 bg-surface border border-subtle rounded px-1" /></label>
                  <label>From ayah <input data-testid="palace-from" type="number" min={1} value={form.from}
                    onChange={e => setForm({ ...form, from: e.target.value })} className="w-14 bg-surface border border-subtle rounded px-1" /></label>
                  <label>To ayah <input data-testid="palace-to" type="number" min={1} value={form.to}
                    onChange={e => setForm({ ...form, to: e.target.value })} className="w-14 bg-surface border border-subtle rounded px-1" /></label>
                  <button type="button" data-testid="memory-palace-put" onClick={() => void place()} className="underline">Place it here</button>
                  {step.passage && (
                    <button type="button" data-testid="memory-palace-clear" className="underline"
                      onClick={() => void act(() => apiJson<PalaceAnswer>(`${PALACE_ROUTE}/${id}/loci/${step.locus_id}`, { method: 'DELETE' }))}>
                      Clear this place</button>
                  )}
                </fieldset>
              </div>
            )}
          </Scene>
        </>
      )}
    </section>
  );
};

export default MemoryPalace;
