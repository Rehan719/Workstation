import React, { useEffect, useState } from 'react';
import { HoldMark } from '../../components/HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { MemorisationPractice } from './MemorisationPractice';
import { OwnPastChallenge } from './OwnPastChallenge';
import { TeachingAids } from './TeachingAids';
import { PrivateReflection } from './PrivateReflection';
import { SelfCheckIn } from './SelfCheckIn';
import { ChildRecitation, type RecorderWords } from './ChildRecitation';   // G158 (FU-2938)

// W1958 (P6.19; W1958 and W1959 as one round) - CHILD MODE: WHAT A MADE-UP CHILD'S REVIEW ACCOUNT SEES, in place of the
// adult app (App.tsx draws this instead of the shell when /api/v1/auth/me says child mode). Its own small set of
// screens, chosen here without routes: home, the five children's tools (M07), and the two learning features, each
// labelled in a child's words as made by a computer, and each saying plainly that it is coming until its round lands.
// "Tell someone" is at the foot of every one of these screens. Nothing orders children against each other, counts
// days in a row, gives points or calls a child back, and nothing here leads to the adult app. Every word shown comes from the server's answer
// (agentic_core/auth/child_accounts.py), so the child's words are kept in one place.

export interface Feature { id: string; name: string; does: string; label: string; on: boolean; coming: boolean; said: string; ready?: boolean; recorder?: RecorderWords }
export interface Home {
  display_name: string; age_band: string; band: string; hello: string;
  tools: { id: string; path: string; name: string }[];
  learning: Feature[];
  tell_someone: { said: string; lead_named: boolean; lead_said: string; urgent: string[] };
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

export function TellSomeone({ home, page }: { home: Home; page: string }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState('');
  const [said, setSaid] = useState('');
  const t = home.tell_someone;
  const send = async () => {
    try {
      const r = await apiJson<{ said: string }>('/api/v1/child-mode/tell-someone', { method: 'POST', body: { text, page } });
      setSaid(r.said); setText('');
    } catch (e) { setSaid(errorMessage(e)); }
  };
  return (
    <section data-testid="tell-someone" className="mt-8 p-4 rounded-2xl bg-sky-950 border border-sky-800 space-y-2">
      <button type="button" data-testid="tell-someone-open" onClick={() => setOpen(o => !o)}
        className="px-4 py-2 rounded-xl bg-sky-700 text-ink text-base font-bold">Tell someone</button>
      <p className="text-sm text-sky-100">{t.said}</p>
      {!t.lead_named && <p data-testid="tell-someone-no-lead" className="text-xs text-info">{t.lead_said}</p>}
      <ul data-testid="tell-someone-urgent" className="text-xs text-info list-disc ml-5">
        {t.urgent.map(u => <li key={u}>{u}</li>)}
      </ul>
      {open && (
        <div className="space-y-2">
          <textarea data-testid="tell-someone-text" value={text} onChange={e => setText(e.target.value)} rows={3}
            className="w-full rounded-xl p-2 text-slate-900" aria-label="What would you like to tell someone?" />
          <button type="button" data-testid="tell-someone-send" disabled={!text.trim()} onClick={() => { void send(); }}
            className="px-4 py-2 rounded-xl bg-info text-accent-ink font-bold">Send</button>
        </div>
      )}
      {said && <p data-testid="tell-someone-said" role="status" className="text-sm text-ink">{said}</p>}
      <TellAModerator />
    </section>
  );
}

// G70 (FU-2894; P6.2, G48's W1902) - SOMETHING SEEN ON THE PLATFORM, TOLD TO A PERSON WHO LOOKS AFTER IT: the child's
// words go to a named moderator's queue (POST /api/v1/child-mode/moderation/tell-someone), a person only: no model reads
// a child's words, ever. Held (H58) like every moderation route: the server answers 423 in its own words until the
// Owner's release, and the page says what the server says. Nothing here hides, removes or decides.
export function TellAModerator() {
  const [open, setOpen] = useState(false);
  const [words, setWords] = useState('');
  const [said, setSaid] = useState('');
  const send = async () => {
    try {
      const r = await apiJson<{ said: string }>('/api/v1/child-mode/moderation/tell-someone', { method: 'POST', body: { words: words.trim() || null } });
      setSaid(r.said); setWords('');
    } catch (e) { setSaid(e instanceof ApiError ? e.detail : errorMessage(e)); }
  };
  return (
    <div data-testid="tell-a-moderator" className="pt-2 border-t border-subtle space-y-2">
      <button type="button" data-testid="tell-a-moderator-open" onClick={() => setOpen(o => !o)}
        className="px-3 py-2 rounded-xl bg-accent text-accent-ink text-sm font-bold">Tell someone about something I saw here</button>
      {open && (
        <div className="space-y-2">
          <textarea data-testid="tell-a-moderator-words" value={words} maxLength={300} onChange={e => setWords(e.target.value)} rows={2}
            className="w-full rounded-xl p-2 bg-surface text-ink border border-subtle" aria-label="What did you see? (you can leave this empty)" />
          <button type="button" data-testid="tell-a-moderator-send" onClick={() => { void send(); }}
            className="px-4 py-2 rounded-xl bg-accent text-accent-ink font-bold">Send to a grown-up</button>
        </div>
      )}
      {said && <p data-testid="tell-a-moderator-said" role="status" className="text-sm text-ink">{said}</p>}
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
  if (failed) return <div data-testid="child-mode" className="p-6"><p role="alert" data-testid="child-mode-refused" className="text-base text-ink">{failed}</p></div>;
  if (!home) return <div data-testid="child-mode" className="p-6" />;
  const tool = home.tools.find(t => t.id === view);
  const feature = home.learning.find(f => f.id === view);
  const Screen = tool ? TOOL_SCREENS[tool.id] : null;
  return (
    //  G47 (W1920) - the theme the guardian chose (light unless the guardian chose dark); the child cannot change it
    <div data-testid="child-mode" data-appearance={home.theme === 'dark' ? 'dark' : 'light'}
      className="min-h-screen bg-overlay p-6 max-w-2xl mx-auto">
      <HoldMark id="H24" />
      <p data-testid="child-mode-band" className="text-xs uppercase tracking-widest text-warn">{home.band}</p>
      {view !== 'home' && (
        <button type="button" data-testid="child-mode-back" onClick={() => setView('home')}
          className="mt-2 px-4 py-2 rounded-xl bg-surface-raised text-ink text-base">Back to my page</button>
      )}
      {view === 'home' && (
        <div data-testid="child-mode-home" className="space-y-4 mt-3">
          <h1 className="text-2xl font-black text-ink">{home.hello}</h1>
          <h2 className="text-lg font-bold text-ink-secondary">Things to do with a grown-up</h2>
          <div className="space-y-2">
            {home.tools.map(t => (
              <button key={t.id} type="button" data-testid="child-mode-tool" onClick={() => setView(t.id)} className={big}>{t.name}</button>
            ))}
          </div>
          <h2 className="text-lg font-bold text-ink-secondary">Learning</h2>
          <div className="space-y-2">
            {home.learning.map(f => (
              <button key={f.id} type="button" data-testid="child-mode-feature" onClick={() => setView(f.id)} className={big}>
                {f.name}{f.said ? ` - ${f.said}` : ''}
              </button>
            ))}
          </div>
        </div>
      )}
      {Screen && <div data-testid="child-mode-tool-screen"><Screen /></div>}
      {feature && <div className="mt-3"><FeatureScreen f={feature} /></div>}
      <TellSomeone home={home} page={view} />
    </div>
  );
};

export default ChildMode;
