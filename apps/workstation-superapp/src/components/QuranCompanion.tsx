import React, { useEffect, useRef, useState } from 'react';
import { ApiError, apiJson, errorMessage } from '../lib/api';
import { AvatarFace } from './avatar/AvatarFace';
import { ArabicLabel, passageWords } from './qep/ArabicLabel';
import { useListening } from '../lib/listening';
import { commandsFor, engineCheck, mayListen, parseCommand, type Command, type EngineCheck } from '../lib/onDeviceSpeech';
import { getPrefs } from '../lib/userPrefs';

//  W1911 (P6.6 clauses 1-2) - THE COMPANION ON THE QURAN PAGES, mounted once in the Quran studio. The platform's avatar
//  in ONE FIXED CALM APPEARANCE (CALM: constants, never from anything typed, said or inferred, X6), which POINTS: the
//  approved material its own holds open for this account (W1906's tracks, W1905's lessons and explanations, W1957's study
//  companion) and the search of the sourced text (religious_domain/sourced_search.py). Everything it says is the
//  server's answer (its fixed sentences); a ruling question, typed or spoken, is refused with "this needs a scholar" and
//  the way to a qualified scholar. It never composes, explains, translates or summarises religious text, and it voices
//  nothing. The search's results are the source's own text at each passage id, with the source's credit and rows, in
//  the Qur'an's order. Voice commands run only with an on-device engine (lib/onDeviceSpeech.ts); otherwise the control
//  says so and stays off. Built, held from the public, ON for review-access accounts (holds H40 and H41).
export const CALM = { state: 'idle', amplitude: 0, size: 40 } as const;

type ScholarRoute = { heading: string; steps: string[]; this_platform: string };
type Routed = { said: string; built: boolean; sent: boolean; scholar_route?: ScholarRoute };
type Link = { key: string; label: string; hold: string; target: string; open: boolean };
type About = { says: string; never: string; links: Link[]; kept: string };
type Asked = { said: string; ruling: Routed | null; links: Link[] };
type Hit = { passage_id: string; surah_number: number; ayah_number: number; edition: string; credit: string;
  rows: string[]; text_arabic?: string; translation_text?: string };
type Found = { said: string; ruling: Routed | null; passages: Hit[]; matched: number; shown: number; covers: string };

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

const Ruling: React.FC<{ r: Routed }> = ({ r }) => (
  <div role="status" data-testid="quran-companion-ruling" className="text-[10px] text-amber-300">
    <p>{r.said}</p>
    {r.scholar_route && (
      <div data-testid="quran-companion-scholar-route" className="text-slate-300 mt-1">
        <p className="font-bold">{r.scholar_route.heading}</p>
        <ul className="list-disc pl-4">{r.scholar_route.steps.map(x => <li key={x}>{x}</li>)}</ul>
        <p className="text-slate-400">{r.scholar_route.this_platform}</p>
      </div>
    )}
  </div>
);

