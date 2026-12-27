import React, { useEffect, useRef, useState } from 'react';
import { HoldMark } from './HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../lib/api';
import { AvatarFace } from './avatar/AvatarFace';
import { ArabicLabel, passageWords } from './qep/ArabicLabel';
import { VerseText } from './qep/VerseText';
import { useListening } from '../lib/listening';
import { STOPPED_AWAY, commandsFor, engineCheck, mayListen, parseCommand, type Command, type EngineCheck } from '../lib/onDeviceSpeech';
import { getPrefs } from '../lib/userPrefs';
import { ScreenFontNote } from './qep/ScreenFontNote';   // G184

//  W1911 (P6.6 clauses 1-2) - THE COMPANION ON THE QURAN PAGES, mounted once in the Quran studio. The platform's avatar
//  in ONE FIXED CALM APPEARANCE (CALM: constants, never from anything typed, said or inferred, X6), which POINTS: the
//  approved material its own holds open for this account (W1906's tracks, W1905's lessons and explanations, W1957's study
//  companion) and the search of the sourced text (religious_domain/sourced_search.py). Everything it says is the
//  server's answer (its fixed sentences); a ruling question, typed or spoken, is refused with "this needs a scholar" and
//  the way to a qualified scholar. It never composes, explains, translates or summarises religious text, and it voices
//  nothing. The search's results are the source's own text at each passage id, with the source's credit and rows, in
//  the Qur'an's order. Voice commands run only with an on-device engine (lib/onDeviceSpeech.ts); otherwise the control
//  says so and stays off. Built, held from the public, ON for review-access accounts (two holds of docs/HOLDS_REGISTER.json, found by their `what`).
export const CALM = { state: 'idle', amplitude: 0, size: 40 } as const;

type ScholarRoute = { heading: string; steps: string[]; this_platform: string };
type Routed = { said: string; built: boolean; sent: boolean; scholar_route?: ScholarRoute };
type Link = { key: string; label: string; hold: string; target: string; open: boolean };
//  W1957b: where the search opens for this account, how much of the text it holds now (counts of the 6,236 verses)
type SoFar = { said: string; english: number; arabic: number; of: number };
//  W2702 - delivered: the one plain line a delivered feature's page says (the server's, holds.delivered_line)
type About = { says: string; never: string; links: Link[]; kept: string; search_so_far?: SoFar | null; delivered?: string };
//  W2704 - pointed: for a where-to-read question, the server's sentence and the references of the passages it found
//  (never their text), or that nothing is fetched on this machine yet
type Pointer = { passage_id: string; surah_number: number; ayah_number: number; passage_label?: string };
type Asked = { said: string; ruling: Routed | null; links: Link[]; pointed?: { said: string; passages: Pointer[] } };
type Hit = { passage_id: string; surah_number: number; ayah_number: number; edition: string; credit: string;
  rows: string[]; text_arabic?: string; translation_text?: string; passage_label?: string };
type Found = { said: string; ruling: Routed | null; passages: Hit[]; matched: number; shown: number; covers: string;
  so_far?: string };
const n = (x: number) => x.toLocaleString('en-GB');
//  W1957b: said plainly before anything is searched, in the server's words with its counts
export const soFarSaid = (s: SoFar) =>
  `${s.said} (${n(s.english)} of ${n(s.of)} in the English rendering, ${n(s.arabic)} of ${n(s.of)} in the Arabic).`;

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

