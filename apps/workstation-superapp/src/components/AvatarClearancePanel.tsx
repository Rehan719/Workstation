import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';
import { signInNow, stillSignedIn } from '../lib/outputHistory';   // W1700 - the sign-in this panel was loaded for
import { SignInChanged } from './SignInChanged';   // W1700 - said when another tab's sign-in stops an act

type Dict = Record<string, any>;

/**
 * FU-471, option 3 (Owner ruling 2026-10-06) — the two RECORDS the avatar's clearance gates read.
 *
 * Gate 2 counts a learner's standing approval of what the avatar is for; a message is never a signature.
 * Gate 3 balances each reply over the Owner's recorded goals. Neither is assumed: until both exist, a reply is
 * withheld and says which one is missing. Scope is by MODE, not by content.
 */
export const AvatarClearancePanel: React.FC = () => {
  //  W980 (FU-399 part 13) - null is NOT READ: an unread list is never said as an empty one
  const [rats, setRats] = useState<Dict[] | null>(null);
  const [highImpact, setHighImpact] = useState<string[]>([]);
  const [purpose, setPurpose] = useState('');
  const [goals, setGoals] = useState<Dict | null>(null);
  const [err, setErr] = useState('');
  const [goalsErr, setGoalsErr] = useState('');
  //  W1700 - THE PERSON THIS PANEL WAS LOADED FOR (review 1). Settings draws it, with its own reads, for whoever is
  //  signed in when the page opens. A page left open while another tab of this browser signs in as someone else (the
  //  tabs share this storage, and this panel is told nothing) still shows the last person's approvals, and Record
  //  approval recorded a standing approval, which the clearance chain counts, in the next person's account under their
  //  token, with what was typed here; Withdraw was sent under it too (and withdrew the last person's approval when the
  //  next is an administrator). Each act now asks first, before anything is sent, whether the person signed in now is
  //  the one this panel was loaded for (lib/outputHistory.ts's stillSignedIn, as Settings' own acts ask); when not, it
  //  does nothing and says why, with a link that reloads the page.
  const [loadedFor] = useState(signInNow);
  const [signInMoved, setSignInMoved] = useState(false);
  const stillTheirs = (): boolean => {
    const theirs = stillSignedIn(loadedFor);
    setSignInMoved(!theirs);
    return theirs;
  };

  //  W980 - EACH READ SAYS ITS OWN FAILURE. Both sat in one try, so a failed approvals read left the list saying
  //  "No approval is recorded" over approvals nothing had read, and a failed goals read was said as "none recorded".
  const load = async () => {
    try {
      const r = await apiJson<Dict>('/api/v1/avatar/ratifications');
      setRats(r.ratifications || []);
      setHighImpact(r.high_impact_modes || []);
      setErr('');
    } catch (e: any) {
      setRats(null);
      setErr(`The avatar's clearance records could not be read: ${errorMessage(e)}`);
    }
    try { setGoals(await apiJson<Dict>('/api/v1/avatar/balance-objectives')); setGoalsErr(''); }
    catch (e: any) { setGoals(null); setGoalsErr(errorMessage(e)); }
  };
  useEffect(() => { load(); }, []);

  const record = async () => {
    if (!stillTheirs()) return;   // W1700 - first, before the approval is sent
    try {
      await apiJson('/api/v1/avatar/ratifications', { method: 'POST', body: { purpose, modes: ['instructor'] } });
      setPurpose('');
      await load();
    } catch (e: any) { setErr(`Not recorded: ${errorMessage(e)}`); }
  };
  const revoke = async (id: string) => {
    if (!stillTheirs()) return;   // W1700 - first, before the withdrawal is sent
    try { await apiJson(`/api/v1/avatar/ratifications/${id}/revoke`, { method: 'POST' }); await load(); }
    catch (e: any) { setErr(`Not revoked: ${errorMessage(e)}`); }
  };

  const active = (rats ?? []).filter(r => !r.revoked_at);
  return (
    <div className="space-y-3" data-testid="avatar-clearance-panel">
      <h3 className="text-sm font-black text-white uppercase tracking-wide">What I want the avatar for</h3>
      <p className="text-[11px] text-slate-500 leading-relaxed">
        The avatar's replies are checked by a constitutional clearance chain. One check asks whether you approved
        what the avatar is doing: a message on its own never counts. Record it once here; you can withdraw it at
        any time. The approval covers a MODE, not particular words. {highImpact.length > 0 && <>High-impact modes
        ({highImpact.join(', ')}) also need the Owner's co-signature.</>}
      </p>
      {err && <p className="text-[10px] text-vital" data-testid="avatar-clearance-error">{err}</p>}
      <ul className="space-y-1" data-testid="avatar-ratifications">
        {rats === null && err && <li className="text-[10px] text-amber-400/90" data-testid="avatar-ratifications-unread">The approvals were not read, so whether one is recorded is not known.</li>}
        {rats !== null && active.length === 0 && <li className="text-[10px] text-amber-400/90" data-testid="avatar-ratifications-none">No approval is recorded, so replies are not cleared by the chain.</li>}
        {active.map(r => (
          <li key={r.id} className="text-[10px] text-slate-300 flex items-center gap-2">
            <span>{String(r.purpose)} · modes {(r.modes || []).join(', ')} · signed by {(r.signatories || []).join(', ')}</span>
            <button type="button" className="px-2 py-0.5 rounded border border-slate-700 text-[9px]"
              onClick={() => revoke(r.id)}>Withdraw</button>
          </li>
        ))}
      </ul>
      {/* P3.30 (ledger v16 R5.5) — said BEFORE the button, and only while it is true: the condition reads the goals
          payload this panel already fetches. No goals editor is added here (the Owner ruled that it waits). */}
      {goals && !(Array.isArray(goals.objectives) && goals.objectives.length > 0) && (
        <p className="text-[10px] text-amber-400/90 leading-relaxed" data-testid="avatar-approval-without-goals">
          Before you record an approval: no reply goals are recorded ({String(goals.basis ?? 'the goals record was not read')}).
          With an approval and no goals, the chain runs on every reply in that mode and withholds it. With no
          approval the avatar's ordinary answer is shown and marked as not cleared. Reply goals are set by the Owner.
        </p>
      )}
      <div className="flex gap-2">
        <input value={purpose} onChange={e => setPurpose(e.target.value)} placeholder="e.g. help me revise maths"
          className="flex-1 bg-slate-950 border border-slate-800 rounded px-2 py-1 text-[11px] text-slate-200"
          data-testid="avatar-ratification-purpose" />
        <button type="button" disabled={!purpose.trim()} onClick={record} data-testid="avatar-ratification-record"
          className="px-3 py-1 rounded bg-slate-800 text-[10px] text-white disabled:opacity-40">Record approval</button>
      </div>
      {signInMoved && <SignInChanged />}
      <p className="text-[10px] text-slate-500 leading-relaxed" data-testid="avatar-balance-goals">
        Reply goals (set by the Owner):{' '}
        {goals === null
          ? (goalsErr ? `not read — ${goalsErr}` : '')
          : Array.isArray(goals.objectives) && goals.objectives.length > 0
            ? goals.objectives.map((o: Dict) => `${o.name} → ${o.direction}`).join(' · ') + ` (${String(goals.basis ?? '')})`
            : `none recorded — ${String(goals.basis ?? 'the record gives no basis')}`}
      </p>
    </div>
  );
};

export default AvatarClearancePanel;
