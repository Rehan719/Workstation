// G56 (W1921, P6.11 clause 2; hold H20) - QEP'S GOVERNANCE RECORDS, each drawn with the status the server gives it:
// "proposed, not established" until the Owner's dated record says otherwise. No body or division names a person, and
// nothing here claims a legal status. A held answer (423) draws its sentence only. Semantic tokens only: reads in light
// and dark.
import React, { useEffect, useState } from 'react';
import { HoldMark } from './HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../lib/api';

type Body = { body_id: string; kind: string; name: string; role: string; status: string; established_on: string | null };
type Governance = { bodies: Body[]; said: string; status_said: string };

const small = 'text-xs text-ink-muted leading-relaxed';

export const QepGovernance: React.FC = () => {
  const [g, setG] = useState<Governance | null>(null);
  const [held, setHeld] = useState('');
  useEffect(() => {
    apiJson<Governance>('/api/v1/qep/trust/governance')
      .then(d => { setG(d && Array.isArray(d.bodies) ? d : null); setHeld(''); })
      .catch(e => { setG(null); setHeld(e instanceof ApiError ? e.detail : errorMessage(e)); });
  }, []);
  if (held) return <p data-testid="qep-governance-held" className={small}>{held}</p>;
  if (!g) return <p className={small}>Reading QEP's governance records…</p>;
  return (
    <section data-testid="qep-governance" className="space-y-1 text-xs text-ink">
      <HoldMark id="H20" />
      <h3 className="text-sm font-bold text-ink">QEP's governance, as proposed</h3>
      <p className={small} data-testid="qep-governance-said">{g.said} {g.status_said}</p>
      <ul className="space-y-1">
        {g.bodies.map(b => (
          <li key={b.body_id} data-testid="qep-governance-body" className="border-t border-subtle pt-1">
            <span className="font-bold">{b.name}</span> · {b.role} · <span className="text-highlight">{b.status}</span>
            {b.established_on ? ` (${b.established_on})` : ''}
          </li>
        ))}
      </ul>
    </section>
  );
};

export default QepGovernance;
