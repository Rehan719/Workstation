// G48 (rides FU-2860; G46's W1901, P6.1 clauses 3-4) - THE TEACHERS' ONBOARDING RECORDS AND THE INSTITUTIONS, in the
// administrator's console, in the server's own words (GET /api/v1/qep/admin/identity): who named each teacher and on
// what basis (the Owner's words), and each institution's name, administrator and counts (no member's name). Reads only:
// both are made by the Owner's own commands on the machine, never here.
import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

type Teacher = { account: string; named_by: string; basis: string; recorded_on: string };
type Institution = { institution_id: string; name: string; administrator: string | null; members: number; circles: number; made_up: boolean; made_on: string };
type Identity = { teachers: Teacher[]; institutions: Institution[]; basis?: string; second_educator?: { said: string } };

export const IdentityRecords: React.FC = () => {
  const [data, setData] = useState<Identity | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    apiJson<Identity>('/api/v1/qep/admin/identity').then(setData).catch(e => setError(errorMessage(e)));
  }, []);
  if (error) return <p data-testid="identity-read-failed" className="text-xs text-ink-muted break-words">Teachers and institutions could not be read: {error}</p>;
  if (!data || !Array.isArray(data.teachers)) return null;
  return (
    <section data-testid="identity-records" className="space-y-2">
      <h2 className="text-sm font-black text-ink uppercase tracking-wide">Teachers and institutions</h2>
      {data.basis && <p className="text-xs text-ink-muted break-words">{data.basis}</p>}
      {data.teachers.length === 0 ? (
        <p data-testid="identity-no-teacher" className="text-xs text-ink-muted">No teacher is onboarded.</p>
      ) : (
        <ul className="space-y-1">
          {data.teachers.map(x => (
            <li key={x.account} className="text-xs text-ink break-words">
              {x.account}: named by {x.named_by} on {x.recorded_on}; basis: {x.basis}
            </li>
          ))}
        </ul>
      )}
      {data.institutions.length === 0 ? (
        <p data-testid="identity-no-institution" className="text-xs text-ink-muted">No institution is made.</p>
      ) : (
        <ul className="space-y-1">
          {data.institutions.map(i => (
            <li key={i.institution_id} className="text-xs text-ink break-words">
              {i.name}{i.made_up ? ' (made up, for review)' : ''}: administrator {i.administrator ?? '-'}, {i.members} member(s), {i.circles} circle(s), made {i.made_on}
            </li>
          ))}
        </ul>
      )}
      {data.second_educator && <p className="text-xs text-ink-muted break-words">{data.second_educator.said}</p>}
    </section>
  );
};
