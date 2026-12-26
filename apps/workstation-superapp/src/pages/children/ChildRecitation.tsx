import React, { useState } from 'react';
import { ApiError } from '../../lib/api';
import { type ChildScore, sendChildTake } from '../../lib/recitationScoring';
import { HearYourself } from '../../components/HearYourself';
import { AiLabel, aiLabelOf } from '../../components/qep/AiLabel';

// G158 (FU-2938; P6.16 clause 5) - THE CHILD'S RECORDER. Drawn by child mode only where the server's answer carries its
// words, which it does only while the child's form is ready: the guardian's switch on, the acoustic model installed and
// a rule calibrated against qualified teachers' marks. Until then nothing here is drawn and no microphone is asked for.
// The child records with their grown-up beside them (the box is ticked first; taking the tick away drops the take),
// names the verse, and sends the one take when they press Send. The tips come back in a child's words under the one
// AI-generated label; an answer without its label draws no tip. No mark, count, confidence figure or comparison.
export interface RecorderWords {
  grown_up: string; first: string; chapter: string; verse: string; said: string; send: string; sending: string; failed: string;
}

const box = 'w-24 rounded-xl p-2 bg-surface text-ink border border-subtle';

export const ChildRecitation: React.FC<{ words: RecorderWords }> = ({ words }) => {
  const [here, setHere] = useState(false);
  const [chapter, setChapter] = useState('');
  const [verse, setVerse] = useState('');
  const [take, setTake] = useState<Blob | null>(null);
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<ChildScore | null>(null);
  const [failed, setFailed] = useState('');
  const named = /^\d{1,3}$/.test(chapter) && /^\d{1,3}$/.test(verse);
  const again = () => { setAnswer(null); setFailed(''); };
  const send = async () => {
    if (!take || !named || !here || busy) return;
    setBusy(true); again();
    try { setAnswer(await sendChildTake(`${Number(chapter)}:${Number(verse)}`, take)); }
    catch (e) { setFailed(e instanceof ApiError ? e.detail : words.failed); }
    finally { setBusy(false); }
  };
  const label = answer ? aiLabelOf(answer) : null;
  return (
    <div data-testid="child-recitation" className="space-y-3">
      <p className="text-base text-ink">{words.first}</p>
      <label className="flex items-center gap-2 text-base text-ink">
        <input type="checkbox" data-testid="child-grown-up" checked={here} className="w-5 h-5"
          onChange={e => { setHere(e.target.checked); if (!e.target.checked) { setTake(null); again(); } }} />
        {words.grown_up}
      </label>
      {here && (
        <>
          <div className="flex gap-4">
            <label className="text-base text-ink">{words.chapter}
              <input data-testid="child-chapter" inputMode="numeric" value={chapter} className={`block ${box}`}
                onChange={e => { setChapter(e.target.value.trim()); again(); }} />
            </label>
            <label className="text-base text-ink">{words.verse}
              <input data-testid="child-verse" inputMode="numeric" value={verse} className={`block ${box}`}
                onChange={e => { setVerse(e.target.value.trim()); again(); }} />
            </label>
          </div>
          <HearYourself said={words.said} onTake={t => { setTake(t); again(); }} />
          <button type="button" data-testid="child-send" disabled={!take || !named || busy} onClick={() => { void send(); }}
            className="px-4 py-2 rounded-xl bg-accent text-accent-ink text-base font-bold disabled:opacity-40">{busy ? words.sending : words.send}</button>
        </>
      )}
      {failed && <p role="alert" data-testid="child-recitation-failed" className="text-base text-ink">{failed}</p>}
      {answer && !label && <AiLabel block={null} child />}
      {answer && label && (
        <div data-testid="child-tips" role="status" className="space-y-2">
          <AiLabel block={label} child />
          {answer.said && <p data-testid="child-tips-said" className="text-base text-ink">{answer.said}</p>}
          <ul className="list-disc ml-5 text-base text-ink">{(answer.tips ?? []).map(t => <li key={t}>{t}</li>)}</ul>
          {answer.scored && !(answer.said ?? '').includes('kept') && <p className="text-sm text-ink-secondary">{answer.kept_said}</p>}
        </div>
      )}
    </div>
  );
};

export default ChildRecitation;
