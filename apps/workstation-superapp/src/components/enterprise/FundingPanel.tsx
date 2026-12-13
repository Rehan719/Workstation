// G30 (M42: W1805, P5.9 clause 5) - WHAT HAS BEEN ASKED FOR. GET /api/v1/economy/{vsb_id}/funding gives each funding
// record: its source with the address and the date it was read, its state and history, whether it bears interest as
// declared, and its permissibility NOT ASSESSED until the Owner records a certificate. A record moves one step at a
// time to a state the server names as next; "submitted" and every later state is the Owner recording what they did,
// with its date. "Received" is never offered: the server's sentence says why (money here is virtual). Every sentence
// and refusal drawn is the server's.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

interface Record_ {
  funding_id: string; need: string; state: string; bears_interest: string; permissibility: string;
  source: { name: string; address: string; read_on: string }; amount_shown?: string | null;
}
export interface Funding { records: Record_[]; next: Record<string, string[]>; owner_acts: string[]; received_said: string; said: string }

export const FundingPanel: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [fl, setFl] = useState<Funding | null>(null);
  const [readError, setReadError] = useState('');
  const [refused, setRefused] = useState('');
  const [need, setNeed] = useState('');
  const [src, setSrc] = useState({ name: '', address: '', read_on: '' });
  const [doneOn, setDoneOn] = useState('');
  const url = `/api/v1/economy/${encodeURIComponent(vsbId)}/funding`;
  const urlRef = useRef(url);
  urlRef.current = url;

  const read = async (issuedFor: string) => {
    try {
      const f = await apiJson<Funding>(issuedFor);
      if (issuedFor === urlRef.current) { setFl(f); setReadError(''); }
    } catch (e) {
      if (issuedFor === urlRef.current) { setFl(null); setReadError(errorMessage(e)); }
    }
  };
  useEffect(() => { setFl(null); setReadError(''); setRefused(''); read(url); }, [url]);

  const send = async (path: string, body: unknown) => {
    const issuedFor = url;
    setRefused('');
    try {
      await apiJson(path, { method: 'POST', body });
      if (issuedFor === urlRef.current) await read(issuedFor);
    } catch (e) {
      if (issuedFor === urlRef.current) setRefused(errorMessage(e));
    }
  };

  const input = 'bg-overlay border border-subtle rounded-lg p-2 text-xs text-ink';
  return (
    <div data-testid="funding" className="space-y-3">
      <h4 className="text-xs font-semibold text-highlight">What has been asked for</h4>
      {readError ? (
        <p data-testid="funding-unread" role="alert" className="text-xs font-bold text-warn">
          Could not read this entity's funding records — {readError}</p>
      ) : !fl ? <p className="text-xs text-ink-muted">Reading this entity's funding records…</p> : (
        <>
          <p data-testid="funding-said" className="text-xs text-ink-secondary">{fl.said}</p>
          <p data-testid="funding-received-said" className="text-xs text-ink-muted">{fl.received_said}</p>
          <ul className="space-y-2">
            {fl.records.map(r => {
              const next = (fl.next[r.state] ?? []).filter(s => s !== 'received');
              return (
                <li key={r.funding_id} data-testid="funding-record" className="text-xs text-ink-secondary">
                  <span className="text-ink">{r.need}</span> from {r.source.name} ({r.source.address}, read on {r.source.read_on})
                  {r.amount_shown ? <> — {r.amount_shown} (forecast)</> : null}. State: <span data-testid="funding-state" className="font-bold text-ink">{r.state}</span>.
                  {' '}Bears interest: {r.bears_interest}. Permissibility: <span data-testid="funding-permissibility">{r.permissibility}</span>.
                  {next.map(s => (
                    <button key={s} type="button" data-testid={`funding-move-${s}`}
                      onClick={() => void send(`${url}/${encodeURIComponent(r.funding_id)}/move`,
                        fl.owner_acts.includes(s) ? { to: s, done_on: doneOn } : { to: s })}
                      className="ml-2 text-xs text-ink border border-subtle rounded px-2">Record: {s.replace(/_/g, ' ')}</button>
                  ))}
                </li>
              );
            })}
          </ul>
          <label className="text-xs text-ink-muted">The date you did it (for submitted and later)
            <input aria-label="The date you did it" data-testid="funding-done-on" type="date" value={doneOn}
              onChange={e => setDoneOn(e.target.value)} className={`block mt-1 ${input}`} />
          </label>
          <div className="flex flex-wrap gap-2 items-end">
            <label className="text-xs text-ink-muted">Need
              <input aria-label="Need" data-testid="funding-need" value={need} onChange={e => setNeed(e.target.value)} className={`block mt-1 ${input}`} />
            </label>
            {(['name', 'address', 'read_on'] as const).map(k => (
              <label key={k} className="text-xs text-ink-muted">{k === 'read_on' ? 'Source read on' : `Source ${k}`}
                <input aria-label={`Source ${k}`} data-testid={`funding-source-${k}`} type={k === 'read_on' ? 'date' : 'text'}
                  value={src[k]} onChange={e => setSrc({ ...src, [k]: e.target.value })} className={`block mt-1 ${input}`} />
              </label>
            ))}
            <button type="button" data-testid="funding-create"
              onClick={() => void send(url, { need, source: src, bears_interest: 'not declared' })}
              className="text-xs font-semibold text-ink border border-subtle rounded-lg px-3 py-2">Record a need</button>
          </div>
        </>
      )}
      {refused && <p data-testid="funding-refused" role="alert" className="text-xs font-bold text-warn">{refused}</p>}
    </div>
  );
};

export default FundingPanel;
