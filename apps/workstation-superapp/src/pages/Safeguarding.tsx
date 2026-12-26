// G162 (FU-3475) - THE SAFEGUARDING PAGE: the concerns children sent, for the safeguarding lead at their own sign-in.
// The list (GET /api/v1/child-mode/safeguarding) says when each was sent and what stands, and no word of any. Opening one
// is an act of its own (POST .../open): the server writes down who opened it and when before it answers with the words.
// "Dealt with" takes a note and the words typed out; "Open it again" takes a reason; nothing here deletes. No concern's
// id, child or sender is ever in the page's address, the browser tab, a heading or a message: a concern is "Concern 2",
// its place in the queue. The words are held by this page only while the concern is on screen, and the boxes ask the
// browser not to check their spelling, which some browsers do by sending the text away. Every sentence about the
// platform, the lead and where help is comes from the server (agentic_core/auth/child_accounts.py).
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { flushSync } from 'react-dom';
import { ApiError, apiJson, errorMessage } from '../lib/api';

interface Act { act: string; at: string; by: string; note?: string }
interface Row { id: string; number: number; at: string | null; waiting: boolean; read: number; last_read: string | null; acts: Act[] }
interface Opened extends Row {
  text: string; child: string; child_account: string; page: string; openings: { at: string; by: string }[];
}
//  security review of G162: to an administrator while no lead is known, `waits` says whether one waits, and no row is sent;
//  `unread_said` says how many concerns could not be read
interface Queue {
  lead: boolean; messages: Row[]; order?: string; cannot: string; type_this?: string; note_most?: number;
  help: { place: string; said: string }[]; name_a_lead?: string[]; waits?: string; unread_said?: string;
}
//  tells the notice above every page (components/SafeguardingLeadNotice.tsx) to ask again whether one waits
const changedQueue = () => window.dispatchEvent(new CustomEvent('ws:safeguarding'));

const QUEUE = '/api/v1/child-mode/safeguarding';
//  said by the page itself when the server's own help could not be read
export const IF_DANGER = 'If a child is in immediate danger, call 999 now.';

const refusal = (e: unknown) => (e instanceof ApiError && e.status !== 401 ? e.detail : errorMessage(e));

export const when = (iso: string | null): string => {
  const d = iso ? new Date(iso) : null;
  return d && !Number.isNaN(d.getTime())
    ? d.toLocaleString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' })
    : 'a time its record does not say';
};
const times = (n: number) => (n === 1 ? 'once' : n === 2 ? 'twice' : `${n} times`);
const rowSaid = (r: Row) => {
  const last = r.acts[r.acts.length - 1];
  const read = r.read === 0 ? 'Nobody has read it yet.' : `Read ${times(r.read)}, last on ${when(r.last_read)}.`;
  return `Sent on ${when(r.at)}. ${last ? `Marked ${last.act} on ${when(last.at)}. ` : ''}${read}`;
};

const box = 'w-full rounded-lg border border-subtle bg-surface text-ink p-2 text-base';
const button = 'min-h-[44px] px-4 py-2 rounded-lg bg-accent text-accent-ink text-sm font-semibold disabled:opacity-60';
const quiet = 'min-h-[44px] px-4 py-2 rounded-lg border border-subtle bg-surface-raised text-ink text-sm font-semibold';
const h2 = 'text-lg font-bold text-ink';

//  a link the server's sentence holds is drawn as one; the sentence is otherwise as it came
const WithLink: React.FC<{ said: string }> = ({ said }) => (
  <>{said.split(/(https:\/\/[^\s,)]+)/).map((p, i) => (p.startsWith('https://')
    ? <a key={i} href={p} target="_blank" rel="noreferrer" className="underline text-info break-all">{p}</a> : p))}</>
);

