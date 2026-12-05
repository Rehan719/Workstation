/**
 * W443 — the Agent Collaboration Hub's first surface.
 *
 * The hub's 7 backend ops (messages, SSE stream, registry, work-order letterbox) were live,
 * unauthenticated HTTP with zero consumers — a real bus with no riders, and handoffs were
 * write-only files nobody could see. This panel makes the whole thing VISIBLE and honest:
 *   • the participants list splits external registrations (usually empty — said plainly)
 *     from the swarm's live platform roster;
 *   • the message feed shows stored history and live SSE events, and posting reports how
 *     many live subscribers actually received the message;
 *   • the work-order letterbox renders every handoff with its true status — "recorded"
 *     means recorded: no executor is subscribed and nothing runs these automatically.
 */
import React, { useEffect, useRef, useState } from 'react';
import { errorMessage } from '../../lib/api';   // W1015 - a caught failure, said as what it was
import { refusalOf } from '../../lib/stream';   // W1025 - a refused read by its reason
import { ReadFailures, useReadFailures, silenceIsRight } from '../../components/ReadFailures';   // W931
import { bodyOrNull, bodyDetail } from '../../lib/api';   // W982; W1013: bodyDetail
import { Card, Button } from '@workstation/ui';
import { Radio, Loader2, AlertCircle, ShieldCheck, Send, Inbox, Users } from 'lucide-react';
import { Technical } from '../TechnicalDetails';   // W1257 - how the feed is carried is a technical label
import { PAGE_SIGN_IN_CHANGED_EVENT } from '../../lib/pageSignIn';   // W1750
import { RichText } from '../RichText';   // W2701 - a floor or model answer is drawn clean, never raw markdown or the floor's own notes

interface HubMsg {
  id: string; timestamp: string; sender_id: string; sender_role: string;
  posted_by?: string; channel: string; content: string;
}
interface Handoff {
  handoff_id: string; created_at: string; from_agent: string; to_agent: string;
  task_title: string; task_description: string; priority: string;
  status: string; status_note?: string; filed_by?: string;
}

