// W2204 (merged round R03; P9.4 clause 12) - AN ENTITY'S CHANNELS AND MESSAGES, in three panes: the caller's channels,
// the selected channel's messages, and the thread of the message picked. Everything is read from the channel routes
// (agentic_core/api/comms.py) and said as they say it: a refusal (404 for an id that names nothing of the caller's,
// 423 for the hold or with sign-in off) in the server's own words with nothing drawn. New messages arrive over the
// entity's stream and are announced in a polite live region; when the stream drops, the page catches up by sequence.
// Nothing here says anything of another reader: who has read a message, or whether anyone is here now. Keyboard:
// the arrow keys move through the channels and the messages, Enter opens, Escape closes the thread. Colours are the
// design tokens' names only; nothing moves for a reader who asks for reduced motion.
// Review 2 (2026-12-05): the read marker says only what the page showed (the last message drawn, every page of a long
// channel fetched in turn), never the channel's last number; a catch-up starts after the last message drawn; the live
// region does not announce the reader's own message; a stream the server refuses is said.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { HoldMark } from '../components/HoldMark';   // G81 - this section names its hold
import { Link, useSearchParams } from 'react-router-dom';
import { ApiError, apiJson, errorMessage } from '../lib/api';
import { aguiFeed, NO_STREAM } from '../lib/agui';   // W3315 (AP-16) - the one AG-UI client reads the live feed
import { AiDrafter } from '../components/org/AiDrafter';   // W2206 (G17) - the channel's AI drafter
import { BetweenChannel } from '../components/org/BetweenChannel';   // G82 (FU-2987) - the channel shared with another entity

// FU-2279 (merged round G59; P9.7 clause 8) - a meeting's chat channel names its meeting in the channel header (its
// title, start and state, sent only to a reader of that meeting) and opens it in the entity's Organisation tab.
export interface MeetingOfChannel { meeting_id: string; title: string; starts_at: string; state: string }
export interface ChannelRow {
  channel_id: string; kind: string; title: string; members: string[]; archived: boolean; may_post: boolean;
  last_seq: number | null; yours: { read_up_to: number; delivered_up_to: number }; meeting?: MeetingOfChannel;
  not_read?: string; may_repair?: boolean;      // FU-3068 - its record cannot be read: the refusal's words
  repaired?: RepairedRow;                       // G164 - told to everyone in it: when, by whom, what it took
}
export interface RepairedRow { at: string; by: string; messages: number; last: number }
export interface LinkRow { kind: string; id: string | null; opens: boolean; title: string }
export interface MessageRow {
  message_id: string; channel_id: string; seq: number; author_label: string; yours: boolean; body: string | null;
  removed: string | null; edited: boolean; at: string; reply_to: string | null; needs_ack: boolean;
  acknowledged_by_you: boolean; links: LinkRow[]; acknowledgements?: { label: string; at: string }[];
}
interface ChannelsAnswer { vsb_id: string; channels: ChannelRow[]; not_encrypted: string; who_reads: string }
interface PageAnswer { channel_id: string; messages: MessageRow[]; last_seq: number; more: boolean }

export const NOT_ENCRYPTED =
  "Messages are stored on the platform's server and are readable by it; they are not end-to-end encrypted.";

const head = 'text-xs font-semibold text-accent-2';
const pane = 'rounded-xl border border-subtle bg-overlay p-3 min-h-[12rem]';
const small = 'text-xs text-ink-muted leading-relaxed';

