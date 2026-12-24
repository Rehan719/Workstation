import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { ApprovedExplanations, type Explanation } from './ExplainRequest';
import { QuotedText } from './QuotedText';

//  W1957 (P6.18 clause 3) - THE STUDY COMPANION OVER THE QUR'AN'S TEXT, mounted once in the Quran studio. A learner
//  gives a theme or question in English, or names a passage by its numbers; everything drawn is the server's answer
//  (religious_domain/study_companion). For each passage: its quote BY REFERENCE, drawn by W1956's renderer (QuotedText:
//  the licensed dataset's own bytes, or the renderer's sentence for why it is withheld); the named 1930 rendering of the
//  meanings, fetched from its own route for that verse and credited (never a translation the companion wrote); and the
//  explanations a scholar on the roster approved in their exact words, or the server's "no approved explanation yet".
//  A ruling question is answered only with where it goes (Ask a Scholar). Nothing here writes, translates or explains,
//  and nothing a model wrote is drawn but the references it chose. A held answer draws only its sentence, which says
//  what opens it. Built, held from the public, ON for review-access accounts (hold H23).
type Rendering = { edition: string; row: string; said: string; label: string };
type Passage = { reference: string; verse: string; quote: string | null; quote_withheld: string | null;
  rendering: Rendering; explanations: Explanation[]; explanation_said: string };
type ScholarRoute = { heading: string; steps: string[]; this_platform: string };
type Routed = { to: string; item: string; hold: string; built: boolean; said: string; scholar_route?: ScholarRoute };
type Answer = { asked: string; ruling: Routed | null; passages: Passage[]; said: string; never: string };
type About = { what: string; never: string; kept: string; most_question: number; delivered?: string };
type Translation = { translation_text: string; label: string; translator?: string; work?: string };

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));
const VERSE = /^(\d{1,3}):(\d{1,3})$/;

//  the named rendering for one verse, quoted from its own route (the route is built here from the verse's numbers)
const RenderingQuoted: React.FC<{ verse: string; rendering: Rendering }> = ({ verse, rendering }) => {
  const [text, setText] = useState<Translation | null>(null);
  const [msg, setMsg] = useState('');
  const m = VERSE.exec(verse);
  const url = m ? `/api/v1/qep/translation/${m[1]}/${m[2]}` : '';
  useEffect(() => {
    let live = true;
    setText(null); setMsg('');
    if (!url) return () => { live = false; };
    apiJson<Translation>(url)
      .then(t => { if (live) setText(t); })
      .catch(e => { if (live) setMsg(said(e)); });
    return () => { live = false; };
  }, [url]);
  return (
    <figure data-testid="study-companion-rendering" className="text-xs text-ink-secondary mt-1">
      {text && <blockquote data-testid="study-companion-rendering-text" className="whitespace-pre-line">{text.translation_text}</blockquote>}
      <figcaption data-testid="study-companion-rendering-credit" className="text-xs text-ink-muted">
        {text ? `${text.translator ?? ''}${text.work ? `, ${text.work}` : ''} - ${text.label}` : (msg || rendering.said)}
      </figcaption>
    </figure>
  );
};

