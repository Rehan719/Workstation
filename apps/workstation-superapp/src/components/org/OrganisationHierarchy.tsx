// G113 (P18.7) - THE ORGANISATION TAB of the Living Organisation hub: whose organisation (Workstation's own, offered to
// an administrator only - and with sign-in off to the one person, the Owner - by the Cockpit's own guard,
// lib/roles.ts seesAdminPages; or an entity of the caller's from GET /api/v1/vsb), then its tree (OrganisationTree),
// one role's page (RoleDetail), its duties, assignments and
// role proposals at work (OrganisationAtWork, G145) or the coverage matrix (CoverageMatrix). The server is the guard: another person's
// entity, and Workstation's own for anyone but an administrator, are answered as for no entity, and a child's account
// reaches none of it (ChildModeGate draws child mode in place of the whole app).
import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';
import { seesAdminPages } from '../../lib/roles';
import { useIdentity } from '../../lib/useIdentity';
import { CoverageMatrix } from './CoverageMatrix';
import { OrganisationAtWork } from './OrganisationAtWork';
import { OrganisationTree } from './OrganisationTree';
import { RoleDetail } from './RoleDetail';

interface Entity { vsb_id: string; name?: string }

export const PLATFORM_SCOPE = 'platform';

export const OrganisationHierarchy: React.FC = () => {
  const identity = useIdentity();
  const admin = seesAdminPages(identity);
  const [entities, setEntities] = useState<Entity[] | null>(null);
  const [listError, setListError] = useState('');
  const [scope, setScope] = useState('');
  const [view, setView] = useState<'tree' | 'work' | 'coverage'>('tree');
  const [seat, setSeat] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    apiJson<{ entities?: Entity[] }>('/api/v1/vsb')
      .then(d => { if (live) setEntities(Array.isArray(d?.entities) ? d.entities : []); })
      .catch(e => { if (live) { setEntities([]); setListError(errorMessage(e)); } });
    return () => { live = false; };
  }, []);
  useEffect(() => {
    if (scope || !identity || entities === null) return;
    setScope(admin ? PLATFORM_SCOPE : (entities[0]?.vsb_id ?? ''));
  }, [identity, admin, entities, scope]);

  const choose = (s: string) => { setScope(s); setSeat(null); };
  const viewBtn = (id: 'tree' | 'work' | 'coverage', label: string) => (
    <button type="button" data-testid={`org-view-${id}`} aria-pressed={view === id} onClick={() => { setView(id); setSeat(null); }}
      className={`px-3 py-1 rounded-xl text-xs font-semibold border border-subtle focus-visible:ring-2 focus-visible:ring-focus ${
        view === id ? 'bg-accent text-accent-ink' : 'text-ink-secondary hover:bg-surface-raised'}`}>
      {label}
    </button>
  );

  return (
    <section aria-labelledby="org-hierarchy-h" data-testid="organisation-hierarchy" className="space-y-4">
      <h3 id="org-hierarchy-h" className="text-base font-semibold text-ink">The organisation</h3>
      <div className="flex items-center gap-3 flex-wrap">
        <label htmlFor="org-scope" className="text-xs text-ink-secondary flex items-center gap-2">
          Whose organisation
          <select id="org-scope" data-testid="org-scope" value={scope} onChange={e => choose(e.target.value)}
            className="p-1 rounded-xl border border-subtle bg-surface text-xs text-ink focus-visible:ring-2 focus-visible:ring-focus">
            {!scope && <option value="">choose one</option>}
            {admin && <option value={PLATFORM_SCOPE}>Workstation's own</option>}
            {(entities ?? []).map(e => <option key={e.vsb_id} value={e.vsb_id}>{e.name || e.vsb_id}</option>)}
          </select>
        </label>
        <div role="group" aria-label="What to show" className="flex gap-2">
          {viewBtn('tree', 'The tree')}
          {viewBtn('work', 'At work')}
          {viewBtn('coverage', 'Coverage')}
        </div>
      </div>
      {listError && <p data-testid="org-entities-unread" role="alert" className="text-xs text-warn">Your entities could not be read ({listError}).</p>}
      {view === 'coverage' ? <CoverageMatrix /> : !scope ? (
        <p data-testid="org-no-scope" className="text-xs text-ink-muted">No organisation to show: you own no entity yet.</p>
      ) : view === 'work' ? (
        <OrganisationAtWork scope={scope} />
      ) : seat ? (
        <RoleDetail scope={scope} seatId={seat} onBack={() => setSeat(null)} />
      ) : (
        <OrganisationTree scope={scope} onOpen={setSeat} />
      )}
    </section>
  );
};
