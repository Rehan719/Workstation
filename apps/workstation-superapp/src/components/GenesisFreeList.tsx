import React, { useEffect, useState } from 'react';
import { apiJson } from '../lib/api';

// G62b (FU-2169, P5.1) - THE GENESIS PANEL'S FREE LIST. W1785's scope named it; W1784 drew what is always free on the
// pricing page only. Beside the price of generating an entity (components/GenerationPrice), the Genesis page now draws
// the same list from GET /api/v1/pricing/terms (free_always: its heading, the Qur'an platform and each domain, in the
// server's words). The page types none of it. A read that fails draws one line that says so, and no list.
interface Free { name: string; free: boolean; said: string }
interface Terms { free_always: { qep: Free; domains: Free[]; heading: string } }

export const GenesisFreeList: React.FC = () => {
  const [terms, setTerms] = useState<Terms | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let live = true;
    apiJson<Terms>('/api/v1/pricing/terms').then(t => { if (live) setTerms(t); }).catch(() => { if (live) setFailed(true); });
    return () => { live = false; };
  }, []);
  if (failed) return <p data-testid="genesis-free-unread" className="text-xs text-warn">What is always free could not be read just now, so no list is shown.</p>;
  if (!terms || !terms.free_always) return null;
  const f = terms.free_always;
  return (
    <section data-testid="genesis-free-list" className="p-3 rounded-xl border border-subtle">
      <h4 className="text-xs font-semibold text-ink-secondary">{f.heading}</h4>
      <ul className="mt-1 space-y-0.5">
        {[f.qep, ...(f.domains || [])].map(x => (
          <li key={x.name} data-testid="genesis-free-item" className="text-xs text-ink-secondary">{x.name} · {x.said}</li>
        ))}
      </ul>
    </section>
  );
};

export default GenesisFreeList;