export const QuranCompanion: React.FC<{ signedIn: boolean; onOpenSurah?: (n: number) => void;
  onNextAyah?: () => void; onPlay?: () => void }> = ({ signedIn, onOpenSurah, onNextAyah, onPlay }) => {
  const [about, setAbout] = useState<About | null>(null);
  const [held, setHeld] = useState('');
  const [question, setQuestion] = useState('');
  const [asked, setAsked] = useState<Asked | null>(null);
  const [query, setQuery] = useState('');
  const [found, setFound] = useState<Found | null>(null);
  const [msg, setMsg] = useState('');
  const [voice, setVoice] = useState('');
  const [engine] = useState<EngineCheck>(() => engineCheck());
  const [hearing, setHearing] = useState(false);
  const stopRef = useRef<(() => void) | null>(null);
  const recording = useListening();

  useEffect(() => {
    if (!signedIn) return;
    let live = true;
    apiJson<About>('/api/v1/qep/quran-companion')
      .then(a => { if (live) { setAbout(a); setHeld(''); } })
      .catch(e => { if (live) { setAbout(null); setHeld(said(e)); } });
    return () => { live = false; };
  }, [signedIn]);

  const stop = () => { stopRef.current?.(); stopRef.current = null; setHearing(false); };
  //  never listening while a recording, a take or a score is on the page, nor while a recitation plays
  useEffect(() => { if (recording && stopRef.current) { stop(); setVoice(mayListen().said); } }, [recording]);
  useEffect(() => {
    const onPlayEvent = () => { if (stopRef.current) { stop(); setVoice(mayListen().said); } };
    document.addEventListener('play', onPlayEvent, true);
    return () => { document.removeEventListener('play', onPlayEvent, true); stopRef.current?.(); };
  }, []);

  const ask = async () => {
    setMsg(''); setAsked(null);
    try { setAsked(await apiJson<Asked>('/api/v1/qep/quran-companion', { method: 'POST', body: { question } })); }
    catch (e) { setMsg(said(e)); }
  };
  const search = async (words: string) => {
    setMsg(''); setFound(null);
    try { setFound(await apiJson<Found>('/api/v1/qep/sourced-search', { method: 'POST', body: { query: words } })); }
    catch (e) { setMsg(said(e)); }
  };
  const go = (target: string) => {
    document.querySelector(`[data-testid="${target}"]`)?.scrollIntoView?.({ behavior: 'smooth', block: 'start' });
  };
  const act = (c: Command) => {
    if (c.kind === 'open-surah') { if (onOpenSurah) { onOpenSurah(c.surah); setVoice(`opening surah ${c.surah}`); } else setVoice('this command does nothing on this page'); }
    else if (c.kind === 'next-ayah') { if (onNextAyah) onNextAyah(); else setVoice('this command does nothing on this page'); }
    else if (c.kind === 'play') { if (onPlay) onPlay(); else setVoice('this command does nothing on this page'); }
    else void search(c.words);
  };
  const listen = () => {
    if (!engine.available || !engine.engine) { setVoice(engine.said); return; }
    const now = mayListen();
    if (!now.ok) { setVoice(now.said); return; }
    const lang = getPrefs().language || 'en';
    if (!commandsFor(lang)) { setVoice(parseCommand('', lang).said); return; }
    setHearing(true); setVoice('listening for one command');
    stopRef.current = engine.engine.listen(lang, heard => {
      const p = parseCommand(heard, lang);
      if (p.command) act(p.command); else setVoice(p.said);
    }, () => { stopRef.current = null; setHearing(false); });
  };

  if (!signedIn) return null;
  return (
    <section data-testid="quran-companion" aria-label="Quran companion" className="space-y-2 p-2 rounded border border-slate-800">
      <div className="flex items-center gap-2">
        <AvatarFace size={CALM.size} state={CALM.state} amplitude={CALM.amplitude} />
        <h3 className="text-[11px] font-bold text-slate-200">Companion</h3>
      </div>
      {held && <p data-testid="quran-companion-held" className="text-[10px] text-slate-400">{held}</p>}
      {about && (
        <>
          <p data-testid="quran-companion-says" className="text-[10px] text-slate-300">{about.says}</p>
          <p data-testid="quran-companion-never" className="text-[9px] text-slate-500">{about.never}</p>
          <ul data-testid="quran-companion-links" className="text-[10px] space-y-0.5">
            {about.links.map(l => (
              <li key={l.key}>
                {l.open
                  ? <button type="button" className="underline text-slate-200" onClick={() => go(l.target)}>{l.label}</button>
                  : <span className="text-slate-500">{l.label}: held for this account</span>}
              </li>
            ))}
          </ul>
          <form className="flex gap-2 items-end" onSubmit={e => { e.preventDefault(); void ask(); }}>
            <label className="text-[10px] text-slate-300 flex-1">Ask where to look
              <input data-testid="quran-companion-question" value={question} maxLength={200}
                onChange={e => setQuestion(e.target.value)} className="w-full bg-transparent border border-slate-800 rounded px-1" />
            </label>
            <button type="submit" data-testid="quran-companion-ask" disabled={!question.trim()} className="text-[10px] underline">Ask</button>
          </form>
          {asked && (asked.ruling ? <Ruling r={asked.ruling} /> : <p data-testid="quran-companion-said" className="text-[10px] text-slate-300">{asked.said}</p>)}
          <form data-testid="quran-companion-search" className="flex gap-2 items-end" onSubmit={e => { e.preventDefault(); void search(query); }}>
            <label className="text-[10px] text-slate-300 flex-1">Search the sourced text (English words, or Arabic letters you type)
              <input data-testid="quran-companion-query" value={query} maxLength={200}
                onChange={e => setQuery(e.target.value)} className="w-full bg-transparent border border-slate-800 rounded px-1" />
            </label>
            <button type="submit" data-testid="quran-companion-find" disabled={!query.trim()} className="text-[10px] underline">Search</button>
          </form>
          <div className="text-[10px] text-slate-300">
            <button type="button" data-testid="quran-companion-voice" disabled={!engine.available || hearing || recording}
              onClick={listen} className="underline disabled:no-underline disabled:text-slate-500">Voice command</button>
            {engine.available && <span className="ml-2 text-slate-500">{(commandsFor(getPrefs().language || 'en') ?? []).join(' · ')}</span>}
            <p data-testid="quran-companion-voice-said" className="text-[9px] text-slate-500">{voice || engine.said}</p>
          </div>
        </>
      )}
      {msg && <p role="alert" data-testid="quran-companion-error" className="text-[10px] text-amber-300">{msg}</p>}
      {found && (
        <div data-testid="quran-companion-results" className="space-y-1">
          {found.ruling ? <Ruling r={found.ruling} /> : <p className="text-[10px] text-slate-300">{found.said}</p>}
          <p className="text-[9px] text-slate-500">{`${found.shown} shown of ${found.matched} matched; ${found.covers}`}</p>
          {found.passages.map(p => (
            <figure key={p.passage_id} data-testid="quran-companion-hit" className="text-[10px] border-t border-slate-800 pt-1">
              {p.text_arabic !== undefined && (
                <>
                  <ArabicLabel passage={passageWords(`${p.surah_number}:${p.ayah_number}`)} />
                  <blockquote lang="ar" dir="rtl" className="text-slate-100">{p.text_arabic}</blockquote>
                </>
              )}
              {p.translation_text !== undefined && <blockquote className="text-slate-200">{p.translation_text}</blockquote>}
              <figcaption className="text-[8px] text-slate-500">{`${p.passage_id} - ${p.credit} (rows: ${p.rows.join(', ')})`}</figcaption>
            </figure>
          ))}
        </div>
      )}
    </section>
  );
};
