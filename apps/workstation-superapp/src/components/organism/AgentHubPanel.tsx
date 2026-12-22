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
import { aguiFeed, refusalOf, type AguiFeed } from '../../lib/agui';   // W1025 - a refused read by its reason; W3315 - the feed through the one AG-UI client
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
  // 'sse' = the live feed; 'polling' = the fallback when the feed is refused or drops (10s reads through fetch);
  // 'off' = no live channel. W3315 (AP-16): the feed is read by lib/agui.ts's aguiFeed (fetch, so the sign-in's
  // wrapper carries the bearer that EventSource never could)
  const [feedMode, setFeedMode] = useState<'off' | 'sse' | 'polling'>('off');
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [err, setErr] = useState('');
  const esRef = useRef<AguiFeed | null>(null);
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
    // client was slow and missed history), read as AG-UI by the one client (W3315). When the feed is refused or
    // drops we fall back to honest 10s polling through fetch.
    const es = aguiFeed<{ event?: string; data?: HubMsg }>('/api/v1/hub/stream',
      payload => {
        if (payload && payload.event === 'message' && payload.data) {
          const m = payload.data;
          setMsgs(prev => [m, ...prev].slice(0, 50));
        }
      },
      () => {
        setFeedMode('sse');
        if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; }
      },
      () => {
        setFeedMode(prev => {
          if (prev !== 'polling' && !pollRef.current) {
            pollRef.current = setInterval(loadMsgs, 10000);
          }
          return 'polling';
        });
      },
      { onProblem: silenceIsRight('a hub stream frame that is not a message (a heartbeat or a gap) has nothing to render') });
    esRef.current = es;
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
        <p className="text-xs font-black uppercase tracking-[0.3em] text-highlight mb-1">Respiratory layer · Agent Hub</p>
        <h2 className="text-2xl font-black tracking-tight text-ink uppercase italic">Agent Collaboration Hub</h2>
        <p className="text-ink-muted text-xs font-bold mt-1 max-w-3xl leading-relaxed">
          A real file-backed message bus with a live SSE stream — shown exactly as occupied as it is.
          <span className="text-warn"> No platform module consumes hub messages yet; work-orders are records, not executions.</span>
        </p>
        {loadErr && <p role="alert" className="text-xs font-bold text-danger mt-2">{loadErr}</p>}
      </header>

      {/* participants */}
      <Card className="p-5">
        <h3 className="text-xs font-semibold text-ink-muted flex items-center gap-2 mb-3">
          <Users size={13} /> Participants
        </h3>
        <div className="grid grid-cols-1 @[560px]:grid-cols-2 gap-4">
          <div>
            <p className="text-xs font-semibold text-ink-muted mb-1.5">Registered sessions</p>
            {agents === null ? null : (agents.registered?.length ?? 0) === 0
              ? (agents.registrations_basis
                ? <p data-testid="hub-registered-withheld" className="text-xs text-ink-muted italic">{`none of yours is listed — ${agents.registrations_basis}`}</p>
                : <p className="text-xs text-ink-muted italic">none — no external agent session has registered on the hub</p>)
              : agents.registered.map((a: any) => (
                <p key={a.agent_id} className="text-xs text-ink-secondary font-mono">
                  {a.agent_id} <span className="text-ink-muted">· {a.role} · last active {String(a.last_active).slice(0, 19)}</span>
                </p>
              ))}
          </div>
          <div>
            <p className="text-xs font-semibold text-ink-muted mb-1.5">Platform roster (role definitions — not running agents)</p>
            <div className="flex flex-wrap gap-1.5">
              {(agents?.platform_roster ?? []).map((a: any) => (
                <span key={a.id} className="px-2 py-0.5 rounded-md bg-surface border border-subtle text-xs font-bold text-ink-muted" title={a.expertise}>
                  {a.role}
                </span>
              ))}
            </div>
          </div>
        </div>
        {agents?.note && <p className="text-xs text-ink-muted italic mt-3">{agents.note}</p>}
      </Card>

      {/* message feed + post */}
      <Card className="p-5">
        <div className="flex items-center justify-between gap-3 flex-wrap mb-3">
          <h3 className="text-xs font-semibold text-ink-muted flex items-center gap-2">
            <Radio size={13} /> Message bus
          </h3>
          {/* W1257 - the feed said in plain words; how it is carried (a live stream, or a read every 10 seconds
              when the stream cannot be opened, as with sign-in on) is a technical label */}
          <div className="flex items-center gap-2 flex-wrap">
            <span data-testid="hub-feed-plain" className={`text-xs font-bold px-2 py-0.5 rounded ${feedMode === 'sse' ? 'bg-emerald-500/15 text-ok' : feedMode === 'polling' ? 'bg-surface-raised text-ink-secondary' : 'bg-surface-raised text-ink-muted'}`}>
              {feedMode === 'sse' ? 'Live: new messages appear as they arrive.'
                : feedMode === 'polling' ? 'Updates every 10 seconds.'
                : 'Connecting…'}
            </span>
            {feedMode !== 'off' && (
              <Technical>
                <span data-testid="hub-feed-technical" className="text-xs font-black uppercase px-2 py-0.5 rounded bg-surface text-ink-muted">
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
              className="w-full bg-surface border border-subtle rounded-xl p-2.5 text-xs text-ink focus:outline-none focus:border-highlight/50" />
          </div>
          <Button onClick={post} disabled={busy || !draft.trim()} className="flex items-center gap-1.5 bg-highlight text-accent-ink text-xs">
            {busy ? <Loader2 size={12} className="animate-spin" /> : <Send size={12} />} Post
          </Button>
        </div>
        {notice && <p className="text-ok text-xs font-bold mb-2 flex items-center gap-1.5"><ShieldCheck size={12} /> {notice}</p>}
        {err && <p className="text-danger text-xs font-bold mb-2 flex items-center gap-1.5"><AlertCircle size={12} /> {err}</p>}
        <div className="space-y-1.5 max-h-72 overflow-y-auto">
          {msgsErr && <p role="alert" data-testid="hub-messages-unread" className="text-xs font-bold text-danger">The message feed could not be read: {msgsErr} This is not a quiet bus.</p>}
          {!msgsErr && msgsListed && msgs.length === 0 && (listed.messages_basis
            ? <p data-testid="hub-messages-withheld" className="text-xs text-ink-muted italic">{`no messages of yours are listed — ${listed.messages_basis}`}</p>
            : <p className="text-xs text-ink-muted italic">no messages — the bus is real, and currently quiet</p>)}
          {msgs.map(m => (
            <div key={m.id} className="p-2.5 rounded-lg bg-overlay border border-subtle">
              <div className="flex items-center justify-between gap-2 text-xs font-mono text-ink-muted">
                <span><span className="text-ink-muted font-bold">{m.sender_id}</span> · {m.sender_role} · #{m.channel}</span>
                <span>{String(m.timestamp).slice(0, 19)}</span>
              </div>
              {/* W2701 - an agent's message is drawn by the shared renderer; the Owner's own words (USER) as typed */}
              {m.sender_role === 'USER'
                ? <p className="text-xs text-ink-secondary mt-1 whitespace-pre-wrap break-words">{m.content}</p>
                : <div className="text-xs text-ink-secondary mt-1 break-words space-y-1"><RichText text={m.content} /></div>}
            </div>
          ))}
        </div>
      </Card>

      {/* work-order letterbox */}
      <Card className="p-5">
        <h3 className="text-xs font-semibold text-ink-muted flex items-center gap-2 mb-1">
          <Inbox size={13} /> Work-order letterbox (handoffs)
        </h3>
        <p className="text-xs text-ink-muted font-bold mb-3">
          Structured work-orders filed via the hub. <span className="text-warn">Records only — no executor is
          subscribed; nothing runs these automatically.</span> A person (or a future consumer behind an Owner
          approval gate) moves their status here.
        </p>
        {handoffsErr && <p role="alert" data-testid="hub-handoffs-unread" className="text-xs font-bold text-danger">The letterbox could not be read: {handoffsErr} No work-order is listed.</p>}
        {handoffs !== null && handoffs.length === 0 && (listed.work_orders_basis
          ? <p data-testid="hub-handoffs-withheld" className="text-xs text-ink-muted italic">{`no work-orders of yours are listed — ${listed.work_orders_basis}`}</p>
          : <p className="text-xs text-ink-muted italic">no work-orders filed</p>)}
        <div className="space-y-2">
          {(handoffs ?? []).map(h => (
            <div key={h.handoff_id} className="p-3 rounded-xl bg-overlay border border-subtle">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <p className="text-sm font-black text-ink truncate">{h.task_title}</p>
                <div className="flex items-center gap-1.5 shrink-0">
                  <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${h.priority === 'critical' ? 'bg-vital/15 text-danger' : h.priority === 'high' ? 'bg-amber-500/15 text-warn' : 'bg-surface-raised text-ink-muted'}`}>{h.priority}</span>
                  <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${h.status === 'done' ? 'bg-emerald-500/15 text-ok' : h.status === 'in_progress' ? 'bg-accent/15 text-accent' : 'bg-surface-raised text-ink-muted'}`}>{h.status}</span>
                </div>
              </div>
              <p className="text-xs text-ink-muted mt-1 line-clamp-2">{h.task_description}</p>
              <div className="flex items-center justify-between gap-2 mt-1.5">
                <p className="text-xs font-mono text-ink-muted">{h.from_agent} → {h.to_agent} · {String(h.created_at).slice(0, 19)}</p>
                <div className="flex items-center gap-1.5">
                  {h.status === 'recorded' && (
                    <button type="button" onClick={() => moveStatus(h.handoff_id, 'in_progress')}
                      className="text-xs font-black uppercase text-accent hover:underline">claim</button>
                  )}
                  {h.status !== 'done' && (
                    <button type="button" onClick={() => moveStatus(h.handoff_id, 'done')}
                      className="text-xs font-black uppercase text-ok hover:underline">mark done</button>
                  )}
                </div>
              </div>
              {h.status_note && <p className="text-xs text-ink-muted italic mt-1">{h.status_note}</p>}
              {moveErr && moveErr.id === h.handoff_id && (
                <p role="alert" data-testid="hub-handoff-move-error" className="text-xs font-bold text-danger mt-1">{moveErr.why}</p>
              )}
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};

export default AgentHubPanel;
