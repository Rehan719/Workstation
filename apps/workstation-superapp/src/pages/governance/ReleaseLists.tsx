import React, { useEffect, useState } from 'react';
import { Card } from '@workstation/ui';
import { apiJson, errorMessage } from '../../lib/api';

// W2702 (the Owner's rulings of 5 Dec 2026) - THE LISTS BEFORE PUBLIC RELEASE, on the governance page. Features are
// delivered for review instead of held back; before the product is released to the public, a scholar reviews each
// religious item (the scholar review list) and every other hold's public condition is met (the list before public
// release). Every sentence and status here is the server's (GET /api/v1/release-lists, the administrator's): the page
// decides nothing and signs nothing off.

type Item = { what: string; status: string; where?: string; review?: string; condition?: string };
type Gate = { scholar_review: Item[]; before_public_release: Item[]; open: number | null; not_listed: string[];
  refused: boolean; said: string; basis: string };

function List({ title, items }: { title: string; items: Item[] }) {
  return (
    <div className="space-y-1">
      <h4 className="text-[10px] font-black uppercase tracking-widest text-slate-400">{title} ({items.length})</h4>
      <ul className="text-[10px] space-y-0.5">
        {items.map(i => (
          <li key={i.what} className="text-slate-300">
            {i.what}: <span className="text-slate-400">{i.status}</span>
            {(i.review || i.condition) && <span className="text-slate-500"> (before release: {i.review || i.condition})</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}

export const ReleaseLists: React.FC = () => {
  const [gate, setGate] = useState<Gate | null>(null);
  const [err, setErr] = useState('');
  useEffect(() => {
    let live = true;
    apiJson<Gate>('/api/v1/release-lists')
      .then(g => { if (live) setGate(g); })
      .catch(e => { if (live) setErr(errorMessage(e)); });
    return () => { live = false; };
  }, []);
  return (
    <Card className="p-5 space-y-3">
      <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400">Before public release</h3>
      {err && <p data-testid="release-lists-unread" className="text-[10px] text-slate-400">{err}</p>}
      {gate && (
        <>
          <p data-testid="release-lists-said" className="text-[10px] text-slate-200">{gate.said}</p>
          <div data-testid="release-lists-scholar"><List title="Scholar review list" items={gate.scholar_review} /></div>
          <div data-testid="release-lists-other"><List title="Every other hold's public condition" items={gate.before_public_release} /></div>
          <p className="text-[9px] text-slate-500">{gate.basis}</p>
        </>
      )}
    </Card>
  );
};

export default ReleaseLists;
