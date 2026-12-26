// G52 (W1916, W1917; P6.8 clauses 1-3) - LIVE TEACHING SESSIONS, HELD (H15, inside the teaching circle's hold H28).
// The circle's named teacher schedules a one-to-one or group session with learners of their own circle; the room is
// browser to browser on the platform's own network, through the live core's own hook (components/live/useLiveRoom.ts:
// every peer connection made with no ICE servers; a candidate that is not a host candidate is never sent); chat and captions are typed by people; the screen share and whiteboard are
// the live core's own components; shared materials are passage ids shown from their named source. Recording and
// transcription are held for every account, and the page says so in the server's words. Everything shown is read
// from /api/v1/qep/teaching and said as the server says it; a held answer is shown as it comes.
// G70 (FU-2896; P6.8 clause 2) - BREAKOUTS: in a group session the teacher splits the room's people (by their peer ids,
// one group a line) and ends the split; a learner asks for the breakout they were put in, moves into it (the same live
// core, ?room=breakout) and back. The server decides everything (a group never mixes circles or institutions, and the
// children's safeguard holds in each); the page says its answers and refusals in its own words.
// G77 (FU-2985): while the learner is in their breakout, the session's main room is muted both ways (useLiveRoom's
// quiet: their microphone no longer reaches the main room and its audio no longer plays), and back in the session it is
// heard again; the learner stays joined to the main room, as the server needs.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { ScreenShare } from '../live/ScreenShare';
import { useLiveRoom } from '../live/useLiveRoom';
import { Whiteboard } from '../live/Whiteboard';

interface Session { id: string; kind: string; title: string; starts_at: string; minutes: number; state: string; you: string | null; teacher: string; learners: number }
interface Held { hold: string; held: boolean; opens_when: string | null; recording: string; said: string }
interface Joined { peer_id: string; peers: string[]; relay: string; you: string }
interface Line { seq: number; kind: string; text: string; label: string }
interface Material { seq: number; kind: string; ref: string; label: string }

const head = 'text-xs font-semibold text-accent-2';
const small = 'text-xs text-ink-muted leading-relaxed';
const act = 'text-xs font-bold text-accent underline disabled:text-ink-muted disabled:no-underline';
const field = 'bg-transparent border border-strong rounded px-1 text-xs';

interface Split { breakouts: { breakout_id: string; peers: string[] }[]; said: string }
interface Mine { breakout_id: string | null; groups: number; said: string }

export const MAIN_MUTED = "The session's room is muted while you are in your breakout: it does not hear you and you do not hear it.";

const BreakoutRoom: React.FC<{ base: string; onBack: () => void; onInside?: (inside: boolean) => void }> = ({ base, onBack, onInside }) => {
  const [said, setSaid] = useState('');
  const { joined, join, leave } = useLiveRoom<Joined>(`${base}/live`, setSaid, '?room=breakout');
  const inside = !!joined;
  useEffect(() => {
    onInside?.(inside);
    return () => { if (inside) onInside?.(false); };
  }, [inside, onInside]);
  return (
    <div className="space-y-1" aria-label="Your breakout room">
      {!joined
        ? <button type="button" className={act} onClick={() => { void join(); }}>Move into my breakout</button>
        : (
          <>
            <p className={small} data-testid="breakout-joined">In your breakout room{joined.peers.length ? ` with ${joined.peers.length} other(s)` : ''}.</p>
            {onInside && <p className={small} data-testid="main-room-muted">{MAIN_MUTED}</p>}
            <button type="button" className={act} onClick={() => leave(onBack)}>Back to the session</button>
          </>
        )}
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </div>
  );
};

interface Heard { item_id: string; kind: string; label: string; participant_label: string; text: string | null }