const Ruling: React.FC<{ r: Routed }> = ({ r }) => (
  <div role="status" data-testid="quran-companion-ruling" className="text-xs text-warn">
    <p>{r.said}</p>
    {r.scholar_route && (
      <div data-testid="quran-companion-scholar-route" className="text-ink-secondary mt-1">
        <p className="font-bold">{r.scholar_route.heading}</p>
        <ul className="list-disc pl-4">{r.scholar_route.steps.map(x => <li key={x}>{x}</li>)}</ul>
        <p className="text-ink-muted">{r.scholar_route.this_platform}</p>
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
  //  review 2 (W1911): each listening has its number; words an engine hands back after that listening was stopped (a
  //  sign-out, the tab hidden, the page left, a recording or a recitation started) are dropped, never acted on or sent
  const turn = useRef(0);
  const signIn = useRef(0);      // review 2: an answer that comes back after a sign-out is dropped
  const recording = useListening();

  useEffect(() => {
    if (!signedIn) return;
    let live = true;
    apiJson<About>('/api/v1/qep/quran-companion')
      .then(a => { if (live) { setAbout(a); setHeld(''); } })
      .catch(e => { if (live) { setAbout(null); setHeld(said(e)); } });
    return () => { live = false; };
  }, [signedIn]);

  const stop = () => { turn.current += 1; stopRef.current?.(); stopRef.current = null; setHearing(false); };
  //  never listening while a recording, a take or a score is on the page, nor while a recitation plays
  useEffect(() => { if (recording && stopRef.current) { stop(); setVoice(mayListen().said); } }, [recording]);
  useEffect(() => {
    const onPlayEvent = () => { if (stopRef.current) { stop(); setVoice(mayListen().said); } };
    document.addEventListener('play', onPlayEvent, true);
    return () => { document.removeEventListener('play', onPlayEvent, true); turn.current += 1; stopRef.current?.(); stopRef.current = null; };
  }, []);
  //  review 2 (W1911): never listening once the tab is hidden or the page is left (the unmount above covers a route
  //  change; these cover the tab put away, the page unloaded and the history moved)
  useEffect(() => {
    const away = () => { if (stopRef.current) { stop(); setVoice(STOPPED_AWAY); } };
    const onHidden = () => { if (document.visibilityState === 'hidden') away(); };
    document.addEventListener('visibilitychange', onHidden);
    window.addEventListener('pagehide', away);
    window.addEventListener('popstate', away);
    window.addEventListener('hashchange', away);
    return () => {
      document.removeEventListener('visibilitychange', onHidden);
      window.removeEventListener('pagehide', away);
      window.removeEventListener('popstate', away);
      window.removeEventListener('hashchange', away);
    };
  }, []);
  //  review 2 (W1911): a sign-out stops the listening and drops everything typed, asked or found, so the next person
  //  to sign in on this tab sees none of it (the component stays mounted when signed out: it draws nothing)
  useEffect(() => {
    if (signedIn) return;
    signIn.current += 1;
    stop();
    setQuestion(''); setQuery(''); setAsked(null); setFound(null); setMsg(''); setVoice(''); setAbout(null); setHeld('');
  }, [signedIn]);

  const ask = async () => {
    setMsg(''); setAsked(null);
    const at = signIn.current;
    try { const a = await apiJson<Asked>('/api/v1/qep/quran-companion', { method: 'POST', body: { question } }); if (at === signIn.current) setAsked(a); }
    catch (e) { if (at === signIn.current) setMsg(said(e)); }
  };
  const search = async (words: string) => {
    setMsg(''); setFound(null);
    const at = signIn.current;
    try { const f = await apiJson<Found>('/api/v1/qep/sourced-search', { method: 'POST', body: { query: words } }); if (at === signIn.current) setFound(f); }
    catch (e) { if (at === signIn.current) setMsg(said(e)); }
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
    //  review 2 (W1911): the engine's report is read again at the learner's own action, not only when the page drew
    const check = engineCheck();
    if (!check.available || !check.engine) { setVoice(check.said); return; }
    const now = mayListen();
    if (!now.ok) { setVoice(now.said); return; }
    const lang = getPrefs().language || 'en';
    if (!commandsFor(lang)) { setVoice(parseCommand('', lang).said); return; }
    setHearing(true); setVoice('listening for one command');
    turn.current += 1;
    const mine = turn.current;
    let finished = false;
    const stopIt = check.engine.listen(lang, heard => {
      if (turn.current !== mine) return;          // heard after this listening was stopped: dropped
      const p = parseCommand(heard, lang);
      if (p.command) act(p.command); else setVoice(p.said);
    }, () => { finished = true; if (turn.current === mine) { stopRef.current = null; setHearing(false); } });
    if (!finished && turn.current === mine) stopRef.current = stopIt;
  };

  if (!signedIn) return null;
  return (
    <section data-testid="quran-companion" aria-label="Quran companion" className="space-y-2 p-2 rounded border border-subtle">
      <HoldMark id="H42 H43" />
      <div className="flex items-center gap-2">
        <AvatarFace size={CALM.size} state={CALM.state} amplitude={CALM.amplitude} />
        <h3 className="text-xs font-bold text-ink-secondary">Companion</h3>
      </div>
      {held && <p data-testid="quran-companion-held" className="text-xs text-ink-muted">{held}</p>}
      {about && (
        <>
          {about.delivered && <p data-testid="quran-companion-delivered" className="text-xs text-warn">{about.delivered}</p>}
          <p data-testid="quran-companion-says" className="text-xs text-ink-secondary">{about.says}</p>
          <p data-testid="quran-companion-never" className="text-xs text-ink-muted">{about.never}</p>
          <ul data-testid="quran-companion-links" className="text-xs space-y-0.5">
            {about.links.map(l => (
              <li key={l.key}>
                {l.open
                  ? <button type="button" className="underline text-ink-secondary" onClick={() => go(l.target)}>{l.label}</button>
                  : <span className="text-ink-muted">{l.label}: held for this account</span>}
              </li>
            ))}
          </ul>
          {/* its two text boxes take the token border-strong (an input's edge: 3:1 on every surface, both themes,
              docs/CONTRAST_CENSUS.json): slate-800's border was all but unseen on the light theme */}
          <form className="flex gap-2 items-end" onSubmit={e => { e.preventDefault(); void ask(); }}>
            <label className="text-xs text-ink-secondary flex-1">Ask where to look
              <input data-testid="quran-companion-question" value={question} maxLength={200}
                onChange={e => setQuestion(e.target.value)} className="w-full bg-transparent border border-strong rounded px-1" />
            </label>
            <button type="submit" data-testid="quran-companion-ask" disabled={!question.trim()} className="text-xs underline">Ask</button>
          </form>
          {asked && (asked.ruling ? <Ruling r={asked.ruling} /> : <p data-testid="quran-companion-said" className="text-xs text-ink-secondary">{asked.said}</p>)}
          {asked && !asked.ruling && asked.pointed && (
            <div data-testid="quran-companion-pointed" className="text-xs text-ink-secondary space-y-0.5">
              <p data-testid="quran-companion-pointed-said">{asked.pointed.said}</p>
              {asked.pointed.passages.length > 0 && (
                <ul className="space-y-0.5">
                  {asked.pointed.passages.map(p => (
                    <li key={p.passage_id} data-testid="quran-companion-pointer">{p.passage_label || `${p.surah_number}:${p.ayah_number}`}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
          <form data-testid="quran-companion-search" className="flex gap-2 items-end" onSubmit={e => { e.preventDefault(); void search(query); }}>
            <label className="text-xs text-ink-secondary flex-1">Search the sourced text (English words, or Arabic letters you type)
              <input data-testid="quran-companion-query" value={query} maxLength={200}
                onChange={e => setQuery(e.target.value)} className="w-full bg-transparent border border-strong rounded px-1" />
            </label>
            <button type="submit" data-testid="quran-companion-find" disabled={!query.trim()} className="text-xs underline">Search</button>
          </form>
          {about.search_so_far && (
            <p data-testid="quran-companion-so-far" className="text-xs text-ink-secondary">{soFarSaid(about.search_so_far)}</p>
          )}
          <div className="text-xs text-ink-secondary">
            <button type="button" data-testid="quran-companion-voice" disabled={!engine.available || hearing || recording}
              onClick={listen} className="underline disabled:no-underline disabled:text-ink-muted">Voice command</button>
            {engine.available && <span className="ml-2 text-ink-muted">{(commandsFor(getPrefs().language || 'en') ?? []).join(' · ')}</span>}
            <p data-testid="quran-companion-voice-said" className="text-xs text-ink-muted">{voice || engine.said}</p>
          </div>
        </>
      )}
      {msg && <p role="alert" data-testid="quran-companion-error" className="text-xs text-warn">{msg}</p>}
      {found && (
        <div data-testid="quran-companion-results" className="space-y-1">
          {found.ruling ? <Ruling r={found.ruling} /> : <p className="text-xs text-ink-secondary">{found.said}</p>}
          {!found.ruling && found.so_far && <p data-testid="quran-companion-found-so-far" className="text-xs text-ink-secondary">{found.so_far}</p>}
          <p className="text-xs text-ink-muted">{`${found.shown} shown of ${found.matched} matched; ${found.covers}`}</p>
          {found.passages.some(p => p.text_arabic !== undefined) && <ScreenFontNote />}
          {found.passages.map(p => (
            <figure key={p.passage_id} data-testid="quran-companion-hit" className="text-xs border-t border-subtle pt-1">
              {p.text_arabic !== undefined && (
                <>
                  <ArabicLabel passage={passageWords(`${p.surah_number}:${p.ayah_number}`)} />
                  <blockquote aria-hidden="true" lang="ar" dir="rtl" className="leading-verse font-arabic verse-text text-slate-100"><VerseText text={p.text_arabic} /></blockquote>
                </>
              )}
              {p.translation_text !== undefined && <blockquote className="text-ink-secondary">{p.translation_text}</blockquote>}
              <figcaption className="text-xs text-ink-muted">{`${p.passage_label ?? p.passage_id} - ${p.credit} (rows: ${p.rows.join(', ')})`}</figcaption>
            </figure>
          ))}
        </div>
      )}
    </section>
  );
};
