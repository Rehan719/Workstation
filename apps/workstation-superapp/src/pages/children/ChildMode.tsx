import React, { useCallback, useEffect, useRef, useState } from 'react';
import { HoldMark } from '../../components/HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { MemorisationPractice } from './MemorisationPractice';
import { OwnPastChallenge } from './OwnPastChallenge';
import { TeachingAids } from './TeachingAids';
import { PrivateReflection } from './PrivateReflection';
import { SelfCheckIn } from './SelfCheckIn';
import { ChildRecitation, type RecorderWords } from './ChildRecitation';   // G158 (FU-2938)
import { ChildWay, WAY_IDS, type Ways } from './ChildWays';                // G194 (FU-3594, FU-3561)

// W1958 (P6.19; W1958 and W1959 as one round) - CHILD MODE: WHAT A MADE-UP CHILD'S REVIEW ACCOUNT SEES, in place of the
// adult app (App.tsx draws this instead of the shell when /api/v1/auth/me says child mode). Its own small set of
// screens, chosen here without routes: home, the five children's tools (M07), and the two learning features, each
// labelled in a child's words as made by a computer, and each saying plainly that it is coming until its round lands.
// "Tell someone" is at the foot of every one of these screens. Nothing orders children against each other, counts
// days in a row, gives points or calls a child back, and nothing here leads to the adult app. Every word shown comes from the server's answer
// (agentic_core/auth/child_accounts.py), so the child's words are kept in one place.

export interface Feature { id: string; name: string; does: string; label: string; on: boolean; coming: boolean; said: string; ready?: boolean; recorder?: RecorderWords }
//  `lead_named`: somebody can read a message now. `saw_here`: the same of what a child saw on the platform (TellAModerator)
export interface Tell { said: string; lead_named: boolean; lead_said: string; urgent: string[]; sent_said?: string; kept_only?: string; may_not_be_kept?: string; about_reader?: string; saw_here?: string }
export interface Home {
  display_name: string; age_band: string; band: string; hello: string;
  tools: { id: string; path: string; name: string }[];
  learning: Feature[];
  tell_someone: Tell;
  ways?: Ways;             // G194 - what the child may say about the platform itself
  no_ranking: string; privacy: string;
  theme?: string;          // G47 (W1920) - the guardian's choice of theme for child mode
}

const TOOL_SCREENS: Record<string, React.FC> = {
  'memorisation-practice': MemorisationPractice,
  'own-past-challenge': OwnPastChallenge,
  'teaching-aids': TeachingAids,
  'private-reflection': PrivateReflection,
  'self-check-in': SelfCheckIn,
};

const big = 'w-full text-left px-4 py-3 rounded-2xl bg-surface border border-subtle text-base text-ink';

// G174 (FU-3521, the coordinator's decision of 27 December 2026) - THE WAYS TO GET HELP ARE DRAWN FIRST: 999, then Childline's
// number, then the grown-up, open, larger than the page's ordinary words, at the top of the page on every screen, and again at
// the head of the box where a message is written, because a message is never answered at once. They are the server's own lines
// (URGENT, agentic_core/auth/child_accounts.py); while there is no answer, or it carries none, the page says the same three from
// here (test_g174_c11 holds them equal), so a child is never left with an empty page.
export const IN_DANGER = 'If you are in danger right now, call 999, or tell a grown-up near you.';
export const HELP = [
  IN_DANGER,
  "If you're under 19, you can contact Childline, by phone on 0800 1111 or online.",
  'You can always talk to your teacher or your parent or guardian.',
];
const helpOf = (t?: Tell) => (t?.urgent?.length ? t.urgent : HELP);
//  the paddings round them are in pixels, so at 200% text on a narrow screen the room goes to the words
const helpWords = 'text-lg text-ink space-y-2';