export const Breakouts: React.FC<{ base: string; teacher: boolean; group: boolean; peers: string[]; onInside?: (inside: boolean) => void }> = ({ base, teacher, group, peers, onInside }) => {
  const [groups, setGroups] = useState('');
  const [split, setSplit] = useState<Split | null>(null);
  const [mine, setMine] = useState<Mine | null>(null);
  const [said, setSaid] = useState('');
  if (!group) return null;
  const doSplit = (ev: React.FormEvent) => {
    ev.preventDefault();
    const g = groups.split('\n').map(l => l.split(',').map(x => x.trim()).filter(Boolean)).filter(l => l.length);
    if (!g.length) return;
    apiJson<Split>(`${base}/live/breakouts`, { method: 'POST', body: { groups: g } })
      .then(r => { setSplit(r); setSaid(r.said); }).catch(e => setSaid(errorMessage(e)));
  };
  const end = () => apiJson<{ ended: boolean; groups: number }>(`${base}/live/breakouts/end`, { method: 'POST' })
    .then(r => { setSplit(null); setSaid(r.ended ? `The ${r.groups} breakout(s) ended; everyone is back in the session's room.` : ''); })
    .catch(e => setSaid(errorMessage(e)));
  const find = () => apiJson<Mine>(`${base}/live/breakouts`).then(r => { setMine(r); setSaid(r.said); }).catch(e => setSaid(errorMessage(e)));
  return (
    <section className="space-y-1" aria-label="Breakouts" data-testid="breakouts">
      <p className={head}>Breakouts</p>
      {teacher ? (
        <>
          <p className={small}>People in the room now (peer ids): {peers.join(', ') || 'none yet'}</p>
          <form className="space-y-1" onSubmit={doSplit} aria-label="Split into breakouts">
            <label className="block text-xs text-ink-secondary">Groups: one line a group, peer ids separated by commas
              <textarea aria-label="Breakout groups" value={groups} rows={3} onChange={e => setGroups(e.target.value)} className={`${field} block w-full`} />
            </label>
            <button type="submit" className={act}>Split into breakouts</button>
          </form>
          {split && (
            <ul data-testid="breakouts-split">{split.breakouts.map(b => <li key={b.breakout_id} className="text-xs text-ink-secondary">Breakout {b.breakout_id}: {b.peers.join(', ')}</li>)}</ul>
          )}
          <button type="button" className={act} onClick={() => { void end(); }}>End the breakouts</button>
        </>
      ) : (
        <>
          <button type="button" className={act} onClick={() => { void find(); }}>Find my breakout</button>
          {mine && !mine.breakout_id && <p className={small} data-testid="breakout-none">You were not put in a breakout.</p>}
          {mine?.breakout_id && <BreakoutRoom base={base} onBack={() => setMine(null)} onInside={onInside} />}
        </>
      )}
      <p role="status" aria-live="polite" className={small} data-testid="breakouts-said">{said}</p>
    </section>
  );
};

const Room: React.FC<{ s: Session; onLeft: () => void }> = ({ s, onLeft }) => {
  const base = `/api/v1/qep/teaching/${encodeURIComponent(s.id)}`;
  const [lines, setLines] = useState<Line[]>([]);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [text, setText] = useState('');
  const [kind, setKind] = useState('chat');
  const [ref, setRef] = useState('');
  const [heard, setHeard] = useState<Heard[]>([]);   // G158 (FU-2895) - a machine's words for made-up recordings, each labelled so
  const [said, setSaid] = useState('');
  const seen = useRef(0);
  const { joined, join, leave: leaveRoom, shareScreen, quiet } = useLiveRoom<Joined>(`${base}/live`, setSaid);

  useEffect(() => {
    if (!joined) return undefined;
    const t = window.setInterval(() => {
      apiJson<{ lines: Line[] }>(`${base}/live/lines?since=${seen.current}`).then(r => {
        const got = Array.isArray(r?.lines) ? r.lines : [];
        if (got.length) { seen.current = got[got.length - 1].seq; setLines(l => [...l, ...got].slice(-100)); }
      }).catch(e => setSaid(errorMessage(e)));
      apiJson<{ materials: Material[] }>(`${base}/live/materials`).then(r => setMaterials(Array.isArray(r?.materials) ? r.materials : [])).catch(e => setSaid(errorMessage(e)));
    }, 1500);
    return () => window.clearInterval(t);
  }, [joined, base]);

  const leave = () => leaveRoom(onLeft);

  const say = (ev: React.FormEvent) => {
    ev.preventDefault();
    if (!text.trim()) return;
    apiJson(`${base}/live/lines`, { method: 'POST', body: { kind, text } }).then(() => setText('')).catch(e => setSaid(errorMessage(e)));
  };

  return (
    <div className="space-y-2" aria-label={`Session ${s.title}`}>
      {!joined ? (
        <button type="button" className={act} onClick={() => { void join(); }}>Join with audio</button>
      ) : (
        <>
          <p className={small} data-testid="teaching-relay">{joined.relay}</p>
          <button type="button" className={act} onClick={leave}>Leave</button>
          <ScreenShare base={`${base}/live`} onTrack={shareScreen} />
          <Whiteboard base={`${base}/live`} leads={joined.you === 'teacher'} />
          <p className={head}>Chat and captions (typed by people)</p>
          <ul className="space-y-1">{lines.map(l => <li key={l.seq} className="text-xs text-ink-secondary">{l.kind === 'caption' ? 'Caption' : 'Chat'} · {l.label}: <bdi dir="auto">{l.text}</bdi></li>)}</ul>
          <form className="flex gap-2 items-center" onSubmit={say}>
            <select aria-label="Line kind" value={kind} onChange={e => setKind(e.target.value)} className={field}><option value="chat">Chat</option><option value="caption">Caption</option></select>
            <input aria-label="Your line" value={text} maxLength={500} onChange={e => setText(e.target.value)} className={field} />
            <button type="submit" className={act}>Send</button>
          </form>
          <Breakouts base={base} teacher={joined.you === 'teacher'} group={s.kind === 'group'} peers={[joined.peer_id, ...joined.peers]} onInside={quiet} />
          <p className={head}>Shared materials</p>
          <ul>{materials.map(m => <li key={m.seq} className="text-xs text-ink-secondary">{m.kind} {m.ref} · {m.label}</li>)}</ul>
          {joined.you === 'teacher' && (
            <form className="flex gap-2 items-center" onSubmit={ev => { ev.preventDefault(); apiJson(`${base}/live/materials`, { method: 'POST', body: { kind: 'passage', ref } }).then(() => setRef('')).catch(e => setSaid(errorMessage(e))); }}>
              <input aria-label="Passage id" placeholder="surah:ayah" value={ref} maxLength={7} onChange={e => setRef(e.target.value)} className={field} />
              <button type="submit" className={act}>Share a passage</button>
            </form>
          )}
        </>
      )}
      <button type="button" className={act} onClick={() => apiJson(`${base}/records/capture`, { method: 'POST' }).catch(e => setSaid(errorMessage(e)))}>Record this session</button>
      <button type="button" className={act} onClick={() => apiJson<{ said: string; items: Heard[] }>(`${base}/records/transcribe`, { method: 'POST' }).then(r => { setHeard(r.items.filter(i => i.kind === 'transcript')); setSaid(r.said); }).catch(e => setSaid(errorMessage(e)))}>Transcribe the made-up recordings</button>
      {heard.length > 0 && <ul aria-label="Made-up transcripts" data-testid="teaching-transcripts">{heard.map(i => <li key={i.item_id} className="text-xs text-ink-secondary">{i.participant_label} ({i.label}): {i.text}</li>)}</ul>}
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </div>
  );
};

