// G82 (FU-2987; P9.4 clause 6) - THE CHANNEL THIS ENTITY SHARES WITH ANOTHER, on the Messages page. It is open only while
// an agreement both owners made names it, and held (H67): every refusal is said in the server's own words with nothing
// drawn, and an id that is another entity's reads exactly as one that names nothing. Each message is another person's
// words: drawn as text inside a fence that says what it is, never as a link, a control or an instruction. Colours are
// the design tokens' names only.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, apiJson, errorMessage } from '../../lib/api';

export interface BetweenRow {
  message_id: string; seq: number; from_entity: string; to_entity: string; at: string; author_label: string;
  yours: boolean; material: { untrusted: string; fence: string } | null; removed: string | null;
}
interface Repaired { at: string; by: string; messages: number; last: number }
interface BetweenAnswer {
  vsb_id: string; other: string; messages: BetweenRow[]; more: boolean; fence: string; repaired?: Repaired | null;
}

const PAGE = 200;
//  the server could not read part of the record: the answer the repair is offered on
const torn = (e: unknown) => e instanceof ApiError && e.status === 503;

function keyOf(): string {
  return `b-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

export const BetweenChannel: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [typed, setTyped] = useState('');
  const [other, setOther] = useState('');
  const [rows, setRows] = useState<BetweenRow[] | null>(null);
  const [fence, setFence] = useState('');
  const [said, setSaid] = useState('');
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  //  FU-3068 - the author's own message, asked first: its number typed back before anything is sent
  const [removing, setRemoving] = useState<{ id: string; typed: string } | null>(null);
  const [busy, setBusy] = useState(false);
  //  G164 (the Owner's ruling of 26 Dec 2026) - a channel whose record cannot be read is repaired by a person who has
  //  written in it: asked, what it would take said by the server, and done only with the last number they type back
  const [lost, setLost] = useState(false);
  const [repaired, setRepaired] = useState<Repaired | null>(null);
  const [repair, setRepair] = useState({ asked: false, typed: '', busy: false, said: '' });
  //  a message sent again after a lost answer keeps its key, so it is stored once; new words take a new key
  const key = useRef<{ words: string; key: string } | null>(null);
  const now = useRef('');
  now.current = `${vsbId} ${other}`;
  const path = `/api/v1/org/${encodeURIComponent(vsbId)}/between/${encodeURIComponent(other)}`;

  useEffect(() => { setOther(''); setTyped(''); setDraft(''); key.current = null; }, [vsbId]);

  //  G164 review 2 - it can be read and not written in (part of its record is torn): the repair is offered then too
  const failed = (e: unknown) => { setSaid(errorMessage(e)); if (torn(e)) setLost(true); };
  const load = useCallback((since: number) => {
    const asked = `${vsbId} ${other}`;
    apiJson<BetweenAnswer>(`${path}?since_seq=${since}&limit=${PAGE}`)
      .then(r => {
        if (now.current !== asked) return;
        setFence(r.fence); setLost(false); setRepaired(r.repaired || null);
        setRows(prev => {
          const have = new Set((since ? prev || [] : []).map(m => m.message_id));
          return [...(since ? prev || [] : []), ...r.messages.filter(m => !have.has(m.message_id))];
        });
        const last = r.messages.reduce((n, m) => Math.max(n, m.seq), since);
        if (r.more && last > since) load(last);
      })
      .catch(e => {
        if (now.current !== asked) return;
        setRows(null); setSaid(errorMessage(e)); setLost(torn(e));
      });
  }, [other, path, vsbId]);

  useEffect(() => {
    setRows(null); setSaid(''); setRemoving(null); setLost(false); setRepaired(null);
    setRepair({ asked: false, typed: '', busy: false, said: '' });
    if (other) load(0);
  }, [other, load]);

  const askRepair = (last: number | null) => {
    if (repair.busy) return;
    const asked = now.current;
    setRepair(r => ({ ...r, asked: true, busy: true, said: '' }));
    apiJson<{ took: { messages: number; last: number } }>(`${path}/repair`, { method: 'POST', body: { confirm_last: last } })
      .then(() => {
        if (now.current !== asked) return;
        setSaid(''); setRepair({ asked: false, typed: '', busy: false, said: '' });
        load(0);
      })
      .catch(e => { if (now.current === asked) setRepair(r => ({ ...r, busy: false, said: errorMessage(e) })); });
  };

  const remove = (m: BetweenRow) => {
    if (busy) return;
    const asked = now.current;
    setBusy(true);
    apiJson<{ message: BetweenRow }>(`${path}/${encodeURIComponent(m.message_id)}/remove`,
      { method: 'POST', body: { confirm_seq: m.seq } })
      .then(r => {
        if (now.current !== asked) return;
        setSaid(''); setRemoving(null);
        setRows(prev => (prev || []).map(x => x.message_id === m.message_id ? r.message : x));
      })
      .catch(e => { if (now.current === asked) failed(e); })
      .finally(() => setBusy(false));
  };

  const send = () => {
    if (sending || !draft.trim()) return;
    const asked = now.current;
    if (!key.current || key.current.words !== draft) key.current = { words: draft, key: keyOf() };
    setSending(true);
    apiJson<{ message: BetweenRow; said: string | null }>(path,
      { method: 'POST', body: { body: draft, idempotency_key: key.current.key } })
      .then(r => {
        if (now.current !== asked) return;
        key.current = null;
        setDraft(''); setSaid(r.said || '');
        setRows(prev => (prev || []).some(m => m.message_id === r.message.message_id) ? prev : [...(prev || []), r.message]);
      })
      .catch(e => { if (now.current === asked) failed(e); })
      .finally(() => setSending(false));
  };

  return (
    <section data-testid="between" aria-label="A channel with another entity"
      className="rounded-xl border border-subtle bg-overlay p-3 space-y-2">
      <h3 className="text-xs font-semibold text-highlight">A channel with another entity</h3>
      <p className="text-xs text-ink-muted leading-relaxed">Two entities share one channel only while an agreement both
        owners made names it. Members of both read what is written here.</p>
      <form className="flex flex-wrap gap-2 items-center" onSubmit={e => { e.preventDefault(); setOther(typed.trim()); }}>
        <label className="text-xs text-ink-secondary">The other entity&apos;s id
          <input data-testid="between-other" className="ml-2 rounded bg-surface text-ink-secondary px-2 py-1"
            value={typed} onChange={e => setTyped(e.target.value)} /></label>
        <button type="submit" data-testid="between-open" className="text-xs text-highlight">Open</button>
      </form>
      {said && <p data-testid="between-said" role="alert" className="text-xs font-bold text-warn">{said}</p>}
      {lost && (
        <div data-testid="between-lost" className="space-y-2">
          <button type="button" data-testid="between-repair" className="text-xs text-highlight" disabled={repair.busy}
            onClick={() => askRepair(null)}>Ask what a repair would take</button>
          {repair.said && <p data-testid="between-repair-said" role="alert" className="text-xs text-warn">{repair.said}</p>}
          {repair.asked && (
            <p className="space-x-2">
              <label className="text-xs text-ink-secondary">The last number, typed back
                <input data-testid="between-repair-last" inputMode="numeric"
                  className="ml-2 w-16 rounded bg-surface text-ink-secondary px-1" value={repair.typed}
                  onChange={e => setRepair(r => ({ ...r, typed: e.target.value.trim() }))} /></label>
              <button type="button" data-testid="between-repair-do" className="text-xs text-warn"
                disabled={repair.busy || !/^\d+$/.test(repair.typed)}
                onClick={() => askRepair(Number(repair.typed))}>Repair the channel</button>
            </p>
          )}
        </div>
      )}
      {repaired && (
        <p data-testid="between-repaired" className="text-xs text-ink-muted">This channel&apos;s record was repaired
          on {repaired.at} by {repaired.by}: the {repaired.messages} message(s) present were kept, numbered up
          to {repaired.last}.</p>
      )}
      {rows && (
        <>
          <p data-testid="between-fence" className="text-xs text-ink-muted">{fence}</p>
          {rows.length === 0 && <p data-testid="between-none" className="text-xs text-ink-muted">Nothing has been written here yet.</p>}
          <ul data-testid="between-list" aria-label={`Messages with ${other}`} className="space-y-2">
            {rows.map(m => (
              <li key={m.message_id} data-testid={`between-${m.seq}`} className="rounded-lg border border-subtle p-2 space-y-1">
                <p className="text-xs text-ink-muted">#{m.seq} · {m.author_label} · {m.at}</p>
                {m.material
                  ? <blockquote data-testid={`between-material-${m.seq}`}
                      className="border-l-2 border-subtle pl-2 text-[12px] text-ink-secondary whitespace-pre-wrap">{m.material.untrusted}</blockquote>
                  : <p className="text-xs italic text-ink-muted">{m.removed}</p>}
                {m.yours && !m.removed && removing?.id !== m.message_id && (
                  <button type="button" data-testid={`between-remove-${m.seq}`} className="text-xs text-warn"
                    onClick={() => setRemoving({ id: m.message_id, typed: '' })}>Remove…</button>)}
                {removing?.id === m.message_id && (
                  <div data-testid="between-remove-ask" className="space-y-1">
                    <label className="text-xs text-ink-secondary">Remove this message from both entities&apos; view? Its words
                      stay in the store and in your own export; its place and number stay here. Type its number ({m.seq}) to
                      remove it.
                      <input className="ml-2 w-16 rounded bg-surface text-ink-secondary px-1" value={removing.typed}
                        onChange={e => setRemoving({ id: m.message_id, typed: e.target.value })} /></label>
                    <button type="button" className="text-xs text-warn" disabled={busy || removing.typed !== String(m.seq)}
                      onClick={() => remove(m)}>Remove</button>
                    <button type="button" className="text-xs text-ink-muted" onClick={() => setRemoving(null)}>Keep it</button>
                  </div>
                )}
              </li>
            ))}
          </ul>
          <div className="flex gap-2">
            <textarea data-testid="between-draft" aria-label={`Write a message to ${other}`} maxLength={4000}
              className="flex-1 rounded bg-surface text-ink-secondary p-2 text-[12px]" value={draft}
              onChange={e => setDraft(e.target.value)} />
            <button type="button" data-testid="between-send" className="text-xs text-highlight" disabled={sending}
              onClick={send}>Send</button>
          </div>
        </>
      )}
    </section>
  );
};

export default BetweenChannel;
