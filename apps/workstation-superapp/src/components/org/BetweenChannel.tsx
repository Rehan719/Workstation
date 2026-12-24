// G82 (FU-2987; P9.4 clause 6) - THE CHANNEL THIS ENTITY SHARES WITH ANOTHER, on the Messages page. It is open only while
// an agreement both owners made names it, and held (H67): every refusal is said in the server's own words with nothing
// drawn, and an id that is another entity's reads exactly as one that names nothing. Each message is another person's
// words: drawn as text inside a fence that says what it is, never as a link, a control or an instruction. Colours are
// the design tokens' names only.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

export interface BetweenRow {
  message_id: string; seq: number; from_entity: string; to_entity: string; at: string; author_label: string;
  yours: boolean; material: { untrusted: string; fence: string } | null; removed: string | null;
}
interface BetweenAnswer { vsb_id: string; other: string; messages: BetweenRow[]; more: boolean; fence: string }

const PAGE = 200;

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
  //  a message sent again after a lost answer keeps its key, so it is stored once; new words take a new key
  const key = useRef<{ words: string; key: string } | null>(null);
  const now = useRef('');
  now.current = `${vsbId} ${other}`;
  const path = `/api/v1/org/${encodeURIComponent(vsbId)}/between/${encodeURIComponent(other)}`;

  useEffect(() => { setOther(''); setTyped(''); setDraft(''); key.current = null; }, [vsbId]);

  const load = useCallback((since: number) => {
    const asked = `${vsbId} ${other}`;
    apiJson<BetweenAnswer>(`${path}?since_seq=${since}&limit=${PAGE}`)
      .then(r => {
        if (now.current !== asked) return;
        setFence(r.fence);
        setRows(prev => {
          const have = new Set((since ? prev || [] : []).map(m => m.message_id));
          return [...(since ? prev || [] : []), ...r.messages.filter(m => !have.has(m.message_id))];
        });
        const last = r.messages.reduce((n, m) => Math.max(n, m.seq), since);
        if (r.more && last > since) load(last);
      })
      .catch(e => { if (now.current === asked) { setRows(null); setSaid(errorMessage(e)); } });
  }, [other, path, vsbId]);

  useEffect(() => { setRows(null); setSaid(''); if (other) load(0); }, [other, load]);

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
      .catch(e => { if (now.current === asked) setSaid(errorMessage(e)); })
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
