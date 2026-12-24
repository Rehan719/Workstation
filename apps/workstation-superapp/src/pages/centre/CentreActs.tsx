import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

// Merged round G88 (FU-2971, FU-2841, FU-2854; P17.33) - A PERSON'S ACTS ON THE COLLABORATION TAB, and the Agent Card
// read-only. Each act is sent from the person's own signed-in session and says the server's words back, refusal or
// record: a scoped stop with the scope typed back exactly (no lift: lifting stays the Owner's at the terminal), and an
// administrator's move of a peer with "<move> <peer id>" typed back. Nothing here is a model's, a loop's or a peer's.
// A peer's label is never drawn here: the peer is named by its id only.

export const STOP_KINDS = ['all', 'peer', 'protocol', 'entity'] as const;
export const PEER_MOVES = ['assess', 'review', 'suspend', 'retire'] as const;

type StopAnswer = { stop: { id: string; scope: string; made_at: string; made_by: string }; revoked: number;
  cancelled: number; said: string };

/** FU-2971: one peer, one protocol, one entity or all, the scope typed back; no lift from the page. */
export function StopForm({ onDone }: { onDone: () => void }) {
  const [kind, setKind] = useState<typeof STOP_KINDS[number]>('peer');
  const [value, setValue] = useState('');
  const [typed, setTyped] = useState('');
  const [said, setSaid] = useState('');
  const [busy, setBusy] = useState(false);
  const scope = kind === 'all' ? 'all' : `${kind}:${value.trim()}`;
  const send = () => {
    setBusy(true); setSaid('');
    apiJson<StopAnswer>('/api/v1/interop/centre/stop', { method: 'POST', body: { scope, typed } })
      .then(a => { setSaid(`Stopped ${a.stop.scope} (${a.stop.id}) at ${a.stop.made_at}; ${a.revoked} delegation(s) revoked, ${a.cancelled} job(s) cancelled. ${a.said}`); setTyped(''); onDone(); })
      .catch(e => setSaid(errorMessage(e)))
      .finally(() => setBusy(false));
  };
  return (
    <section data-testid="centre-stop-form" className="space-y-2 rounded border border-subtle p-3">
      <h4 className="text-xs font-semibold text-ink">Make a stop</h4>
      <p className="text-xs text-ink-muted">A stop narrows at once: what it reaches is refused, its live delegations are
        revoked and its protocol jobs cancelled. Only the Owner lifts a stop, at the terminal; this page lifts none.</p>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <label className="text-ink-secondary">Scope{' '}
          <select data-testid="centre-stop-kind" value={kind} onChange={e => setKind(e.target.value as typeof STOP_KINDS[number])}
            className="rounded border border-subtle bg-surface text-ink px-1">
            {STOP_KINDS.map(k => <option key={k} value={k}>{k}</option>)}
          </select></label>
        {kind !== 'all' && <input data-testid="centre-stop-value" aria-label="the peer id, protocol or entity id"
          value={value} onChange={e => setValue(e.target.value)} placeholder={kind === 'protocol' ? 'A2A' : kind === 'peer' ? 'peer-…' : 'vsb-…'}
          className="rounded border border-subtle bg-surface text-ink px-1" />}
      </div>
      <label className="block text-xs text-ink-secondary">Type <code className="text-ink">{scope}</code> back to confirm{' '}
        <input data-testid="centre-stop-typed" value={typed} onChange={e => setTyped(e.target.value)}
          className="rounded border border-subtle bg-surface text-ink px-1" /></label>
      <button type="button" data-testid="centre-stop-send" disabled={busy || typed.trim() !== scope}
        onClick={send} className="rounded border border-subtle px-2 py-1 text-xs text-ink disabled:cursor-not-allowed disabled:text-ink-muted">Stop {scope}</button>
      {said && <p data-testid="centre-stop-said" className="text-xs text-ink-secondary">{said}</p>}
    </section>
  );
}

