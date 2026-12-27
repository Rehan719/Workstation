import { SendOutside } from '../components/SendOutside';   // FU-9752 - the person's own tick, for this one request
import React, { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Send, Bot, User, ThumbsUp, ThumbsDown, MoreHorizontal, X, WifiOff, RefreshCw, ChevronLeft, FolderPlus } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { provenanceBadge } from '../lib/api';
import { aguiPost } from '../lib/agui';   // W1024 - a refused answer, said by its status and reason; W3315 (AP-16) - the one AG-UI client
import { RunKept } from '../components/RunKept';   // G160 (P17.16) - the page says its run is kept
import { RichText } from '../components/RichText';   // W1238 - a reply is shown as formatted text, not raw markdown
import { Mic, Square } from 'lucide-react';
import { blobToWav } from '../lib/wav';                  // W1923 (G55) - the AI CEO chat's voice, heard by the local transcriber only
import { heardArabic } from '../components/DictateButton';
import { bodyDetail, bodyOrNull } from '../lib/api';

//  W1923 (merged round G55; P6.13 clause 2) - THE AI CEO CHAT BY VOICE. This is the AI CEO's chat, not the Chief's
//  instruction (the Board of Directors' instruct route, which still takes typed words only: FU-2918, review 2 of G55), so
//  the control names the AI CEO. The recording is heard ONLY by the
//  platform's local transcriber (POST /api/v1/describe/voice: whisper.cpp in the namespace box, the recording not kept);
//  the browser's own speech recognition is never used here, since a browser may send the voice to its maker. Where the
//  transcriber is not installed the control says so and does not record. The words heard are put into the field for
//  the person to send; nothing is sent by voice alone. Arabic is not taken by voice, and nothing here is voiced.
export const VOICE_CHECKING = 'Voice: checking whether a local transcriber is installed…';
export const VOICE_UNCHECKED = 'Voice: could not be checked, so it is off.';
export const VOICE_ARABIC = 'Nothing was entered: the AI CEO chat does not take Arabic by voice. Type the words instead.';
export const VOICE_CONTROL = 'Speak to the AI CEO';

// W451 (P1.3) — the CEO answers from the owned fabric, grounded in the Board + living plan; the pill
// and every assistant message say WHO served it (amber on the floor). No persona, no roleplay copy.
// W574 (M1 R3.2) — groundingConflicts: sections the answer filled with items while its own
// grounding counted none. The card already said "grounded in 0 directives" beside three invented
// bullets; a count a reader has to cross-check against prose is not a disclosure.
type CeoMessage = { role: string; content: string; servedBy?: string | null; isExternal?: boolean; grounding?: any; groundingConflicts?: any[] };
// W1239 - the greeting said "I am handed the record for this scope" on a server that holds none. It says the records
// are handed when there are any, and that with no model connected the chat says so instead of answering.
const GREETING = 'I am this enterprise\'s AI CEO, reporting to the Board. Ask me about priorities, the living plan, the business plan or the C-Suite. I am handed whatever this scope\'s records hold, which on a new server may be nothing, and every answer says who served it, how many records I was handed and which of them it names. When no AI model is connected, I say so instead of answering.';

