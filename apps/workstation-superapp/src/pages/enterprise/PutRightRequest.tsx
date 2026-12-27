import React, { useRef, useState } from 'react';
import { ApiError, apiJson, errorMessage } from '../../lib/api';

// G180 review 2 (P16.10) - ASKING FOR A PERSON'S RECORD TO BE JOINED, from a page. The act needs three people: whoever asks
// for it (an administrator, here), the customer's own representative who says yes on the Command Centre, and the Board, a
// person who is neither. The asking had no page, so the move could not be made without a request typed by hand. The three
// ids are the representative's to give: this page reads none of the customer's records. Asking decides nothing.

const HOURS = 23;     // an exact approval lapses at most 24 hours after it is filed (ops/approvals.py)
const FIELD = 'block w-full max-w-md rounded border border-subtle bg-surface px-1 text-ink';

export function PutRightRequest({ onFiled }: { onFiled: () => void }) {
  const [mid, setMid] = useState('');
  const [exc, setExc] = useState('');
  const [ws, setWs] = useState('');
  const [said, setSaid] = useState('');
  const busy = useRef(false);
  const ready = /^[0-9a-f-]{36}$/.test(mid.trim()) && /^xw-[0-9a-f]{16}$/.test(exc.trim()) && /^ws-[0-9a-f]{20}$/.test(ws.trim());
  const send = async () => {
    if (busy.current || !ready) return;
    busy.current = true;
    setSaid('Sending.');
    try {
      const { environment } = await apiJson<{ environment: string }>('/api/v1/ops/approvals');
      const until = `${new Date(Date.now() + HOURS * 3600e3).toISOString().slice(0, 19)}Z`;
      const r = await apiJson<{ cca_id: string }>('/api/v1/ops/approvals', { method: 'POST', body: {
        action_id: 'migration.remediate_sensitive', targets: [mid.trim()], environment, expires_at: until,
        args: { exception_id: exc.trim(), ws_id: ws.trim() } } });
      setSaid(`Asked: ${r.cca_id}. Nothing is decided. The customer's representative says yes or no to it on the Command Centre, then another administrator confirms it for the Board; you can be neither. It lapses at ${until}.`);
      setExc(''); setWs('');
      onFiled();
    } catch (e) {
      setSaid(e instanceof ApiError ? errorMessage(e) : `${errorMessage(e)} Whether it was asked for is not known: look in the list below before you ask again.`);
    } finally { busy.current = false; }
  };
  return (
    <form data-testid="cca-put-right" className="space-y-2 rounded-xl border border-subtle p-4 text-xs text-ink" onSubmit={e => { e.preventDefault(); void send(); }}>
      <h2 className="text-sm font-semibold">Ask for a person&apos;s record to be joined</h2>
      <p className="text-ink-secondary">For a customer moving in: one person&apos;s record is joined to a record that exists already. Once joined it cannot be
        undone here. The customer&apos;s representative gives you the three ids. Whoever asks can say yes for neither side.</p>
      <label className="block">The mandate&apos;s id<input value={mid} onChange={e => setMid(e.target.value)} className={FIELD} /></label>
      <label className="block">The exception&apos;s id (xw-)<input value={exc} onChange={e => setExc(e.target.value)} className={FIELD} /></label>
      <label className="block">The existing record&apos;s id (ws-)<input value={ws} onChange={e => setWs(e.target.value)} className={FIELD} /></label>
      <button type="submit" data-testid="cca-put-right-send" disabled={!ready}
        className="rounded border border-subtle px-2 py-1 disabled:cursor-not-allowed disabled:text-ink-muted">Ask for it</button>
      {said && <p role="status" data-testid="cca-put-right-said" className="break-words text-ink-secondary">{said}</p>}
    </form>
  );
}