const AgentHubPanel: React.FC = () => {
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();   // W931 - a read that fails is said
  const [agents, setAgents] = useState<any>(null);
  const [msgs, setMsgs] = useState<HubMsg[]>([]);
  // W443 refuter catch: a failed message load was swallowed into msgs=[] and rendered the
  // honest-looking "quiet bus" empty state — a false statement over a failed read.
  //  W1066 - what the bus's read said: the reason it failed, or that it answered (only then is it said as empty)
  const [msgsErr, setMsgsErr] = useState('');
  const [msgsListed, setMsgsListed] = useState(false);
  const [handoffs, setHandoffs] = useState<Handoff[] | null>(null);
  //  W1752 (FU-2038) - with sign-in on, whose each listing is, in the route's words (the work-order listing says the
  //  messages' too, since the message listing answers a bare list)
  const [listed, setListed] = useState<{ work_orders_basis?: string; messages_basis?: string }>({});
  //  W1066 - the letterbox's failed read, with its reason; and a refused move, said on its own work-order
  const [handoffsErr, setHandoffsErr] = useState('');
  const [moveErr, setMoveErr] = useState<{ id: string; why: string } | null>(null);
  const [loadErr, setLoadErr] = useState('');
  // 'sse' = live EventSource; 'polling' = auth mode fallback (EventSource cannot carry the
  // bearer header, so under auth the stream 401s — refuter catch); 'off' = no live channel
  const [feedMode, setFeedMode] = useState<'off' | 'sse' | 'polling'>('off');
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [err, setErr] = useState('');
  const esRef = useRef<EventSource | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const jget = (url: string) => fetch(url).then(async r => {
    if (!r.ok) throw new Error(await refusalOf(r));   // W1025
    return r.json();
  });

  const loadMsgs = () =>
    jget('/api/v1/hub/messages?limit=30')
      .then(d => { setMsgs(d); setMsgsErr(''); setMsgsListed(true); })
      .catch(e => setMsgsErr(errorMessage(e)));

  const loadAll = () => {
    setLoadErr('');
    //  W1025 - it said "Hub unreachable" over a refusal too
    jget('/api/v1/hub/agents').then(setAgents).catch(e => setLoadErr(`The hub's agents were not read: ${errorMessage(e)}`));
    loadMsgs();
    jget('/api/v1/hub/handoffs?limit=20').then(d => {
      setHandoffs(d.handoffs); setHandoffsErr('');
      setListed({ work_orders_basis: d.work_orders_basis, messages_basis: d.messages_basis });   // W1752
    })
      .catch(e => { setHandoffs(null); setHandoffsErr(errorMessage(e)); });
  };

  useEffect(() => {
    loadAll();
    // live feed — a real SSE stream (single-process, at-most-once; a 'gap' event means this
    // client was slow and missed history). EventSource cannot send the auth bearer header, so
    // when the stream errors (e.g. auth enabled → 401) we fall back to honest 10s polling
    // through fetch, which the app's auth layer does cover.
    const es = new EventSource('/api/v1/hub/stream');
    esRef.current = es;
    es.onopen = () => {
      setFeedMode('sse');
      if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; }
    };
    es.onerror = () => {
      setFeedMode(prev => {
        if (prev !== 'polling' && !pollRef.current) {
          pollRef.current = setInterval(loadMsgs, 10000);
        }
        return 'polling';
      });
    };
    es.onmessage = e => {
      try {
        const payload = JSON.parse(e.data);
        if (payload.event === 'message' && payload.data) {
          setMsgs(prev => [payload.data, ...prev].slice(0, 50));
        }
      } catch { silenceIsRight('a hub stream frame that is not a message (a heartbeat or a gap) has nothing to render')(); }
    };
    //  W1750 (FU-2031) - a stream opened for the last person feeds nobody once another tab signs in as someone else
    const onSignInChanged = () => {
      es.close();
      if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; }
      setFeedMode('off');
    };
    window.addEventListener(PAGE_SIGN_IN_CHANGED_EVENT, onSignInChanged);
    return () => {
      window.removeEventListener(PAGE_SIGN_IN_CHANGED_EVENT, onSignInChanged);
      es.close(); if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  const post = async () => {
    setBusy(true); setNotice(''); setErr('');
    try {
      const r = await fetch('/api/v1/hub/message', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sender_id: 'owner-console', sender_role: 'USER', content: draft }),
      });
      //  W982 - the status before the body (W927's rule): a refusal that is not JSON says its status
      const d = r.ok ? await r.json() : await bodyOrNull(r);
      if (!r.ok) { setErr(bodyDetail(d, `HTTP ${r.status}`)); setBusy(false); return; }   // W1013 - a field check by its field
      // W443 refuter catch: "(including this panel)" was claimed unconditionally — it is only
      // true when THIS panel's stream is actually connected; and without the SSE echo the
      // poster's own message never appeared until a remount, so refetch when not live.
      //  W1752 (FU-2042) - with sign-in on the count is of the streams the answer names (a person's own), said in its
      //  words: 0 never says that no one else's stream received it
      const basis = typeof d.delivered_basis === 'string' && d.delivered_basis.trim() ? d.delivered_basis : '';
      setNotice(basis
        ? (d.delivered_to_live_subscribers > 0
          ? `Delivered live to ${d.delivered_to_live_subscribers} stream(s), counted as ${basis}.`
          : `Stored — none of the streams counted received it; counted as ${basis}.`)
        : d.delivered_to_live_subscribers > 0
        ? `Delivered live to ${d.delivered_to_live_subscribers} subscriber(s)${feedMode === 'sse' ? ' (including this panel)' : ''}.`
        : 'Stored — no live subscribers received it (nothing on the platform consumes hub messages by itself).');
      setDraft('');
      if (feedMode !== 'sse') loadMsgs();
    } catch (e: any) { setErr(errorMessage(e)); }
    setBusy(false);
  };

  const moveStatus = async (id: string, status: 'in_progress' | 'done') => {
    setMoveErr(null);
    try {
      const r = await fetch(`/api/v1/hub/handoffs/${id}/status`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status }),
      });
      if (!r.ok) { const d = await bodyOrNull(r); setMoveErr({ id, why: `Not moved: Failed (HTTP ${r.status}): ${bodyDetail(d, 'no reason given')}` }); return; }   // W1013, W1066
      jget('/api/v1/hub/handoffs?limit=20').then(d => { clearRead('the handoffs'); setHandoffs(d.handoffs); }).catch(noteRead('the handoffs'));
    } catch (e: any) { setMoveErr({ id, why: `Not moved: ${errorMessage(e)}` }); }
  };

  return (
    <div className="space-y-6">
      <ReadFailures failures={readFailures} />
      <header>
        <p className="text-[10px] font-black uppercase tracking-[0.3em] text-highlight mb-1">Respiratory layer · Agent Hub</p>
        <h2 className="text-2xl font-black tracking-tight text-white uppercase italic">Agent Collaboration Hub</h2>
        <p className="text-slate-500 text-xs font-bold mt-1 max-w-3xl leading-relaxed">
          A real file-backed message bus with a live SSE stream — shown exactly as occupied as it is.
          <span className="text-amber-400"> No platform module consumes hub messages yet; work-orders are records, not executions.</span>
        </p>
        {loadErr && <p role="alert" className="text-[10px] font-bold text-vital mt-2">{loadErr}</p>}
      </header>

      {/* participants */}
      <Card className="p-5">
        <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-500 flex items-center gap-2 mb-3">
          <Users size={13} /> Participants
        </h3>
        <div className="grid grid-cols-1 @[560px]:grid-cols-2 gap-4">
          <div>
            <p className="text-[9px] font-black uppercase tracking-widest text-slate-600 mb-1.5">Registered sessions</p>
            {agents === null ? null : (agents.registered?.length ?? 0) === 0
              ? (agents.registrations_basis
                ? <p data-testid="hub-registered-withheld" className="text-[10px] text-slate-600 italic">{`none of yours is listed — ${agents.registrations_basis}`}</p>
                : <p className="text-[10px] text-slate-600 italic">none — no external agent session has registered on the hub</p>)
              : agents.registered.map((a: any) => (
                <p key={a.agent_id} className="text-[10px] text-slate-300 font-mono">
                  {a.agent_id} <span className="text-slate-600">· {a.role} · last active {String(a.last_active).slice(0, 19)}</span>
                </p>
              ))}
          </div>
          <div>
            <p className="text-[9px] font-black uppercase tracking-widest text-slate-600 mb-1.5">Platform roster (role definitions — not running agents)</p>
            <div className="flex flex-wrap gap-1.5">
              {(agents?.platform_roster ?? []).map((a: any) => (
                <span key={a.id} className="px-2 py-0.5 rounded-md bg-slate-900 border border-slate-800 text-[9px] font-bold text-slate-400" title={a.expertise}>
                  {a.role}
                </span>
              ))}
            </div>
          </div>
        </div>
        {agents?.note && <p className="text-[9px] text-slate-600 italic mt-3">{agents.note}</p>}
      </Card>

      {/* message feed + post */}
      <Card className="p-5">
        <div className="flex items-center justify-between gap-3 flex-wrap mb-3">
          <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-500 flex items-center gap-2">
            <Radio size={13} /> Message bus
          </h3>
          {/* W1257 - the feed said in plain words; how it is carried (a live stream, or a read every 10 seconds
              when the stream cannot be opened, as with sign-in on) is a technical label */}
          <div className="flex items-center gap-2 flex-wrap">
            <span data-testid="hub-feed-plain" className={`text-[10px] font-bold px-2 py-0.5 rounded ${feedMode === 'sse' ? 'bg-emerald-500/15 text-emerald-400' : feedMode === 'polling' ? 'bg-slate-800 text-slate-300' : 'bg-slate-800 text-slate-500'}`}>
              {feedMode === 'sse' ? 'Live: new messages appear as they arrive.'
                : feedMode === 'polling' ? 'Updates every 10 seconds.'
                : 'Connecting…'}
            </span>
            {feedMode !== 'off' && (
              <Technical>
                <span data-testid="hub-feed-technical" className="text-[8px] font-black uppercase px-2 py-0.5 rounded bg-slate-900 text-slate-500">
                  {feedMode === 'sse' ? 'stream connected (SSE)' : 'polling every 10s — live SSE unavailable (auth mode or stream error)'}
                </span>
              </Technical>
            )}
          </div>
        </div>
        <div className="flex items-end gap-2 mb-4">
          <div className="flex-1">
            <input value={draft} onChange={e => setDraft(e.target.value)} aria-label="hub message"
              placeholder="post to the general channel as USER…"
              className="w-full bg-slate-900 border border-slate-800 rounded-xl p-2.5 text-xs text-white focus:outline-none focus:border-highlight/50" />
          </div>
          <Button onClick={post} disabled={busy || !draft.trim()} className="flex items-center gap-1.5 bg-highlight text-sovereign text-[10px]">
            {busy ? <Loader2 size={12} className="animate-spin" /> : <Send size={12} />} Post
          </Button>
        </div>
        {notice && <p className="text-emerald-400 text-[10px] font-bold mb-2 flex items-center gap-1.5"><ShieldCheck size={12} /> {notice}</p>}
        {err && <p className="text-vital text-[10px] font-bold mb-2 flex items-center gap-1.5"><AlertCircle size={12} /> {err}</p>}
        <div className="space-y-1.5 max-h-72 overflow-y-auto">
          {msgsErr && <p role="alert" data-testid="hub-messages-unread" className="text-[10px] font-bold text-vital">The message feed could not be read: {msgsErr} This is not a quiet bus.</p>}
          {!msgsErr && msgsListed && msgs.length === 0 && (listed.messages_basis
            ? <p data-testid="hub-messages-withheld" className="text-[10px] text-slate-600 italic">{`no messages of yours are listed — ${listed.messages_basis}`}</p>
            : <p className="text-[10px] text-slate-600 italic">no messages — the bus is real, and currently quiet</p>)}
          {msgs.map(m => (
            <div key={m.id} className="p-2.5 rounded-lg bg-slate-950 border border-slate-900">
              <div className="flex items-center justify-between gap-2 text-[9px] font-mono text-slate-600">
                <span><span className="text-slate-400 font-bold">{m.sender_id}</span> · {m.sender_role} · #{m.channel}</span>
                <span>{String(m.timestamp).slice(0, 19)}</span>
              </div>
              {/* W2701 - an agent's message is drawn by the shared renderer; the Owner's own words (USER) as typed */}
              {m.sender_role === 'USER'
                ? <p className="text-xs text-slate-300 mt-1 whitespace-pre-wrap break-words">{m.content}</p>
                : <div className="text-xs text-slate-300 mt-1 break-words space-y-1"><RichText text={m.content} /></div>}
            </div>
          ))}
        </div>
      </Card>

      {/* work-order letterbox */}
      <Card className="p-5">
        <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-500 flex items-center gap-2 mb-1">
          <Inbox size={13} /> Work-order letterbox (handoffs)
        </h3>
        <p className="text-[10px] text-slate-500 font-bold mb-3">
          Structured work-orders filed via the hub. <span className="text-amber-400">Records only — no executor is
          subscribed; nothing runs these automatically.</span> A person (or a future consumer behind an Owner
          approval gate) moves their status here.
        </p>
        {handoffsErr && <p role="alert" data-testid="hub-handoffs-unread" className="text-[10px] font-bold text-vital">The letterbox could not be read: {handoffsErr} No work-order is listed.</p>}
        {handoffs !== null && handoffs.length === 0 && (listed.work_orders_basis
          ? <p data-testid="hub-handoffs-withheld" className="text-[10px] text-slate-600 italic">{`no work-orders of yours are listed — ${listed.work_orders_basis}`}</p>
          : <p className="text-[10px] text-slate-600 italic">no work-orders filed</p>)}
        <div className="space-y-2">
          {(handoffs ?? []).map(h => (
            <div key={h.handoff_id} className="p-3 rounded-xl bg-slate-950 border border-slate-900">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <p className="text-sm font-black text-white truncate">{h.task_title}</p>
                <div className="flex items-center gap-1.5 shrink-0">
                  <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${h.priority === 'critical' ? 'bg-vital/15 text-vital' : h.priority === 'high' ? 'bg-amber-500/15 text-amber-400' : 'bg-slate-800 text-slate-400'}`}>{h.priority}</span>
                  <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${h.status === 'done' ? 'bg-emerald-500/15 text-emerald-400' : h.status === 'in_progress' ? 'bg-aura/15 text-aura' : 'bg-slate-800 text-slate-400'}`}>{h.status}</span>
                </div>
              </div>
              <p className="text-[10px] text-slate-500 mt-1 line-clamp-2">{h.task_description}</p>
              <div className="flex items-center justify-between gap-2 mt-1.5">
                <p className="text-[9px] font-mono text-slate-600">{h.from_agent} → {h.to_agent} · {String(h.created_at).slice(0, 19)}</p>
                <div className="flex items-center gap-1.5">
                  {h.status === 'recorded' && (
                    <button type="button" onClick={() => moveStatus(h.handoff_id, 'in_progress')}
                      className="text-[9px] font-black uppercase text-aura hover:underline">claim</button>
                  )}
                  {h.status !== 'done' && (
                    <button type="button" onClick={() => moveStatus(h.handoff_id, 'done')}
                      className="text-[9px] font-black uppercase text-emerald-400 hover:underline">mark done</button>
                  )}
                </div>
              </div>
              {h.status_note && <p className="text-[9px] text-slate-600 italic mt-1">{h.status_note}</p>}
              {moveErr && moveErr.id === h.handoff_id && (
                <p role="alert" data-testid="hub-handoff-move-error" className="text-[9px] font-bold text-vital mt-1">{moveErr.why}</p>
              )}
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};

export default AgentHubPanel;