const Concern: React.FC<{ c: Opened; typeThis: string; noteMost: number; back: () => void; changed: (r: Row) => void }> = (
  { c, typeThis, noteMost, back, changed }) => {
  const [note, setNote] = useState('');
  const [typed, setTyped] = useState('');
  const [failed, setFailed] = useState('');
  const [busy, setBusy] = useState(false);
  const top = useRef<HTMLHeadingElement>(null);
  useEffect(() => { top.current?.focus(); }, [c.id]);
  const act = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true); setFailed('');
    try {
      const said = note.trim();
      const r = await apiJson<Row>(`${QUEUE}/${encodeURIComponent(c.id)}/${c.waiting ? 'dealt-with' : 'reopen'}`,
        { method: 'POST', body: c.waiting ? { note, typed } : { note } });
      setNote(''); setTyped('');
      //  the answer carries no note back: the one just written is the last act's
      changed({ ...r, acts: r.acts.map((a, i) => (i === r.acts.length - 1 ? { ...a, note: said } : { ...a, note: c.acts[i]?.note })) });
      top.current?.focus();
    } catch (err) { setFailed(refusal(err)); } finally { setBusy(false); }
  };
  return (
    <article data-testid="concern" aria-labelledby="concern-title" className="space-y-4 rounded-xl border border-subtle bg-surface p-4">
      <button type="button" data-testid="concern-back" onClick={back} className={quiet}>Close it and go back to the list</button>
      <h2 id="concern-title" ref={top} tabIndex={-1} className={h2}>Concern {c.number}: {c.waiting ? 'waiting' : 'dealt with'}</h2>
      <dl className="text-sm text-ink-secondary space-y-1">
        <div><dt className="inline font-semibold">Sent on: </dt><dd className="inline">{when(c.at)}</dd></div>
        <div><dt className="inline font-semibold">Sent by: </dt><dd className="inline break-words" data-testid="concern-child">{c.child} (account {c.child_account})</dd></div>
        {c.page && <div><dt className="inline font-semibold">Sent from the page: </dt><dd className="inline break-all">{c.page}</dd></div>}
      </dl>
      <div className="space-y-1">
        <h3 className="text-base font-semibold text-ink">What was written</h3>
        <blockquote data-testid="concern-words" dir="auto" className="whitespace-pre-wrap break-words border-s-4 border-accent ps-3 text-base text-ink">{c.text}</blockquote>
      </div>
      <div className="space-y-1">
        <h3 className="text-base font-semibold text-ink">What was done</h3>
        {c.acts.length === 0 ? <p className="text-sm text-ink-secondary">Nothing is written down yet.</p> : (
          <ol data-testid="concern-acts" className="list-decimal ms-5 space-y-2 text-sm text-ink-secondary">
            {c.acts.map((a, i) => (
              <li key={i}><span className="font-semibold">Marked {a.act} on {when(a.at)} by {a.by}.</span>
                <span dir="auto" className="block whitespace-pre-wrap break-words">{a.note}</span></li>
            ))}
          </ol>
        )}
      </div>
      <details className="text-sm text-ink-secondary">
        <summary className="cursor-pointer py-3 font-semibold">Who has read this: {times(c.openings.length)}</summary>
        <ul data-testid="concern-openings" className="list-disc ms-5">
          {c.openings.map((o, i) => <li key={i} className="break-words">{when(o.at)}, by {o.by}</li>)}
        </ul>
      </details>
      <form data-testid="concern-act" onSubmit={e => { void act(e); }} className="space-y-3 border-t border-subtle pt-4">
        <h3 className="text-base font-semibold text-ink">{c.waiting ? 'Mark it dealt with' : 'Open it again'}</h3>
        <label className="block text-sm text-ink" htmlFor="concern-note">
          {c.waiting ? 'What was done, and who was told' : 'Why it is opened again'}
        </label>
        <textarea id="concern-note" data-testid="concern-note" value={note} onChange={e => setNote(e.target.value)} rows={4} required
          maxLength={noteMost} spellCheck={false} autoComplete="off" className={box} />
        {c.waiting && (
          <>
            <label className="block text-sm text-ink" htmlFor="concern-typed">Type the words “{typeThis}” to say you mean it</label>
            <input id="concern-typed" data-testid="concern-typed" value={typed} onChange={e => setTyped(e.target.value)} required
              spellCheck={false} autoComplete="off" autoCapitalize="none" className={box} />
          </>
        )}
        <p className="text-xs text-ink-secondary">The date and the time are added for you. Nothing is deleted: the concern and every note are kept.</p>
        {failed && <p role="alert" data-testid="concern-failed" className="text-sm font-semibold text-danger">{failed}</p>}
        <button type="submit" disabled={busy} data-testid="concern-send" className={button}>
          {c.waiting ? 'Mark it dealt with' : 'Open it again'}
        </button>
      </form>
    </article>
  );
};