export const CEOChat: React.FC = () => {
  const navigate = useNavigate();
  const [messages, setMessages] = useState<CeoMessage[]>([{ role: 'assistant', content: GREETING }]);
  const [lastProv, setLastProv] = useState<{ servedBy: string | null; isExternal: boolean } | null>(null);
  const [input, setInput] = useState('');
  const [isThinking, setIsThinking] = useState(false);
  const [showMenu, setShowMenu] = useState(false);
  const [feedback, setFeedback] = useState<Record<number, 'up' | 'down'>>({});
  const [aiStatus, setAiStatus] = useState<'online' | 'offline'>('online');
  const scrollRef = useRef<HTMLDivElement>(null);
  //  W3315 (AP-16) - the answer's stop: aborting it ends the read and asks the server to stop the run
  const stopRef = useRef<AbortController | null>(null);
  const stopRun = () => { stopRef.current?.abort(); stopRef.current = null; setIsThinking(false); };
  const [voice, setVoice] = useState<{ on: boolean; said: string }>({ on: false, said: VOICE_CHECKING });
  const [recording, setRecording] = useState(false);
  const [voiceNote, setVoiceNote] = useState('');
  const recRef = useRef<any>(null);

  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const r = await fetch('/api/v1/describe/engines');
        const d = r.ok ? await r.json() : null;
        const t = (d?.engines?.audio ?? []).find((e: any) => e?.reads === 'the words spoken');
        if (!live) return;
        if (!t) { setVoice({ on: false, said: VOICE_UNCHECKED }); return; }
        setVoice({ on: t.state === 'installed', said: t.state === 'installed' ? 'Voice: heard on this platform by its local transcriber; the recording is not kept.' : `Voice: ${t.state} - ${t.said}.` });
      } catch { if (live) setVoice({ on: false, said: VOICE_UNCHECKED }); }
    })();
    return () => { live = false; };
  }, []);

  const toggleVoice = async () => {
    if (recording) { recRef.current?.stop(); return; }
    if (!voice.on) { setVoiceNote(voice.said); return; }
    setVoiceNote('');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const MR: any = (window as any).MediaRecorder;
      const rec = new MR(stream);
      const chunks: Blob[] = [];
      rec.ondataavailable = (ev: any) => { if (ev.data?.size) chunks.push(ev.data); };
      rec.onstop = async () => {
        stream.getTracks().forEach((tr: any) => tr.stop());
        setRecording(false);
        try {
          const wav = await blobToWav(new Blob(chunks, { type: rec.mimeType || 'audio/webm' }));
          const fd = new FormData();
          fd.append('file', wav, 'voice.wav');
          const r = await fetch('/api/v1/describe/voice', { method: 'POST', body: fd });
          const body = await bodyOrNull(r);   // W960 - a body that is not JSON is read as none
          if (!r.ok) { setVoiceNote(bodyDetail(body, `Not heard: the server answered ${r.status}.`)); return; }
          const text = String((body as any)?.text ?? '');
          if (heardArabic(text)) { setVoiceNote(VOICE_ARABIC); return; }
          setInput(prev => (prev ? prev + ' ' : '') + text);
          setVoiceNote('Heard by the local transcriber; check the words, then send.');
        } catch { setVoiceNote('Not heard: the recording could not be prepared in this browser.'); }
      };
      recRef.current = rec;
      rec.start();
      setRecording(true);
    } catch { setVoiceNote('Not recording: the microphone could not be opened.'); }
  };

  // W1024 - the avatar's colour said a mood read off the person's own words ("great" joyful, "error" frustrated,
  // "why" curious). The page says it has no persona (W451); the colour no longer moves.

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, isThinking]);

  const handleSend = async () => {
    if (!input.trim() || isThinking) return;

    const userMessage = { role: 'user', content: input };
    setMessages(prev => [...prev, userMessage]);
    setInput('');
    setIsThinking(true);

    //  W3315 (AP-16, P17.16; merged round G31) - the answer is read by lib/agui.ts's aguiPost, the one AG-UI client: the
    //  run is kept on the server, a dropped connection resumes from the last event read, and the stop ends the run.
    //  W1024 - a refusal is said by its reason (aguiPost's refusalOf sentence), and the AI is not said offline over it
    const ctl = new AbortController();
    stopRef.current = ctl;
    let timedOut = false;
    const timeoutId = setTimeout(() => { timedOut = true; ctl.abort(); }, 35000);
    const assistantMessage: CeoMessage = { role: 'assistant', content: '' };
    let shown = false;
    let started = false;   // the server opened the run: a failure after it is the run's, said as such
    let streamError = false;
    let failed = '';
    const show = () => {
      const first = !shown;
      shown = true;
      const now = { ...assistantMessage };
      setMessages(prev => (first ? [...prev, now] : [...prev.slice(0, -1), now]));
    };
    await aguiPost<any>('/api/v138/ceo/chat',
      { message: input, context: messages.map(({ role, content }) => ({ role, content })),
        scope: new URLSearchParams(window.location.search).get('vsb') || 'workstation' },
      data => {
        clearTimeout(timeoutId);
        if (!data || typeof data !== 'object') return;
        assistantMessage.content += data.content ?? '';
        if (data.done && data.error) {
          // the fabric raised: nothing served — no badge, and the pill says offline (never 'floor')
          assistantMessage.content += `\n[${data.error}]`;
          streamError = true;
        } else if (data.done) {
          // the terminal frame names WHO served the answer and what it was grounded in
          assistantMessage.servedBy = data.served_by ?? null;
          assistantMessage.isExternal = !!data.is_external;
          assistantMessage.grounding = data.grounding ?? null;
          assistantMessage.groundingConflicts = data.grounding_conflicts ?? [];
          setLastProv({ servedBy: data.served_by ?? null, isExternal: !!data.is_external });
        }
        show();
      },
      () => undefined,
      why => { failed = why; },
      { signal: ctl.signal, onEvent: ev => { clearTimeout(timeoutId); if (ev.type === 'RUN_STARTED') started = true; } },
    );
    clearTimeout(timeoutId);
    stopRef.current = null;
    if (failed.startsWith('Failed (HTTP ')) {
      setMessages(prev => [...prev, { role: 'assistant', content: `Not answered. ${failed}` }]);
    } else if (timedOut || (failed && !shown && !started)) {
      setAiStatus('offline');
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: timedOut
          ? "Request timed out — the AI engine is taking too long to respond. It may still be loading the model. Please try again in a moment."
          : "The AI backend is currently unreachable. Ensure the Workstation backend server is running, then retry.",
      }]);
    } else if (failed) {
      //  the run failed after it had answered part: what arrived stays, and the failure is said after it
      assistantMessage.content += `\n[${failed}]`;
      show();
      setAiStatus('offline');
      setLastProv(null);
    } else if (!ctl.signal.aborted || shown) {
      setAiStatus(streamError ? 'offline' : 'online');
      if (streamError) setLastProv(null);
    }
    setIsThinking(false);
  };

  const handleClearConversation = () => {
    setMessages([{ role: 'assistant', content: GREETING }]);
    setLastProv(null);
    setFeedback({});
    setShowMenu(false);
  };

  const handleExportTranscript = () => {
    const blob = new Blob([JSON.stringify(messages, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `ceo-transcript-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
    setShowMenu(false);
  };

  const handleFeedback = (index: number, type: 'up' | 'down') => {
    setFeedback(prev => ({ ...prev, [index]: prev[index] === type ? undefined as any : type }));
  };

  return (
    <div className="flex flex-col h-[calc(100vh-14rem)] max-w-5xl mx-auto glass-card overflow-hidden">
      <header className="px-10 py-6 border-b border-white/5 flex justify-between items-center bg-surface/60 backdrop-blur-3xl">
        <div className="flex items-center gap-5">
          {/* Back / close */}
          <button
            type="button"
            onClick={() => navigate('/')}
            aria-label="Back to dashboard"
            title="Back to dashboard"
            className="p-2.5 bg-surface/80 border border-subtle rounded-xl hover:border-accent/50 transition-colors text-ink-muted hover:text-accent shrink-0"
          >
            <ChevronLeft size={18} />
          </button>

          <div className={`p-1 rounded-2xl transition-all duration-700 relative group bg-accent/20 shadow-[0_0_20px_rgba(100,255,218,0.2)] overflow-hidden`}>
            <div data-testid="ceo-avatar" className="w-14 h-14 bg-overlay rounded-xl flex items-center justify-center relative">
               <Bot size={28} className="text-accent relative z-10" />
               <motion.div
                 animate={{ scale: [1, 1.2, 1], opacity: [0.2, 0.4, 0.2] }}
                 transition={{ duration: 4, repeat: Infinity }}
                 className="absolute inset-0 bg-accent rounded-full blur-xl"
               ></motion.div>
            </div>
          </div>
          <div>
            <h2 className="text-xl font-black tracking-tight uppercase">AI CEO</h2>
            <div className="flex items-center gap-2 mt-1">
              {/* W451 — the pill reads from the LAST answer's provenance, never from a hard-wired state */}
              {aiStatus === 'online' && lastProv && (() => { const b = provenanceBadge(lastProv.servedBy, lastProv.isExternal); return (
                <span className={`text-xs font-semibold px-2 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>
              ); })()}
              {aiStatus === 'online' && !lastProv && (
                <><span className="w-2 h-2 rounded-full bg-slate-500" /><span className="text-xs font-black text-ink-muted uppercase tracking-widest">no answer yet — provenance shown per answer</span></>
              )}
              {aiStatus === 'offline' && (
                <><WifiOff size={11} className="text-danger" /><span className="text-xs font-black text-danger uppercase tracking-widest">AI Offline</span></>
              )}
            </div>
          </div>
        </div>

        <div className="flex gap-2 relative items-center">
          {/* Create Project CTA appears after first CEO exchange */}
          {messages.length > 1 && (
            <button
              type="button"
              onClick={() => navigate('/projects?realm=enterprise&domain=saas&new=1')}
              title="Create a project from this discussion"
              aria-label="Create project"
              className="flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold border border-accent/40 text-accent hover:bg-accent/10 transition-colors"
            >
              <FolderPlus size={12} /> New Project
            </button>
          )}
          {aiStatus !== 'online' && (
            <button
              type="button"
              onClick={async () => {
                    // Ledger cluster 3 — this used to just flip the pill to 'online', showing a dead
                    // backend as healthy. It now performs a REAL health check.
                    setAiStatus('offline');   // neutral while the check runs
                    try {
                      const r = await fetch('/api/v1/native-ai/status');
                      setAiStatus(r.ok ? 'online' : 'offline');
                    } catch { setAiStatus('offline'); }
                  }}
              title="Retry connection"
              aria-label="Retry connection"
              className="flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold border border-warn/30 text-warn hover:bg-warn/10 transition-colors"
            >
              <RefreshCw size={12} /> Retry
            </button>
          )}
          <button
            type="button"
            aria-label="More options"
            title="More options"
            onClick={() => setShowMenu(prev => !prev)}
            className="p-3 bg-surface/80 border border-subtle rounded-xl hover:border-accent/50 transition-colors text-ink-muted hover:text-accent"
          >
             <MoreHorizontal size={18} />
          </button>
          <button
            type="button"
            aria-label="Close CEO chat"
            title="Close"
            onClick={() => navigate('/')}
            className="p-3 bg-surface/80 border border-subtle rounded-xl hover:border-danger/50 transition-colors text-ink-muted hover:text-danger"
          >
            <X size={18} />
          </button>
          {showMenu && (
            <div className="absolute right-0 top-full mt-2 w-56 bg-surface border border-subtle rounded-xl shadow-2xl overflow-hidden z-20">
              <button
                type="button"
                onClick={handleExportTranscript}
                className="w-full text-left px-5 py-3 text-xs font-bold text-ink-secondary hover:bg-white/5 hover:text-accent transition-colors"
              >
                Export Transcript
              </button>
              <button
                type="button"
                onClick={handleClearConversation}
                className="w-full text-left px-5 py-3 text-xs font-bold text-ink-secondary hover:bg-white/5 hover:text-danger transition-colors"
              >
                Clear Conversation
              </button>
            </div>
          )}
        </div>
      </header>

      <div ref={scrollRef} className="flex-1 overflow-y-auto p-10 space-y-8 custom-scrollbar">
        <AnimatePresence initial={false}>
          {messages.map((m, i) => (
            <motion.div
              key={i}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              <div className={`flex gap-6 max-w-[80%] ${m.role === 'user' ? 'flex-row-reverse' : ''}`}>
                <div className={`w-12 h-12 rounded-2xl flex items-center justify-center flex-shrink-0 shadow-lg ${
                  m.role === 'user' ? 'bg-accent-2/20 text-accent-2' : 'bg-surface border border-white/5 text-accent'
                }`}>
                  {m.role === 'user' ? <User size={24} /> : <Bot size={24} />}
                </div>
                <div className="space-y-3">
                   <div data-testid="ceo-message" className={`p-6 rounded-[2rem] text-sm font-bold leading-relaxed shadow-xl ${
                     m.role === 'user'
                       ? 'bg-accent-2/10 border border-accent-2/20 text-ink rounded-tr-none'
                       : 'bg-surface/80 border border-subtle text-ink-secondary rounded-tl-none'
                   }`}>
                     {/* W1238 - a reply is rendered as formatted text: printed as {m.content}, the floor's frame reached the
                         reader as raw markdown. A person's own words are shown as typed. */}
                     {m.role === 'assistant' ? <RichText text={m.content} /> : m.content}
                   </div>
                   {m.role === 'assistant' && m.servedBy !== undefined && (() => { const b = provenanceBadge(m.servedBy, m.isExternal); return (
                     <div className="flex flex-wrap items-center gap-2 ml-2">
                       <span className={`text-xs font-semibold px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>
                       {m.grounding && <span data-testid="ceo-grounding-cited" className="text-xs text-ink-muted" title={[m.grounding.cited_basis, m.grounding.recited_basis].filter(Boolean).join(' · ') || 'what the answer was handed'}>{/* W627 (FU-526) — handed is not used: the chip says what the answer NAMES */}handed {m.grounding.directives ?? 0} directive{m.grounding.directives === 1 ? '' : 's'} · {m.grounding.objectives ?? 0} objective{m.grounding.objectives === 1 ? '' : 's'} · the answer names {m.grounding.cited?.directives ?? 0} and {m.grounding.cited?.objectives ?? 0}{/* W801 (FU-982 R3[9]) - on the floor the records are recited after the reply, and said apart from what it named */}{m.grounding.recited ? ` · recited as stored, not answered from: ${m.grounding.recited.directives ?? 0} and ${m.grounding.recited.objectives ?? 0}` : ''}{/* W1240 - the plan's open items recited, or that they could not be read */}{m.grounding.recited && m.grounding.recited.plan_items !== undefined ? (m.grounding.recited.plan_items === null ? ' · the plan\'s items: unavailable' : ` · the plan's items recited: ${m.grounding.recited.plan_items}`) : ''} · scope {m.grounding.scope}</span>}
                       {/* W574 (M1 R3.2) — the answer printed a "## Board directives" section with
                           three bullets while the chip beside it said "grounded in 0 directives".
                           A count the reader has to cross-check against the prose is not a
                           disclosure; the contradiction is named here, where the answer is. */}
                       {(m.groundingConflicts ?? []).map((c: any, ci: number) => (
                         <span key={ci} data-testid="ceo-grounding-conflict" title={c?.basis}
                               className="text-xs font-semibold px-1.5 py-0.5 rounded bg-warn/20 text-warn">
                           {c?.items} unrecorded {c?.section}
                         </span>
                       ))}
                       {m.grounding?.withheld && <p data-testid="ceo-withheld" className="w-full text-xs text-ink-muted">{m.grounding.withheld}</p>}
                     </div>
                   ); })()}
                   {m.role === 'assistant' && (
                     <div className="flex gap-3 ml-2 items-center">
                        {/* W627 (FU-526) — these sat in opacity-0 under an ancestor with no `group`, so they never
                            showed; and a rating is kept on this page only, which the label now says */}
                        <span className="text-xs text-ink-muted">rating stays on this page — not sent</span>
                        <button
                          type="button"
                          aria-label="Helpful"
                          title="Helpful"
                          onClick={() => handleFeedback(i, 'up')}
                          className={`p-2 transition-colors ${feedback[i] === 'up' ? 'text-accent' : 'hover:text-accent'}`}
                        ><ThumbsUp size={14} fill={feedback[i] === 'up' ? 'currentColor' : 'none'} /></button>
                        <button
                          type="button"
                          aria-label="Not helpful"
                          title="Not helpful"
                          onClick={() => handleFeedback(i, 'down')}
                          className={`p-2 transition-colors ${feedback[i] === 'down' ? 'text-danger' : 'hover:text-danger'}`}
                        ><ThumbsDown size={14} fill={feedback[i] === 'down' ? 'currentColor' : 'none'} /></button>
                     </div>
                   )}
                </div>
              </div>
            </motion.div>
          ))}
          {isThinking && (
            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex justify-start">
               <div className="flex gap-4 items-center p-6 bg-accent/5 border border-accent/10 rounded-[2rem] rounded-tl-none">
                  <div className="flex gap-1">
                     <div className="w-1.5 h-1.5 bg-accent rounded-full animate-bounce"></div>
                     <div className="w-1.5 h-1.5 bg-accent rounded-full animate-bounce [animation-delay:0.2s]"></div>
                     <div className="w-1.5 h-1.5 bg-accent rounded-full animate-bounce [animation-delay:0.4s]"></div>
                  </div>
                  <span className="text-xs font-black text-accent uppercase tracking-widest">Synthesis in progress...</span>
                  <button type="button" onClick={stopRun} aria-label="Stop the run"
                          className="ml-2 flex items-center gap-1 px-3 py-1 rounded-xl border border-subtle text-ink text-xs font-bold">
                    <Square size={12} fill="currentColor" /> Stop
                  </button>
               </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <div className="p-8 bg-surface/60 border-t border-white/5 backdrop-blur-3xl">
        <div className="max-w-4xl mx-auto mb-3 empty:hidden"><SendOutside doors={['/api/v138/ceo/chat']} /></div>
        <div className="relative max-w-4xl mx-auto">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleSend()}
            placeholder="Ask the AI CEO — priorities, the plan, the C-Suite…"
            className="w-full bg-canvas/80 border border-subtle rounded-[2rem] py-6 pl-8 pr-36 text-lg focus:outline-none focus:border-accent/50 transition-all shadow-2xl font-bold"
          />
          <button
            type="button"
            onClick={toggleVoice}
            aria-label={recording ? 'Stop recording' : VOICE_CONTROL}
            title={voice.said}
            data-testid="ceo-voice"
            aria-disabled={!voice.on}
            className={`absolute right-20 top-1/2 -translate-y-1/2 p-4 rounded-2xl border transition-all ${voice.on ? 'border-accent/50 text-accent hover:bg-accent/10' : 'border-subtle text-ink-muted cursor-not-allowed'}`}
          >
            {recording ? <Square size={20} /> : <Mic size={20} />}
          </button>
          <button
            type="button"
            onClick={handleSend}
            disabled={isThinking}
            aria-label="Send message"
            title="Send message"
            className="absolute right-3 top-1/2 -translate-y-1/2 p-4 bg-accent text-accent-ink rounded-2xl hover:scale-105 transition-all shadow-lg"
          >
            <Send size={22} />
          </button>
        </div>
        <p data-testid="ceo-voice-said" className="max-w-4xl mx-auto mt-2 text-xs text-ink-muted">{voiceNote || voice.said}</p>
        <RunKept className="max-w-4xl mx-auto mt-1" />
      </div>
    </div>
  );
};