// Whether anybody can read a message is asked again whenever the words are looked at: at each screen, when the box is opened,
// when the child comes back to the page, and every minute. While that is not known the page promises nothing: only the ways to
// help are shown. The answer to a message says it once more, as it stands after the message was kept (G162's review).
export const ASK_AGAIN_MS = 60_000;

export function TellSomeone({ home, page }: { home: Home; page: string }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState('');
  const [said, setSaid] = useState('');
  const [sent, setSent] = useState(false);                              // kept: what is said of it follows what is true now
  const [now, setNow] = useState<Tell | null>(home.tell_someone);      // null: not known now, so nothing is promised
  const asked = useRef(0);
  const first = useRef(true);
  const t = now ?? home.tell_someone;
  const look = useCallback(async () => {
    const n = ++asked.current;
    try {
      const h = await apiJson<Home>('/api/v1/child-mode/home');
      if (n === asked.current) setNow(h.tell_someone);
    } catch { if (n === asked.current) setNow(null); }
  }, []);
  useEffect(() => {
    if (first.current) { first.current = false; return; }      // the page's own read has just said it
    void look();
  }, [page, look]);
  useEffect(() => {
    const seen = () => { if (!document.hidden) void look(); };
    const timer = window.setInterval(seen, ASK_AGAIN_MS);
    window.addEventListener('focus', seen);
    document.addEventListener('visibilitychange', seen);
    return () => {
      asked.current = -1e9;                                     // an answer after the page is gone is dropped
      window.clearInterval(timer); window.removeEventListener('focus', seen); document.removeEventListener('visibilitychange', seen);
    };
  }, [look]);
  const send = async () => {
    try {
      const r = await apiJson<{ said: string; tell_someone?: Tell }>('/api/v1/child-mode/tell-someone', { method: 'POST', body: { text, page } });
      asked.current += 1;                                       // a read asked before this answer is older than it
      if (r.tell_someone) setNow({ ...r.tell_someone, saw_here: t.saw_here });
      setSaid(r.said); setSent(!!r.tell_someone); setText('');
    } catch (e) { setSent(false); setSaid(e instanceof ApiError && e.status < 500 ? errorMessage(e) : (t.may_not_be_kept ?? errorMessage(e))); }
  };
  return (
    <section data-testid="tell-someone" className="mt-8 p-[16px] rounded-2xl bg-sky-950 border border-sky-800 space-y-2">
      <ul data-testid="tell-someone-urgent" className={helpWords}>
        {helpOf(t).map((u, i) => <li key={u} className={i ? undefined : 'font-bold'}>{u}</li>)}
      </ul>
      <button type="button" data-testid="tell-someone-open" onClick={() => { if (!open) { setSaid(''); setSent(false); void look(); } setOpen(o => !o); }}
        className="px-4 py-2 rounded-xl bg-sky-700 text-ink text-base font-bold">Tell someone</button>
      {now && <p data-testid="tell-someone-first" className={`text-sky-100 ${t.lead_named ? 'text-sm' : 'text-base font-bold'}`}>{t.said}</p>}
      {now && !t.lead_named && <p data-testid="tell-someone-no-lead" className="text-sm text-info">{t.lead_said}</p>}
      {t.about_reader && <p data-testid="tell-someone-about-reader" className="text-base text-ink">{t.about_reader}</p>}
      {open && (
        <div className="space-y-2">
          <textarea data-testid="tell-someone-text" value={text} onChange={e => setText(e.target.value)} rows={3}
            className="w-full rounded-xl p-2 text-slate-900" aria-label="What would you like to tell someone?" />
          <button type="button" data-testid="tell-someone-send" disabled={!text.trim()} onClick={() => { void send(); }}
            className="px-4 py-2 rounded-xl bg-info text-accent-ink font-bold">Send</button>
        </div>
      )}
      {said && <p data-testid="tell-someone-said" role="status" className="text-sm text-ink">
        {sent ? (now ? now.sent_said : t.kept_only) ?? said : said}</p>}
      <TellAModerator first={now?.saw_here} onOpen={() => { void look(); }} />
    </section>
  );
}

