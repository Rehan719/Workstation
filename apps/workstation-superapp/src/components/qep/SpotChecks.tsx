import React, { useEffect, useState } from 'react';
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { AiLabel, aiLabelOf, type AiLabelBlock } from './AiLabel';
import { withCircle } from './circleFound';

//  FU-2936 (round G81; P6.16 clause 4) - A TEACHER'S OPTIONAL SPOT-CHECK, inside the teaching circle. A learner may keep one
//  recitation scoring result for their teacher (KeepForTeacher, beside the result, only once they tick the sentence the
//  server gives); the teacher of their circle may look at it and say, in their own words, whether they agree. What the
//  teacher writes is shown with their name and the day. Nothing waits for it and it changes no finding: the server says
//  so (basis) and this page draws no state of a result as cleared or not. Everything drawn is the server's
//  (religious_domain/circle_extras/spot_checks.py), under the one AI label; without the label no finding is drawn.
export type KeptFinding = { rule: string; label: string; word: number; from_ms: number; to_ms: number; confidence: number; calibrated: boolean };
export type KeptResult = { id: string; verse: string; made_on: string; kept_on: string; learner?: string; findings: KeptFinding[];
  assessed_said?: string; spot_check: null | { teacher: string; on: string; says: string; words: string }; said: string };
type View = { as: 'educator' | 'learner'; kept_results: KeptResult[]; says: Record<string, string>; basis: string; ai_label: AiLabelBlock };
export type ForYourTeacher = { verse: string; made_on: string; scope_version: number; findings: unknown[]; seal: string; consent_said: string };

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

export const SpotChecks: React.FC = () => {
  const [view, setView] = useState<View | null>(null);
  const [msg, setMsg] = useState('');
  const [says, setSays] = useState<Record<string, string>>({});
  const [words, setWords] = useState<Record<string, string>>({});

  const load = async () => {
    try { setView(await apiJson<View>(withCircle('/api/v1/qep/circle/kept-results'))); }
    catch { setView(null); }                               // held, or no circle: nothing is drawn
  };
  useEffect(() => { void load(); }, []);
  const act = async (url: string, method: 'POST' | 'DELETE', body: unknown, done: string) => {
    setMsg('');
    try { await apiJson(url, { method, body }); setMsg(done); await load(); }
    catch (e) { setMsg(said(e)); }
  };

  if (!view || (view.kept_results.length === 0 && !msg)) return null;
  return (
    <section data-testid="qep-spot-checks" className="space-y-1">
      <p className="text-xs font-semibold text-ink-muted">{view.as === 'educator' ? 'results your learners kept for you to look at, if you wish' : 'results you kept for your teacher'}</p>
      <p data-testid="qep-spot-basis" className="text-xs text-ink-muted">{view.basis}</p>
      <AiLabel block={aiLabelOf(view)} />
      {msg && <p role="status" data-testid="qep-spot-msg" className="text-xs text-warn">{msg}</p>}
      {aiLabelOf(view) && (
        <ul>
          {view.kept_results.map(k => (
            <li key={k.id} data-testid="qep-kept-result" className="text-xs text-ink space-y-1">
              <span className="block">{k.learner ? `${k.learner} · ` : ''}verse {k.verse} · scored {k.made_on} · kept {k.kept_on}</span>
              <ul>
                {k.findings.map((f, i) => (
                  <li key={`${f.rule}-${f.word}-${i}`} className="text-ink-secondary">word {f.word}, {(f.from_ms / 1000).toFixed(2)}-{(f.to_ms / 1000).toFixed(2)} s: {f.label}, confidence {f.confidence.toFixed(2)}{f.calibrated ? '' : ', not calibrated'}</li>
                ))}
              </ul>
              <span data-testid="qep-kept-assessed" className="block text-ink-muted">{k.assessed_said || 'Not assessed: the answer did not say which rules were assessed.'}</span>
              <span data-testid="qep-kept-looked" className="block text-ink-muted">{k.said}</span>
              {k.spot_check && <span data-testid="qep-spot-check" className="block">{k.spot_check.teacher}, {k.spot_check.on}: {k.spot_check.says}. "{k.spot_check.words}"</span>}
              {view.as === 'learner' && (
                <button type="button" data-testid="qep-kept-remove" onClick={() => void act(`/api/v1/qep/circle/kept-results/${k.id}`, 'DELETE', undefined, 'Removed: your teacher no longer sees it.')}>Remove it</button>
              )}
              {view.as === 'educator' && (
                <span className="block">
                  <select data-testid="qep-spot-says" aria-label={`what you say of the result for ${k.verse}`} value={says[k.id] ?? ''} onChange={e => setSays({ ...says, [k.id]: e.target.value })}>
                    <option value="">choose what you say</option>
                    {Object.entries(view.says).map(([v, w]) => <option key={v} value={v}>{w}</option>)}
                  </select>
                  <textarea data-testid="qep-spot-words" aria-label="your own words to the learner" value={words[k.id] ?? ''} onChange={e => setWords({ ...words, [k.id]: e.target.value })} />
                  <button type="button" data-testid="qep-spot-send" disabled={!says[k.id] || !(words[k.id] ?? '').trim()}
                    onClick={() => void act(`/api/v1/qep/circle/kept-results/${k.id}/spot-check`, 'POST', { says: says[k.id], words: words[k.id] }, 'Shown to your learner with your name and the day.')}>Write my spot-check</button>
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
};

/** Beside one scoring result: the learner's own choice to keep its findings for their teacher. Off until they tick it. */
export const KeepForTeacher: React.FC<{ offered: ForYourTeacher }> = ({ offered }) => {
  const [yes, setYes] = useState(false);
  const [msg, setMsg] = useState('');
  const [kept, setKept] = useState(false);
  const keep = async () => {
    setMsg('');
    const { consent_said: _shown, ...result } = offered;
    try {
      await apiJson('/api/v1/qep/circle/kept-results', { method: 'POST', body: { result, consent: yes } });
      setKept(true); setMsg('Kept. Your teacher may look at it, and does not have to; you find it, and can remove it, in your circle.');
    } catch (e) { setMsg(said(e)); }
  };
  return (
    <div data-testid="recitation-keep" className="mt-1 text-xs text-ink-secondary">
      <label className="block"><input type="checkbox" data-testid="recitation-keep-consent" checked={yes} disabled={kept} onChange={e => setYes(e.target.checked)} /> {offered.consent_said}</label>
      <button type="button" data-testid="recitation-keep-send" disabled={!yes || kept} onClick={() => void keep()}
        className="mt-1 text-xs font-black uppercase px-2 py-0.5 rounded border border-aura/40 text-accent disabled:opacity-40">Keep for my teacher</button>
      {msg && <p role="status" data-testid="recitation-keep-msg" className="text-xs text-ink-muted">{msg}</p>}
    </div>
  );
};

export default SpotChecks;