export const StudyCompanion: React.FC<{ signedIn: boolean }> = ({ signedIn }) => {
  const [about, setAbout] = useState<About | null>(null);
  const [held, setHeld] = useState('');
  const [question, setQuestion] = useState('');
  const [passage, setPassage] = useState('');
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!signedIn) return;
    let live = true;
    apiJson<About>('/api/v1/qep/study-companion')
      .then(a => { if (live) { setAbout(a); setHeld(''); } })
      .catch(e => { if (live) { setAbout(null); setHeld(said(e)); } });
    return () => { live = false; };
  }, [signedIn]);

  const ask = async (body: { question: string } | { passage: string }) => {
    setBusy(true); setMsg(''); setAnswer(null);
    try { setAnswer(await apiJson<Answer>('/api/v1/qep/study-companion', { method: 'POST', body })); }
    catch (e) { setMsg(said(e)); }
    setBusy(false);
  };

  if (!signedIn) return null;
  return (
    <section data-testid="study-companion" aria-label="Study companion" className="space-y-2 p-2 rounded border border-subtle">
      <HoldMark id="H23" />
      <h3 className="text-xs font-bold text-ink-secondary">Study companion</h3>
      {held && <p data-testid="study-companion-held" className="text-xs text-ink-muted">{held}</p>}
      {about && (
        <>
          {about.delivered && <p data-testid="study-companion-delivered" className="text-[10px] text-amber-300">{about.delivered}</p>}
          <p data-testid="study-companion-what" className="text-xs text-ink-secondary">{about.what}</p>
          <p data-testid="study-companion-never" className="text-xs text-ink-muted">{about.never}</p>
          <form className="flex gap-2 items-end" onSubmit={e => { e.preventDefault(); void ask({ question }); }}>
            <label className="text-xs text-ink-secondary flex-1">Theme or question
              <input data-testid="study-companion-question" value={question} maxLength={about.most_question}
                onChange={e => setQuestion(e.target.value)} className="w-full bg-transparent border border-subtle rounded px-1" />
            </label>
            <button type="submit" data-testid="study-companion-ask" disabled={busy || !question.trim()}
              className="text-xs underline">Select passages</button>
          </form>
          <form className="flex gap-2 items-end" onSubmit={e => { e.preventDefault(); void ask({ passage }); }}>
            <label className="text-xs text-ink-secondary flex-1">Or a passage by its numbers (surah:ayah)
              <input data-testid="study-companion-passage" value={passage} maxLength={12}
                onChange={e => setPassage(e.target.value)} className="w-full bg-transparent border border-subtle rounded px-1" />
            </label>
            <button type="submit" data-testid="study-companion-open" disabled={busy || !passage.trim()}
              className="text-xs underline">Study this passage</button>
          </form>
        </>
      )}
      {answer && (
        <div data-testid="study-companion-answer">
          {/* review 2 (W1957): a ruling question's sentence is drawn once, with the way to a qualified scholar it points to */}
          {answer.ruling
            ? (
              <div role="status" data-testid="study-companion-ruling" className="text-xs text-warn">
                <p>{answer.ruling.said}</p>
                {answer.ruling.scholar_route && (
                  <div data-testid="study-companion-scholar-route" className="text-ink-secondary mt-1">
                    <p className="font-bold">{answer.ruling.scholar_route.heading}</p>
                    <ul className="list-disc pl-4">
                      {answer.ruling.scholar_route.steps.map(x => <li key={x}>{x}</li>)}
                    </ul>
                    <p className="text-ink-muted">{answer.ruling.scholar_route.this_platform}</p>
                  </div>
                )}
              </div>
            )
            : <p role="status" data-testid="study-companion-said" className="text-xs text-ink-secondary">{answer.said}</p>}
          <ol className="space-y-2">
            {answer.passages.map(p => (
              <li key={p.reference} data-testid="study-companion-item" className="p-2 rounded border border-subtle">
                <h4 className="text-xs font-bold text-ink-secondary">Surah {p.verse.replace(':', ', ayah ')}</h4>
                {p.quote
                  ? <QuotedText className="text-xs text-ink-secondary" text={p.quote} />
                  : <p data-testid="study-companion-quote-withheld" className="text-xs text-ink-muted">{p.quote_withheld}</p>}
                <RenderingQuoted verse={p.verse} rendering={p.rendering} />
                {p.explanations.length > 0
                  ? <ApprovedExplanations items={p.explanations} />
                  : <p data-testid="study-companion-no-explanation" className="text-xs text-ink-muted">{p.explanation_said}</p>}
              </li>
            ))}
          </ol>
        </div>
      )}
      {msg && <p role="alert" data-testid="study-companion-msg" className="text-xs text-warn">{msg}</p>}
    </section>
  );
};