export const Safeguarding: React.FC = () => {
  const [q, setQ] = useState<Queue | null>(null);
  const [failed, setFailed] = useState('');
  const [opened, setOpened] = useState<Opened | null>(null);
  const [notOpened, setNotOpened] = useState('');
  const [status, setStatus] = useState('');
  const [busy, setBusy] = useState(false);
  const back = useRef<string | null>(null);
  const live = useRef(true);

  const read = useCallback(async () => {
    try {
      const got = await apiJson<Queue>(QUEUE);
      if (live.current) { setQ(got); setFailed(''); }
    } catch (e) {
      if (live.current) { setQ(null); setOpened(null); setFailed(refusal(e)); }
    }
  }, []);
  useEffect(() => {
    live.current = true;
    void read();
    //  a change of who is signed in, here or in another tab: nothing of the last person's reading stays on screen
    const changed = () => { setOpened(null); setQ(null); setStatus(''); setNotOpened(''); void read(); };
    const stored = (e: StorageEvent) => { if (e.key === 'workstation_token' || e.key === null) changed(); };
    //  a page left by an address or a link is kept whole by the browser for its Back button: not with a concern on it
    const left = () => flushSync(() => { setOpened(null); setStatus(''); });
    window.addEventListener('pagehide', left);
    window.addEventListener('ws:identity', changed);
    window.addEventListener('storage', stored);
    return () => { live.current = false; window.removeEventListener('pagehide', left); window.removeEventListener('ws:identity', changed); window.removeEventListener('storage', stored); };
  }, [read]);
  //  closing a concern gives the keyboard back to the button that opened it
  useEffect(() => {
    if (!opened && back.current) { document.getElementById(back.current)?.focus(); back.current = null; }
  }, [opened, q]);

  const open = async (r: Row) => {
    if (busy) return;
    setBusy(true); setNotOpened(''); setStatus('');
    try {
      const c = await apiJson<Opened>(`${QUEUE}/${encodeURIComponent(r.id)}/open`, { method: 'POST' });
      if (live.current) setOpened(c);
    } catch (e) { if (live.current) setNotOpened(`Concern ${r.number} was not opened. ${refusal(e)}`); } finally { if (live.current) setBusy(false); }
  };
  const close = () => { back.current = opened ? `concern-open-${opened.number}` : null; setOpened(null); void read(); };

  const waiting = q?.messages.filter(r => r.waiting) ?? [];
  const done = q?.messages.filter(r => !r.waiting) ?? [];
  const list = (rows: Row[]) => (
    <ul className="space-y-3">
      {rows.map(r => (
        <li key={r.id} className="rounded-xl border border-subtle bg-surface p-4 space-y-2">
          <h3 className="text-base font-semibold text-ink">Concern {r.number}{r.waiting && r.read === 0 ? ': not read yet' : ''}</h3>
          <p className="text-sm text-ink-secondary">{rowSaid(r)}</p>
          <button type="button" id={`concern-open-${r.number}`} data-testid="concern-open" disabled={busy} onClick={() => { void open(r); }}
            className={r.waiting ? button : quiet}>Read concern {r.number}</button>
        </li>
      ))}
    </ul>
  );
  return (
    <div data-testid="safeguarding-page" className="mx-auto max-w-3xl space-y-6 pb-24">
      <h1 className="text-2xl font-bold text-ink">Safeguarding</h1>
      <p className="text-sm text-ink-secondary">What children told us through “Tell someone”, for the safeguarding lead to read and act on.</p>
      {failed && (
        <div role="alert" data-testid="safeguarding-failed" className="space-y-2 rounded-xl border border-danger/40 bg-danger/5 p-4">
          <p className="text-sm font-semibold text-danger">{failed}</p>
          <p className="text-sm text-ink">{IF_DANGER}</p>
        </div>
      )}
      {!q && !failed && <p className="text-sm text-ink-secondary">Reading the list…</p>}
      {q && (
        <>
          <section aria-labelledby="sg-help" data-testid="safeguarding-help" className="space-y-2 rounded-xl border border-danger/40 bg-danger/5 p-4">
            <h2 id="sg-help" className={h2}>If a child may be in danger</h2>
            <p data-testid="safeguarding-cannot" className="text-sm font-semibold text-ink">{q.cannot}</p>
            <dl className="space-y-2 text-sm text-ink">
              {q.help.map(h => (
                <div key={h.place}><dt className="font-semibold">{h.place}</dt><dd className="break-words"><WithLink said={h.said} /></dd></div>
              ))}
            </dl>
          </section>
          {q.name_a_lead && (
            <section aria-labelledby="sg-lead" data-testid="safeguarding-name-a-lead" className="space-y-2 rounded-xl border border-warn/40 bg-warn/5 p-4">
              <h2 id="sg-lead" className={h2}>Name a safeguarding lead</h2>
              {q.name_a_lead.map(s => <p key={s} className="text-sm text-ink break-words">{s}</p>)}
            </section>
          )}
          {q.unread_said && (
            <p role="alert" data-testid="safeguarding-unread" className="rounded-xl border border-danger/40 bg-danger/5 p-4 text-sm font-semibold text-danger">{q.unread_said}</p>
          )}
          {!q.lead ? <p data-testid="safeguarding-waits" className="text-base font-semibold text-ink">{q.waits}</p> : opened ? (
            <Concern c={opened} typeThis={q.type_this ?? ''} noteMost={q.note_most ?? 2000} back={close}
              changed={r => { changedQueue(); setOpened(o => (o ? { ...o, ...r } : o)); setStatus(`Concern ${r.number} is now marked ${r.acts[r.acts.length - 1].act}.`); }} />
          ) : (
            <>
              <section aria-labelledby="sg-waiting" className="space-y-3">
                <h2 id="sg-waiting" className={h2}>Waiting: {waiting.length}</h2>
                <p className="text-sm text-ink-secondary">{q.order} Each time one is read, who read it and when is written down.</p>
                {notOpened && <p role="alert" data-testid="safeguarding-not-opened" className="text-sm font-semibold text-danger">{notOpened}</p>}
                {waiting.length ? <div data-testid="safeguarding-waiting">{list(waiting)}</div>
                  : <p data-testid="safeguarding-none" className="text-sm text-ink">No concern is waiting.</p>}
              </section>
              <section aria-labelledby="sg-done" className="space-y-3">
                <h2 id="sg-done" className={h2}>Dealt with: {done.length}</h2>
                {done.length ? <div data-testid="safeguarding-done">{list(done)}</div> : <p className="text-sm text-ink-secondary">None is marked dealt with.</p>}
              </section>
            </>
          )}
        </>
      )}
      <p role="status" data-testid="safeguarding-status" className="text-sm font-semibold text-ink">{status}</p>
    </div>
  );
};

export default Safeguarding;