// G70 (FU-2894; P6.2, G48's W1902) - SOMETHING SEEN ON THE PLATFORM, TOLD TO A PERSON WHO LOOKS AFTER IT: the child's
// words go to a named moderator's queue (POST /api/v1/child-mode/moderation/tell-someone), a person only: no model reads
// a child's words, ever. Held (H58) like every moderation route: the server answers 423 in its own words until the
// Owner's release, and the page says what the server says. Nothing here hides, removes or decides.
export function TellAModerator({ first, onOpen }: { first?: string; onOpen?: () => void }) {
  const [open, setOpen] = useState(false);
  const [words, setWords] = useState('');
  const [said, setSaid] = useState('');
  const [under, setUnder] = useState<string | undefined>(undefined);      // what stood when it was answered: gone, the answer goes too
  const send = async () => {
    setUnder(first);
    try {
      const r = await apiJson<{ said: string }>('/api/v1/child-mode/moderation/tell-someone', { method: 'POST', body: { words: words.trim() || null } });
      setSaid(r.said); setWords('');
    } catch (e) { setSaid(e instanceof ApiError ? e.detail : errorMessage(e)); }
  };
  return (
    <div data-testid="tell-a-moderator" className="pt-2 border-t border-subtle space-y-2">
      <button type="button" data-testid="tell-a-moderator-open" onClick={() => { if (!open) onOpen?.(); setOpen(o => !o); }}
        className="px-3 py-2 rounded-xl bg-accent text-accent-ink text-sm font-bold">Tell someone about something I saw here</button>
      {open && (
        <div className="space-y-2">
          {first && <p data-testid="tell-a-moderator-first" className="text-sm text-ink">{first}</p>}
          <textarea data-testid="tell-a-moderator-words" value={words} maxLength={300} onChange={e => setWords(e.target.value)} rows={2}
            className="w-full rounded-xl p-2 bg-surface text-ink border border-subtle" aria-label="What did you see? (you can leave this empty)" />
          <button type="button" data-testid="tell-a-moderator-send" onClick={() => { void send(); }}
            className="px-4 py-2 rounded-xl bg-accent text-accent-ink font-bold">Send</button>
        </div>
      )}
      {said && under === first && <p data-testid="tell-a-moderator-said" role="status" className="text-sm text-ink">{said}</p>}
    </div>
  );
}

function FeatureScreen({ f }: { f: Feature }) {
  const [question, setQuestion] = useState('');
  const [said, setSaid] = useState('');
  const ask = async () => {
    try {
      const r = await apiJson<{ said: string }>('/api/v1/child-mode/ask', { method: 'POST', body: { question } });
      setSaid(r.said);
    } catch (e) { setSaid(errorMessage(e)); }
  };
  return (
    <div data-testid="child-feature" className="space-y-3">
      <h2 className="text-xl font-black text-ink">{f.name}</h2>
      <p className="text-base text-ink-secondary">{f.does}</p>
      <p data-testid="child-ai-label" className="text-sm p-3 rounded-xl bg-amber-950 border border-amber-700 text-amber-100">{f.label}</p>
      {f.said && <p data-testid="child-feature-said" className="text-base text-ink">{f.said}</p>}
      {/* G158 (FU-2938): only while the server says the form is ready and hands over the recorder's words */}
      {f.on && !f.coming && f.ready && f.recorder && f.id === 'recitation_scoring' && <ChildRecitation words={f.recorder} />}
      {f.on && !f.coming && f.id === 'ask_a_scholar' && (
        <div className="space-y-2">
          <input data-testid="child-ask-input" value={question} onChange={e => setQuestion(e.target.value)}
            className="w-full rounded-xl p-2 text-slate-900" aria-label="Your question" />
          <button type="button" onClick={() => { void ask(); }} className="px-4 py-2 rounded-xl bg-emerald-700 text-ink">Ask</button>
          {said && <p data-testid="child-ask-said">{said}</p>}
        </div>
      )}
    </div>
  );
}