export const TeachingSession: React.FC<{ signedIn: boolean }> = ({ signedIn }) => {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [held, setHeld] = useState<Held | null>(null);
  const [refused, setRefused] = useState('');
  const [open, setOpen] = useState<string | null>(null);
  const [form, setForm] = useState({ kind: 'one_to_one', learners: '', starts_at: '', minutes: 45, title: '' });
  const [said, setSaid] = useState('');

  const load = useCallback(() => {
    if (!signedIn) return;
    apiJson<{ sessions: Session[]; held: Held }>('/api/v1/qep/teaching').then(r => {
      setSessions(Array.isArray(r?.sessions) ? r.sessions : []);
      setHeld(r?.held ?? null);
      setRefused('');
    }).catch(e => setRefused(e instanceof ApiError ? e.detail : errorMessage(e)));   // the server's own words
  }, [signedIn]);
  useEffect(load, [load]);

  if (!signedIn) return null;
  if (refused) return <section aria-label="Live teaching"><p className={head}>Live teaching</p><p role="alert" className="text-xs text-danger">{refused}</p></section>;
  const schedule = (ev: React.FormEvent) => {
    ev.preventDefault();
    apiJson('/api/v1/qep/teaching', { method: 'POST', body: { ...form, learners: form.learners.split(',').map(x => x.trim()).filter(Boolean) } })
      .then(() => { setSaid('Scheduled.'); load(); }).catch(e => setSaid(errorMessage(e)));
  };
  return (
    <section className="space-y-2" aria-label="Live teaching">
      {!held && <HoldMark id="H15" />}
      <p className={head}>Live teaching</p>
      {held && <p className={small} data-testid="teaching-held">{held.said} Held ({held.hold}) until {held.opens_when}. {held.recording}</p>}
      {sessions.length === 0 && <p className={small}>No teaching session is scheduled for you.</p>}
      <ul className="space-y-2">
        {sessions.map(s => (
          <li key={s.id} className="text-xs text-ink-secondary">
            {s.title} · {s.kind === 'one_to_one' ? 'one-to-one' : 'group'} · {s.starts_at} for {s.minutes} minutes · {s.state} · teacher: {s.teacher}
            {s.state === 'scheduled' && (open === s.id
              ? <Room s={s} onLeft={() => setOpen(null)} />
              : <button type="button" className={`${act} ms-2`} onClick={() => setOpen(s.id)}>Open</button>)}
          </li>
        ))}
      </ul>
      <form className="flex flex-wrap gap-2 items-center" onSubmit={schedule} aria-label="Schedule a session">
        <select aria-label="Kind" value={form.kind} onChange={e => setForm({ ...form, kind: e.target.value })} className={field}><option value="one_to_one">One-to-one</option><option value="group">Group</option></select>
        <input aria-label="Learners" placeholder="learners, comma separated" value={form.learners} onChange={e => setForm({ ...form, learners: e.target.value })} className={field} />
        <input aria-label="Starts at" placeholder="YYYY-MM-DDTHH:MMZ" value={form.starts_at} onChange={e => setForm({ ...form, starts_at: e.target.value })} className={field} />
        <input aria-label="Title" value={form.title} maxLength={120} onChange={e => setForm({ ...form, title: e.target.value })} className={field} />
        <button type="submit" className={act}>Schedule (the circle's teacher)</button>
      </form>
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </section>
  );
};

export default TeachingSession;
