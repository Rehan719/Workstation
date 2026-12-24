import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { AiLabel, aiLabelOf } from './AiLabel';
import { QuotedText } from './QuotedText';

//  G54 (W1954, W1955; P6.17) - AI ASK-A-SCHOLAR, mounted once in the Quran studio. Everything drawn is the server's
//  answer (religious_domain/ask_scholar): what it does and never does, the corpus by register row and each answer
//  type's calibration; for a question, one of: a person's own case refused with the way to a local scholar; an answer
//  type not shown (not calibrated); a draft blocked (with why, never its text); or the answer, each sentence with the
//  ids of the sources it cites (a passage named only by reference, drawn by W1956's renderer, QuotedText), the sources
//  in full, and the one label (AiLabel). An answer without its label draws no sentence (fails closed). Nothing here
//  writes or edits a sentence. Built, held from the public, ON for review-access accounts (hold H22): a held answer
//  draws only its sentence. Colours are the app's palette classes, drawn for the light theme (the default) and dark.
type Corpus = { kind: string; row: string; used: boolean; said: string };
type Cal = { name: string; shown: boolean; said: string };
type About = { what: string; never: string; spot_check: string; corpus: Corpus[]; calibration: Record<string, Cal>;
  most_question: number; delivered?: string };
type Sentence = { text: string; cites: string[] };
type Source = { id: string; kind: string; row: string; verse: string; text: string; credit: string };
type ScholarRoute = { heading: string; steps: string[]; this_platform: string };
type Answer = { shown: boolean; blocked: boolean; refused: string | null; said: string; why?: string[];
  sentences: Sentence[]; sources: Source[]; scholar_route?: ScholarRoute; answer_id: string | null;
  calibration?: { shown: boolean; said: string } };

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

export const AskAScholarAI: React.FC<{ signedIn: boolean }> = ({ signedIn }) => {
  const [about, setAbout] = useState<About | null>(null);
  const [held, setHeld] = useState('');
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!signedIn) return;
    let live = true;
    apiJson<About>('/api/v1/qep/ask-scholar-ai')
      .then(a => { if (live) { setAbout(a); setHeld(''); } })
      .catch(e => { if (live) { setAbout(null); setHeld(said(e)); } });
    return () => { live = false; };
  }, [signedIn]);

  const ask = async () => {
    setBusy(true); setMsg(''); setAnswer(null);
    try { setAnswer(await apiJson<Answer>('/api/v1/qep/ask-scholar-ai', { method: 'POST', body: { question } })); }
    catch (e) { setMsg(said(e)); }
    setBusy(false);
  };

  if (!signedIn) return null;
  const block = answer ? aiLabelOf(answer) : null;
  return (
    <section data-testid="ask-scholar-ai" aria-label="AI Ask-a-Scholar" className="space-y-2 p-2 rounded border border-slate-800">
      <HoldMark id="H22" />
      <h3 className="text-[11px] font-bold text-slate-200">AI Ask-a-Scholar</h3>
      {held && <p data-testid="ask-scholar-ai-held" className="text-[10px] text-slate-400">{held}</p>}
      {about && (
        <>
          {about.delivered && <p data-testid="ask-scholar-ai-delivered" className="text-[10px] text-amber-300">{about.delivered}</p>}
          <p data-testid="ask-scholar-ai-what" className="text-[10px] text-slate-300">{about.what}</p>
          <p data-testid="ask-scholar-ai-never" className="text-[9px] text-slate-500">{about.never}</p>
          <details className="text-[9px] text-slate-400">
            <summary>Sources it may use, and its calibration</summary>
            <ul data-testid="ask-scholar-ai-corpus">
              {about.corpus.map(c => <li key={c.row}>{c.row}: {c.said}</li>)}
            </ul>
            <ul data-testid="ask-scholar-ai-calibration">
              {Object.entries(about.calibration).map(([k, c]) => <li key={k}>{c.name}: {c.said}</li>)}
            </ul>
          </details>
          <form className="flex gap-2 items-end" onSubmit={e => { e.preventDefault(); void ask(); }}>
            <label className="text-[10px] text-slate-300 flex-1">Your question
              <input data-testid="ask-scholar-ai-question" value={question} maxLength={about.most_question}
                onChange={e => setQuestion(e.target.value)} className="w-full bg-transparent border border-slate-800 rounded px-1" />
            </label>
            <button type="submit" data-testid="ask-scholar-ai-ask" disabled={busy || !question.trim()}
              className="text-[10px] underline">Ask</button>
          </form>
        </>
      )}
      {answer && (
        <div data-testid="ask-scholar-ai-answer">
          <p role="status" data-testid="ask-scholar-ai-said" className="text-[10px] text-slate-300">{answer.said}</p>
          {answer.scholar_route && (
            <div data-testid="ask-scholar-ai-scholar-route" className="text-[10px] text-slate-300">
              <p className="font-bold">{answer.scholar_route.heading}</p>
              <ul className="list-disc pl-4">{answer.scholar_route.steps.map(x => <li key={x}>{x}</li>)}</ul>
              <p className="text-slate-400">{answer.scholar_route.this_platform}</p>
            </div>
          )}
          {answer.why && answer.why.length > 0 && (
            <ul data-testid="ask-scholar-ai-why" className="text-[9px] text-amber-300 list-disc pl-4">
              {answer.why.map(w => <li key={w}>{w}</li>)}
            </ul>
          )}
          {answer.shown && block && (
            <>
              <ol data-testid="ask-scholar-ai-sentences" className="text-[11px] text-slate-200 space-y-1">
                {answer.sentences.map((s, i) => (
                  <li key={i}><QuotedText text={s.text} /> <span className="text-[9px] text-slate-400">[{s.cites.join(', ')}]</span></li>
                ))}
              </ol>
              <ul data-testid="ask-scholar-ai-sources" className="text-[9px] text-slate-300">
                {answer.sources.map(s => (
                  <li key={s.id}><span className="font-bold">{s.id}</span> ({s.row}): {s.text} <span className="text-slate-500">{s.credit}</span></li>
                ))}
              </ul>
            </>
          )}
          {answer.shown && !block ? <AiLabel block={null} /> : (block && <AiLabel block={block} />)}
        </div>
      )}
      {msg && <p role="alert" data-testid="ask-scholar-ai-msg" className="text-[9px] text-amber-300">{msg}</p>}
    </section>
  );
};

export default AskAScholarAI;