function keyOf(): string {
  return `m-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

export const Messages: React.FC = () => {
  const [params] = useSearchParams();
  const [typed, setTyped] = useState('');
  const vsb = (params.get('entity') || typed).trim();
  const base = `/api/v1/org/${encodeURIComponent(vsb)}/channels`;
  const [answer, setAnswer] = useState<ChannelsAnswer | null>(null);
  const [refused, setRefused] = useState('');
  const [open, setOpen] = useState<string>('');
  const [msgs, setMsgs] = useState<MessageRow[]>([]);
  const [thread, setThread] = useState<string>('');
  const [draft, setDraft] = useState('');
  const [said, setSaid] = useState('');
  const [live, setLive] = useState('');
  const [removing, setRemoving] = useState<{ id: string; typed: string } | null>(null);
  //  FU-3068 - the repair of a channel whose record cannot be read, by a person in it: asked, what it would take said by the server,
  //  and done only with the last number they type back
  const [repair, setRepair] = useState<{ asked: boolean; typed: string; busy: boolean; said: string }>(
    { asked: false, typed: '', busy: false, said: '' });
  //  G164 review 2 - a channel that can be read and not written in (part of its record is torn): the refusal's words, so
  //  that the repair is offered here too, beside its messages
  const [stuck, setStuck] = useState<{ id: string; words: string } | null>(null);
  const openRef = useRef(open);
  openRef.current = open;
  const baseRef = useRef(base);
  baseRef.current = base;
  const lastRef = useRef(0);

  useEffect(() => {
    setAnswer(null); setRefused(''); setOpen(''); setMsgs([]);
    if (!vsb) return;
    apiJson<ChannelsAnswer>(base).then(setAnswer).catch(e => setRefused(errorMessage(e)));
  }, [base, vsb]);

  const load = useCallback((channelId: string, since = 0) => {
    apiJson<PageAnswer>(`${base}/${encodeURIComponent(channelId)}/messages?since_seq=${since}&limit=200`)
      .then(r => {
        if (openRef.current !== channelId) return;
        setMsgs(prev => {
          const have = new Set(prev.map(m => m.message_id));
          return since ? [...prev, ...r.messages.filter(m => !have.has(m.message_id))] : r.messages;
        });
        //  the last message this page drew, not the channel's last number: a long channel comes a page at a time
        const shown = r.messages.reduce((n, m) => Math.max(n, m.seq), since);
        lastRef.current = Math.max(lastRef.current, shown);
        if (shown > since) {
          apiJson(`${base}/${encodeURIComponent(channelId)}/read`, { method: 'PUT', body: { seq: shown } })
            .catch(e => setSaid(errorMessage(e)));
        }
        if (r.more && shown > since) load(channelId, shown);
      })
      .catch(e => { if (openRef.current === channelId) failed(channelId, e); });
  }, [base]);

  const failed = (channelId: string, e: unknown) => {
    setSaid(errorMessage(e));
    if (e instanceof ApiError && e.status === 503) setStuck({ id: channelId, words: errorMessage(e) });
  };
  const unread = answer?.channels.find(c => c.channel_id === open && c.not_read);
  const held = stuck?.id === open ? answer?.channels.find(c => c.channel_id === open) : undefined;
  const lost = unread ?? (held && stuck ? { ...held, not_read: stuck.words, may_repair: true } : undefined);
  const lostId = unread?.channel_id;
  useEffect(() => { setRepair({ asked: false, typed: '', busy: false, said: '' }); setStuck(null); }, [open, base]);
  useEffect(() => {
    if (!open) return;
    setThread(''); lastRef.current = 0;
    if (lostId === open) { setMsgs([]); return; }        // nothing of it can be read, so nothing is asked of it
    load(open, 0);
  }, [open, load, lostId]);

  const askRepair = (last: number | null) => {
    if (!lost || repair.busy) return;
    const asked = { base, id: lost.channel_id };
    const here = () => openRef.current === asked.id && baseRef.current === asked.base;
    setRepair(r => ({ ...r, asked: true, busy: true, said: '' }));
    apiJson<{ took: { messages: number; last: number } }>(`${asked.base}/${encodeURIComponent(asked.id)}/repair`,
      { method: 'POST', body: { confirm_last: last } })
      .then(async r => {
        const again = await apiJson<ChannelsAnswer>(asked.base);
        if (!here()) return;
        setAnswer(again); setStuck(null);
        setRepair({ asked: false, typed: '', busy: false, said: '' });
        setSaid(`The channel's record was written again from the ${r.took.messages} message(s) present, numbered up to ${r.took.last}.`);
      })
      .catch(e => { if (here()) setRepair(r => ({ ...r, busy: false, said: errorMessage(e) })); });
  };

  //  the entity's stream: each new message of the open channel is added and announced; a drop is caught up by seq
  useEffect(() => {
    if (!answer || !vsb) return;
    //  W3315 (AP-16, P17.16; merged round G31) - the feed is read by lib/agui.ts's aguiFeed, the one AG-UI client (a live
    //  feed, not a run: nothing is kept or resumed; a drop is caught up by seq when a channel is opened, as before)
    let stopped = false;
    const feed = aguiFeed<{ event?: string; note?: string; message?: MessageRow }>(`${base}/stream`,
      ev => {
        if (stopped || !ev || typeof ev !== 'object') return;
        if (ev.event === 'message' && ev.message) {
          const m = ev.message;
          if (!m.yours) setLive(`New message from ${m.author_label}`);
          if (m.channel_id === openRef.current) setMsgs(prev => prev.some(x => x.message_id === m.message_id) ? prev : [...prev, m]);
        } else if (ev.event === 'gap' && openRef.current) {
          load(openRef.current, lastRef.current);
        } else if (ev.event === 'access ended') {
          setSaid(ev.note || 'The stream has ended.');
        }
      },
      () => undefined,
      why => {
        if (stopped) return;
        //  CHANGED ON PURPOSE (2026-12-05, after W2204) - W1013: a refusal's reason is said (refusalOf's sentence)
        setSaid(why.startsWith('Failed (HTTP ') || why === NO_STREAM
          ? `New messages are not sent to this page as they arrive (${why}); they are caught up when a channel is opened.`
          : `The live feed stopped (${why}); messages are caught up when a channel is opened.`);
      },
      { onEnd: () => undefined });
    return () => { stopped = true; feed.close(); };
  }, [answer, base, vsb, load]);

  const send = () => {
    if (!open || !draft.trim()) return;
    const body: Record<string, unknown> = { body: draft, idempotency_key: keyOf() };
    if (thread) body.reply_to = thread;
    apiJson<{ message: MessageRow; said: string | null }>(`${base}/${encodeURIComponent(open)}/messages`,
      { method: 'POST', body })
      .then(r => {
        setDraft(''); setSaid(r.said || ''); setStuck(null);
        setMsgs(prev => prev.some(x => x.message_id === r.message.message_id) ? prev : [...prev, r.message]);
      })
      .catch(e => failed(open, e));
  };

  const act = (m: MessageRow, path: string, body?: unknown) => {
    apiJson<{ message: MessageRow }>(`${base}/${encodeURIComponent(open)}/messages/${encodeURIComponent(m.message_id)}/${path}`,
      { method: 'POST', body })
      .then(r => { setSaid(''); setRemoving(null); setMsgs(prev => prev.map(x => x.message_id === m.message_id ? r.message : x)); })
      .catch(e => failed(open, e));
  };

  const arrows = (e: React.KeyboardEvent<HTMLElement>, ids: string[], current: string, pick: (id: string) => void) => {
    const i = ids.indexOf(current);
    if (e.key === 'ArrowDown' && ids.length) { e.preventDefault(); pick(ids[Math.min(ids.length - 1, i + 1)]); }
    if (e.key === 'ArrowUp' && ids.length) { e.preventDefault(); pick(ids[Math.max(0, i - 1)]); }
    if (e.key === 'Escape') setThread('');
  };

  const top = msgs.filter(m => !m.reply_to);
  const replies = msgs.filter(m => m.reply_to === thread);
  const picked = msgs.find(m => m.message_id === thread);
  const channel = answer?.channels.find(c => c.channel_id === open);

  const Message: React.FC<{ m: MessageRow }> = ({ m }) => (
    <li data-testid={`message-${m.seq}`} className="rounded-lg border border-subtle p-2 space-y-1">
      <p className="text-xs text-ink-muted">#{m.seq} · {m.author_label} · {m.at}{m.edited ? ' · edited' : ''}</p>
      {m.removed ? <p className="text-xs italic text-ink-muted">{m.removed}</p>
        : <p className="text-[12px] text-ink-secondary whitespace-pre-wrap">{m.body}</p>}
      {m.links.map((l, i) => <p key={i} className="text-xs text-ink-muted">{l.opens ? `${l.kind}: ${l.title}` : l.title}</p>)}
      <div className="flex gap-2">
        {!m.reply_to && <button type="button" className="text-xs text-accent-2" onClick={() => setThread(m.message_id)}>Thread</button>}
        {m.needs_ack && !m.yours && !m.acknowledged_by_you && !m.removed &&
          <button type="button" className="text-xs text-accent-2" onClick={() => act(m, 'ack')}>Acknowledge</button>}
        {m.yours && !m.removed && <button type="button" className="text-xs text-warn"
          onClick={() => setRemoving({ id: m.message_id, typed: '' })}>Remove…</button>}
      </div>
      {m.acknowledgements && <p className="text-xs text-ink-muted">Acknowledged by {m.acknowledgements.length ? m.acknowledgements.map(a => a.label).join(', ') : 'nobody yet'}</p>}
      {removing?.id === m.message_id && (
        <div data-testid="remove-ask" className="space-y-1">
          <label className="text-xs text-ink-secondary">Remove this message from the view? Its versions are kept for the
            channel&apos;s members. Type its number ({m.seq}) to remove it.
            <input className="ml-2 w-16 rounded bg-surface text-ink-secondary px-1" value={removing.typed}
              onChange={e => setRemoving({ id: m.message_id, typed: e.target.value })} /></label>
          <button type="button" className="text-xs text-warn" disabled={removing.typed !== String(m.seq)}
            onClick={() => act(m, 'remove', { confirm_seq: m.seq })}>Remove</button>
          <button type="button" className="text-xs text-ink-muted" onClick={() => setRemoving(null)}>Keep it</button>
        </div>
      )}
    </li>
  );

  return (
    <div data-testid="messages-page" className="p-4 space-y-3 motion-reduce:transition-none">
      <HoldMark id="H44" />
      <h2 className={head}>Messages</h2>
      <p data-testid="messages-not-encrypted" className={small}>{NOT_ENCRYPTED}</p>
      {answer && <p data-testid="messages-who-reads" className={small}>{answer.who_reads}</p>}
      <div aria-live="polite" role="status" data-testid="messages-live" className="sr-only">{live}</div>
      {!params.get('entity') && (
        <label className="block text-xs text-ink-secondary">The entity whose channels to open (its id, as its cockpit shows it)
          <input data-testid="messages-entity" className="ml-2 rounded bg-surface text-ink-secondary px-2 py-1"
            value={typed} onChange={e => setTyped(e.target.value)} /></label>
      )}
      {refused && <p data-testid="messages-refused" role="alert" className="text-xs font-bold text-warn">{refused}</p>}
      {said && <p data-testid="messages-said" className="text-xs text-warn">{said}</p>}
      {answer && (
        <div className="grid gap-3 md:grid-cols-3">
          <section className={pane} aria-label="Channels">
            <h3 className={head}>Channels</h3>
            {answer.channels.length === 0 && <p data-testid="messages-no-channels" className={small}>You are in no channel of this entity yet.</p>}
            <ul data-testid="messages-channels" role="listbox" aria-label="Channels" tabIndex={0} className="space-y-1"
              aria-activedescendant={open ? `channel-option-${open}` : undefined}
              onKeyDown={e => arrows(e, answer.channels.map(c => c.channel_id), open, setOpen)}>
              {answer.channels.map(c => (
                <li key={c.channel_id} id={`channel-option-${c.channel_id}`} role="option" aria-selected={c.channel_id === open}
                  data-testid={`channel-${c.channel_id}`}
                  className={`cursor-pointer rounded px-2 py-1 text-xs ${c.channel_id === open ? 'bg-surface-raised text-ink-secondary' : 'text-ink-secondary'}`}
                  onClick={() => setOpen(c.channel_id)}>
                  {c.title || c.kind} <span className="text-ink-muted">({c.kind}{c.archived ? ', archived' : ''}{c.not_read ? ', cannot be read' : ''})</span>
                </li>
              ))}
            </ul>
          </section>
          <section className={pane} aria-label="Messages">
            <h3 className={head}>{channel ? channel.title || channel.kind : 'Messages'}</h3>
            {channel?.meeting && (
              <p data-testid="messages-channel-meeting" className={small}>
                This is the chat of the meeting {channel.meeting.title}, starting {channel.meeting.starts_at} ({channel.meeting.state}).{' '}
                <Link data-testid="messages-open-meeting" className="underline text-accent-2"
                  to={`/vsb-cockpit?vsb=${encodeURIComponent(vsb)}&tab=org&meeting=${encodeURIComponent(channel.meeting.meeting_id)}`}>
                  Open the meeting
                </Link>
              </p>
            )}
            {channel && <p className={small}>Members: {channel.members.join(', ')}</p>}
            <ul data-testid="messages-list" aria-label="Messages in this channel" tabIndex={0} className="space-y-2"
              onKeyDown={e => arrows(e, top.map(m => m.message_id), thread, setThread)}>
              {top.map(m => <Message key={m.message_id} m={m} />)}
            </ul>
            {channel?.may_post && (
              <div className="mt-2 flex gap-2">
                <textarea data-testid="messages-draft" aria-label="Write a message" maxLength={4000}
                  className="flex-1 rounded bg-surface text-ink-secondary p-2 text-[12px]" value={draft}
                  onChange={e => setDraft(e.target.value)} />
                <button type="button" data-testid="messages-send" className="text-xs text-accent-2" onClick={send}>Send</button>
              </div>
            )}
            {channel?.repaired && (
              <p data-testid="messages-repaired" className={small}>This channel&apos;s record was repaired
                on {channel.repaired.at} by {channel.repaired.by}: the {channel.repaired.messages} message(s) present were
                kept, numbered up to {channel.repaired.last}.</p>
            )}
            {lost && (
              <div data-testid="messages-lost" className="space-y-2">
                <p role="alert" className="text-xs font-bold text-warn">{lost.not_read}</p>
                {lost.may_repair ? (
                  <>
                    <button type="button" data-testid="messages-repair" className="text-xs text-accent-2" disabled={repair.busy}
                      onClick={() => askRepair(null)}>Ask what a repair would take</button>
                    {repair.said && <p data-testid="messages-repair-said" role="alert" className="text-xs text-warn">{repair.said}</p>}
                    {repair.asked && (
                      <p className="space-x-2">
                        <label className="text-xs text-ink-secondary">The last number, typed back
                          <input data-testid="messages-repair-last" inputMode="numeric"
                            className="ml-2 w-16 rounded bg-surface text-ink-secondary px-1" value={repair.typed}
                            onChange={e => setRepair(r => ({ ...r, typed: e.target.value.trim() }))} /></label>
                        <button type="button" data-testid="messages-repair-do" className="text-xs text-warn"
                          disabled={repair.busy || !/^\d+$/.test(repair.typed)}
                          onClick={() => askRepair(Number(repair.typed))}>Repair the channel</button>
                      </p>
                    )}
                  </>
                ) : <p className={small}>Only the people in it can repair it.</p>}
              </div>
            )}
            {channel && !lost && <AiDrafter vsbId={vsb} channelId={channel.channel_id} messageIds={top.filter(m => !m.removed).map(m => m.message_id)} />}
          </section>
          <section className={pane} aria-label="Thread">
            <h3 className={head}>Thread</h3>
            {picked ? (
              <ul data-testid="messages-thread" className="space-y-2">
                <Message m={picked} />
                {replies.map(m => <Message key={m.message_id} m={m} />)}
              </ul>
            ) : <p className={small}>Pick a message to read its replies (Escape closes it).</p>}
          </section>
        </div>
      )}
      {/*  G82 (FU-2987) - its own gate and hold (H67), so it is asked apart from this entity's own channels */}
      {vsb && <BetweenChannel vsbId={vsb} />}
    </div>
  );
};

export default Messages;
