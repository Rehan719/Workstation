import React, { useEffect, useState } from 'react';
import { errorMessage } from '../../lib/api';
import { HELD, readDeviceHold, type DeviceHold } from '../../lib/deviceHold';
import { assessedSaid, readScoringHold, sendPracticeTake, SCORING_HELD, type ScoringHold, type ScoringResult } from '../../lib/recitationScoring';
import { HearYourself } from '../HearYourself';
import { AiLabel, aiLabelOf, type AiLabelBlock } from './AiLabel';

//  FU-2939 (round G81; P6.16 clause 6, X2) - AN ENTRANT'S OWN PRACTICE TAKE, in an open practice competition. The entrant
//  names a verse, records themselves with the one recorder (HearYourself: the take stays in this tab), and sends that one
//  take when they press Send. The event's own practice route asks the event's gates and recitation scoring's hold, and
//  answers this entrant only; nothing is kept, added to a judge's mark or used to list anyone. While no acoustic model
//  is installed (FU-2163) every take is answered "not assessed", in the server's words. The label is drawn above it all.
export const NOT_ASSESSED = 'Not assessed: ';

export const PracticeTake: React.FC<{ eventId: string; label: AiLabelBlock | null }> = ({ eventId, label }) => {
  const [device, setDevice] = useState<DeviceHold>(HELD);
  const [hold, setHold] = useState<ScoringHold>(SCORING_HELD);
  const [verse, setVerse] = useState('');
  const [take, setTake] = useState<Blob | null>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ScoringResult | null>(null);
  const [refusal, setRefusal] = useState('');
  useEffect(() => { void readDeviceHold().then(setDevice); void readScoringHold().then(setHold); }, []);
  if (!label) return null;                                            // no label, no practice
  if (!hold.open || !device.open) return <p data-testid="qep-practice-held" className="text-xs text-ink-muted">{hold.said || device.said || 'Practice could not be opened just now.'}</p>;
  const named = /^\d{1,3}:\d{1,3}$/.test(verse.trim());
  const send = async () => {
    if (!take || !named || busy) return;
    setBusy(true); setRefusal(''); setResult(null);
    try { setResult(await sendPracticeTake(eventId, verse.trim(), take)); }
    catch (e) { setRefusal(`${NOT_ASSESSED}${errorMessage(e)}`); }
    finally { setBusy(false); }
  };
  return (
    <div data-testid="qep-practice-take" className="space-y-1">
      <label className="block text-xs text-ink-secondary">the verse you recite, as surah:ayah
        <input data-testid="qep-practice-verse" inputMode="numeric" value={verse} onChange={e => { setVerse(e.target.value); setResult(null); setRefusal(''); }} />
      </label>
      {hold.model && !hold.model.installed && <p data-testid="qep-practice-model" className="text-xs text-warn">{hold.model.said}</p>}
      <HearYourself said={hold.hear_yourself_said ?? ''} onTake={setTake} />
      <button type="button" data-testid="qep-practice-send" disabled={!take || !named || busy} onClick={() => void send()}>{busy ? 'Sending...' : 'Check this take, for me only'}</button>
      {refusal && <p role="alert" data-testid="qep-practice-refusal" className="text-xs text-warn">{refusal}</p>}
      {result && !aiLabelOf(result) && <AiLabel block={null} />}
      {result && aiLabelOf(result) && (
        <div data-testid="qep-practice-result" className="text-xs text-ink-secondary">
          <AiLabel block={aiLabelOf(result)} />
          <p>verse {result.verse}, shown to you only.</p>
          <p data-testid="qep-practice-assessed" className="text-ink">{assessedSaid(result)}</p>
          <ul>
            {result.findings.map((f, i) => <li key={`${f.rule}-${f.word}-${i}`} data-testid="qep-practice-finding">word {f.word}: {f.said} Confidence {f.confidence.toFixed(2)}{f.calibrated === true ? '' : ', not calibrated'}.</li>)}
          </ul>
          <p className="text-ink-muted">{result.not_assessed_said} {result.kept_said}</p>
        </div>
      )}
    </div>
  );
};

export default PracticeTake;