/** FU-2841: an administrator's move of one peer, "<move> <peer id>" typed back. */
export function PeerMoves({ peerIds, onDone }: { peerIds: string[]; onDone: () => void }) {
  const [peer, setPeer] = useState('');
  const [move, setMove] = useState<typeof PEER_MOVES[number]>('assess');
  const [typed, setTyped] = useState('');
  const [said, setSaid] = useState('');
  const want = `${move} ${peer}`;
  if (peerIds.length === 0) return null;
  const send = () => {
    setSaid('');
    apiJson<{ peer: { id: string; state: string }; said: string }>(`/api/v1/interop/centre/peers/${encodeURIComponent(peer)}/move`,
      { method: 'POST', body: { move, typed } })
      .then(a => { setSaid(`${a.peer.id} is ${a.peer.state}: ${a.said}`); setTyped(''); onDone(); })
      .catch(e => setSaid(errorMessage(e)));
  };
  return (
    <section data-testid="centre-peer-moves" className="space-y-2 rounded border border-subtle p-3">
      <h4 className="text-xs font-semibold text-ink">Move a peer (an administrator's own decision)</h4>
      <p className="text-xs text-ink-muted">Assess, review back to approved, suspend or retire. Approval itself is a
        person's protocol.peer_approve on Change Control; operational and degraded are computed.</p>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <select data-testid="centre-peer-id" aria-label="the peer" value={peer} onChange={e => setPeer(e.target.value)}
          className="rounded border border-subtle bg-surface text-ink px-1">
          <option value="">choose a peer</option>
          {peerIds.map(p => <option key={p} value={p}>{p}</option>)}
        </select>
        <select data-testid="centre-peer-move" aria-label="the move" value={move}
          onChange={e => setMove(e.target.value as typeof PEER_MOVES[number])} className="rounded border border-subtle bg-surface text-ink px-1">
          {PEER_MOVES.map(m => <option key={m} value={m}>{m}</option>)}
        </select>
      </div>
      {peer && <label className="block text-xs text-ink-secondary">Type <code className="text-ink">{want}</code> back to confirm{' '}
        <input data-testid="centre-peer-typed" value={typed} onChange={e => setTyped(e.target.value)}
          className="rounded border border-subtle bg-surface text-ink px-1" /></label>}
      <button type="button" data-testid="centre-peer-send" disabled={!peer || typed.trim() !== want} onClick={send}
        className="rounded border border-subtle px-2 py-1 text-xs text-ink disabled:cursor-not-allowed disabled:text-ink-muted">{move} the peer</button>
      {said && <p data-testid="centre-peer-said" className="text-xs text-ink-secondary">{said}</p>}
    </section>
  );
}

/** FU-2854: the Agent Card, read-only, through the reviewers' route; drawn as text, never fetched or followed. */
export function AgentCardRead() {
  const [open, setOpen] = useState(false);
  const [card, setCard] = useState<{ card: Record<string, unknown>; said: string } | null>(null);
  const [err, setErr] = useState('');
  useEffect(() => {
    if (!open || card) return undefined;
    let live = true;
    apiJson<{ card: Record<string, unknown>; said: string }>('/api/v1/interop/centre/card')
      .then(c => { if (live) setCard(c); }).catch(e => { if (live) setErr(errorMessage(e)); });
    return () => { live = false; };
  }, [open, card]);
  return (
    <details data-testid="centre-card" className="text-xs" onToggle={e => setOpen((e.target as HTMLDetailsElement).open)}>
      <summary className="cursor-pointer text-ink-secondary">This platform's Agent Card (read-only, internal)</summary>
      {err && <p data-testid="centre-card-unread" className="text-ink-muted">{err}</p>}
      {card && <>
        <p data-testid="centre-card-said" className="text-ink-muted">{card.said}</p>
        <pre className="overflow-x-auto rounded border border-subtle bg-surface-raised p-2 text-ink-secondary">{JSON.stringify(card.card, null, 2)}</pre>
      </>}
    </details>
  );
}