//  drawn by the sign-in check too (components/ChildModeGate.tsx, FU-3524), from the same lines at the same size
export function HelpFirst({ tell }: { tell?: Tell }) {
  return (
    <ul data-testid="child-help" className={`mb-4 ${helpWords}`}>
      <li data-testid="child-danger" className="font-bold">{helpOf(tell)[0]}</li>
      {helpOf(tell).slice(1).map(u => <li key={u}>{u}</li>)}
    </ul>
  );
}

export const ChildMode: React.FC = () => {
  const [home, setHome] = useState<Home | null>(null);
  const [failed, setFailed] = useState('');
  const [view, setView] = useState<string>('home');
  useEffect(() => {
    let live = true;
    apiJson<Home>('/api/v1/child-mode/home')
      .then(h => { if (live) setHome(h); })
      .catch(e => { if (live) setFailed(errorMessage(e)); });
    return () => { live = false; };
  }, []);
  if (failed) return <div data-testid="child-mode" className="p-[24px]"><HelpFirst /><p role="alert" data-testid="child-mode-refused" className="mt-4 text-base text-ink">{failed}</p></div>;
  if (!home) return <div data-testid="child-mode" className="p-[24px]"><HelpFirst /></div>;
  const tool = home.tools.find(t => t.id === view);
  const feature = home.learning.find(f => f.id === view);
  const way = WAY_IDS.find(id => id === view);
  const Screen = tool ? TOOL_SCREENS[tool.id] : null;
  return (
    //  G47 (W1920) - the theme the guardian chose (light unless the guardian chose dark); the child cannot change it
    <div data-testid="child-mode" data-appearance={home.theme === 'dark' ? 'dark' : 'light'}
      className="min-h-screen bg-overlay p-[24px] max-w-2xl mx-auto">
      <HoldMark id="H24" />
      <HelpFirst tell={home.tell_someone} />
      <p data-testid="child-mode-band" className="text-xs uppercase tracking-widest text-warn">{home.band}</p>
      {view !== 'home' && (
        <button type="button" data-testid="child-mode-back" onClick={() => setView('home')}
          className="mt-2 px-4 py-2 rounded-xl bg-surface-raised text-ink text-base">Back to my page</button>
      )}
      {view === 'home' && (
        <div data-testid="child-mode-home" className="space-y-4 mt-3">
          <h1 className="text-2xl font-black text-ink">{home.hello}</h1>
          {home.tools.length > 0 && <h2 className="text-lg font-bold text-ink-secondary">Things to do with a grown-up</h2>}
          <div className="space-y-2">
            {home.tools.map(t => (
              <button key={t.id} type="button" data-testid="child-mode-tool" onClick={() => setView(t.id)} className={big}>{t.name}</button>
            ))}
          </div>
          {home.learning.length > 0 && <h2 className="text-lg font-bold text-ink-secondary">Learning</h2>}
          <div className="space-y-2">
            {home.learning.map(f => (
              <button key={f.id} type="button" data-testid="child-mode-feature" onClick={() => setView(f.id)} className={big}>
                {f.name}{f.said ? ` - ${f.said}` : ''}
              </button>
            ))}
          </div>
          {home.ways && (
            <>
              <h2 className="text-lg font-bold text-ink-secondary">About this place</h2>
              <div className="space-y-2">
                {WAY_IDS.map(id => (
                  <button key={id} type="button" data-testid="child-mode-way" onClick={() => setView(id)} className={big}>{home.ways![id].name}</button>
                ))}
              </div>
            </>
          )}
        </div>
      )}
      {way && home.ways && <ChildWay key={way} id={way} ways={home.ways} />}
      {Screen && <div data-testid="child-mode-tool-screen"><Screen /></div>}
      {feature && <div className="mt-3"><FeatureScreen f={feature} /></div>}
      <TellSomeone home={home} page={view} />
    </div>
  );
};

export default ChildMode;
