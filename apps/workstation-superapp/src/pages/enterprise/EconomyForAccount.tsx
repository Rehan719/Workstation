import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { VSBEconomy } from './VSBEconomy';
import { apiJson, errorMessage } from '../../lib/api';
import { useIdentity } from '../../lib/useIdentity';   // who is signed in, from the session
import { seesAdminPages } from '../../lib/roles';

//  W2407 first-impression pass (2026-12-05; the page audit's B3) - THE ECONOMY OF THE ACCOUNT'S OWN ENTITIES. The
//  page opened every account on the workstation apex (vsb_id=workstation-idbo), whose routes answer any account that
//  is not the administrator "VSB workstation-idbo not found.": five reads failed and the page said so in red. An
//  administrator (and the one person with sign-in off) opens on the apex as before; any other account on its own
//  first entity (GET /api/v1/economy/living-vsbs lists only the entities the account may reach), and, with none, is
//  told it has no entity yet, with the way to make one. Another person's entity named in the address is still
//  answered as one that names none
export const EconomyForAccount: React.FC = () => {
  const identity = useIdentity();
  const admin = seesAdminPages(identity);
  const [sp] = useSearchParams();
  const [own, setOwn] = useState<{ vsb_id: string; name?: string }[] | null>(null);
  const [err, setErr] = useState('');
  useEffect(() => {
    if (!identity || admin) return;
    let live = true;
    apiJson<{ living_vsbs?: { vsb_id: string; name?: string }[] }>('/api/v1/economy/living-vsbs')
      .then(d => { if (live) setOwn(Array.isArray(d?.living_vsbs) ? d.living_vsbs : []); })
      .catch(e => { if (live) setErr(errorMessage(e)); });
    return () => { live = false; };
  }, [identity, admin]);
  if (identity && admin) return <VSBEconomy />;
  if (err) return <p role="alert" data-testid="economy-own-unread" className="text-xs text-vital font-bold">Your entities could not be read, so no economy is shown: {err}</p>;
  if (!identity || !own) return <p data-testid="economy-reading" className="text-xs text-slate-500">Reading your entities…</p>;
  const asked = sp.get('vsb');
  if (!asked && own.length === 0) {
    return (
      <div data-testid="economy-no-entity" className="p-8 rounded-2xl border border-slate-800 space-y-3">
        <h2 className="text-lg font-black text-white uppercase tracking-tight">No entity yet</h2>
        <p className="text-xs text-slate-400 font-bold leading-relaxed">
          An economy belongs to an enterprise, and this account has none yet, so there is nothing to show here. A
          Genesis makes one; its economy (virtual WST: no real money moves) is then shown on this page.
        </p>
        <Link to="/genesis" data-testid="economy-no-entity-genesis" className="inline-block text-xs font-black uppercase tracking-widest text-highlight">
          Start a Genesis
        </Link>
      </div>
    );
  }
  return <VSBEconomy start={asked ?? own[0].vsb_id} apex={false} />;
};
