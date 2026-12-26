import React, { useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { errorMessage } from '../../lib/api';
import { assessedSaid, sendTake, type ScoringHold, type ScoringResult } from '../../lib/recitationScoring';
import { AiLabel, aiLabelOf } from './AiLabel';   // W1953 (P6.16 clause 4) - the one AI-generated label, on every result
import { KeepForTeacher } from './SpotChecks';   // G81 - the learner's choice to keep a result for their teacher
import { useMarkListening } from '../../lib/listening';   // W1918 review 2 - a teaching view closes while a score is sent or shown

//  W1951 (P6.16 clauses 1-2) - RECITATION SCORING, beside the recorder, for the verse under review. Drawn only where the
//  server's answer opens the hold (the Owner's review accounts; held from the public, never a child's account). It says
//  the stated scope and everything not assessed; it sends the take the learner recorded in this tab only when they
//  press Send, once; it shows each finding by rule, word number, time and confidence, each "not calibrated", under the
//  server's sentences: no teacher has reviewed it (a draft, not to be relied on), nothing was kept, own recitation only.
//  No overall mark, no rank and no comparison is drawn, and no Arabic: a word is named by its number in the verse.
//  W1953 (P6.16 clause 4; merged round G53): the one label (AiLabel) above the scope and above every result, with its
//  scope, confidence and sources; a result that comes without its label draws no finding (the page fails closed).
export const RecitationScoring: React.FC<{ verseRef: string; take: Blob | null; hold: ScoringHold }> = ({ verseRef, take, hold }) => {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ScoringResult | null>(null);
  const [refusal, setRefusal] = useState('');
  useMarkListening(hold.open && (busy || result !== null));   // W1918 review 2 - a take sent, or its findings shown
  if (!hold.open) return null;
  const send = async () => {
    if (!take || busy) return;
    setBusy(true); setRefusal(''); setResult(null);
    try {
      setResult(await sendTake(verseRef, take));
    } catch (e) {
      setRefusal(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const sec = (ms: number) => (ms / 1000).toFixed(2);
  return (
    <section data-testid="recitation-scoring" aria-label="Recitation scoring, held from the public" className="mt-2 p-2 rounded-lg border border-warn/30 bg-overlay/60">
      <HoldMark id="H21" />
      <p data-testid="recitation-scoring-band" className="text-xs font-semibold text-warn">{hold.said}</p>
      {aiLabelOf(hold) && <AiLabel block={aiLabelOf(hold)} />}
      {/* review 1 (G53) - the scope answer is drawn only under its label too: without the block it draws no scope */}
      {hold.scope && !aiLabelOf(hold) && <AiLabel block={null} />}
      {hold.scope && aiLabelOf(hold) && (
        <div data-testid="recitation-scoring-scope" className="mt-1 text-xs text-ink-muted">
          <p>Version {hold.scope.scope_version} listens for these rules, and shows one only once it is calibrated: {hold.scope.assessed.map(r => r.label).join('; ')}.</p>
          <p data-testid="recitation-scoring-not-assessed">{hold.scope.not_assessed_said}</p>
          <p className="text-ink-muted">{hold.scope.wording_review}</p>
        </div>
      )}
      {hold.model && !hold.model.installed && <p data-testid="recitation-scoring-model" className="mt-1 text-xs text-warn">{hold.model.said}</p>}
      <p data-testid="recitation-scoring-teacher" className="mt-1 text-xs text-ink-secondary">{hold.teacher_said}</p>
      <p className="text-xs text-ink-muted">{hold.calibration_said} {hold.kept_said} {hold.human_recitation_said}</p>
      <button type="button" data-testid="recitation-send" onClick={() => void send()} disabled={!take || busy}
        className="mt-1 text-xs font-black uppercase px-2 py-0.5 rounded border border-accent/40 text-accent disabled:opacity-40">
        {busy ? 'Sending...' : 'Send this take for scoring'}
      </button>
      {!take && <p data-testid="recitation-no-take" className="text-xs text-ink-muted">Record yourself above first; nothing is sent until you press Send.</p>}
      {refusal && <p role="alert" data-testid="recitation-refusal" className="mt-1 text-xs text-warn">{refusal}</p>}
      {result && !aiLabelOf(result) && <AiLabel block={null} />}
      {result && aiLabelOf(result) && (
        <div data-testid="recitation-result" className="mt-1">
          <AiLabel block={aiLabelOf(result)} />
          <p data-testid="recitation-result-teacher" className="text-xs font-bold text-warn">{result.teacher_said}</p>
          {/* G167 review 2 - a rule that is not calibrated is shown to nobody: the server says it was not assessed */}
          <p data-testid="recitation-assessed" className="text-xs text-ink">{assessedSaid(result)}</p>
          {result.rules.length > 0 && <table className="mt-1 text-xs text-ink-secondary">
            <caption className="sr-only">Each rule of the stated scope for verse {result.verse}: instances, checked, findings</caption>
            <thead><tr><th scope="col">Rule</th><th scope="col">In the verse</th><th scope="col">Checked</th><th scope="col">Findings</th><th scope="col">Calibration</th></tr></thead>
            <tbody>
              {result.rules.map(r => (
                <tr key={r.rule} data-testid="recitation-rule"><td>{r.label}</td><td>{r.instances}</td><td>{r.checked}</td><td>{r.findings}{r.not_checked ? ` (${r.not_checked})` : ''}</td>
                  <td data-testid="recitation-rule-calibration">{r.calibrated === true ? '' : 'Not calibrated. '}{r.calibration_said ?? 'Not calibrated: the server did not say.'}{r.for_the_scholar ? ` ${r.for_the_scholar} instance(s) here wait for a scholar's reading and are never calibrated.` : ''}</td></tr>
              ))}
            </tbody>
          </table>}
          <ul>
            {result.findings.map((f, i) => (
              <li key={`${f.rule}-${f.word}-${f.from_ms}-${i}`} data-testid="recitation-finding" className="text-xs text-ink-secondary">
                Word {f.word}, {sec(f.from_ms)}-{sec(f.to_ms)} s: {f.said} Confidence {f.confidence.toFixed(2)}{f.calibrated === true ? '' : ', not calibrated'}.
              </li>
            ))}
          </ul>
          <p className="text-xs text-ink-muted">{result.not_assessed_said} {result.kept_said}</p>
          {result.for_your_teacher && <KeepForTeacher key={result.for_your_teacher.seal} offered={result.for_your_teacher} />}
        </div>
      )}
    </section>
  );
};

export default RecitationScoring;
