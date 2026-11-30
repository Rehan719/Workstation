import React, { useEffect, useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { Copy, UserPlus } from 'lucide-react';
import { whoami, type WhoAmI } from '../lib/auth';
import { apiJson, errorMessage } from '../lib/api';
import { signInNow, stillSignedIn } from '../lib/outputHistory';   // W1700 - the sign-in this panel was loaded for
import { SignInChanged } from './SignInChanged';   // W1700 - said when another tab's sign-in stops an act

// W1671 (P4.1) - THE INVITE PAGE, in Settings, shown to administrators only. It creates an invited account from a
// name, an email address and a role (POST /api/v1/auth/invite, agentic_core/auth/invite.py): the account has no
// password and cannot sign in. The answer carries a single-use set-password link, once; this panel shows it once,
// with a copy button, and holds it nowhere else (no browser storage, no other page): Done, or leaving the page,
// clears it. The platform sends no email: the administrator sends the link from their own. The server decides who
// may invite and which roles an invitation may carry; the list here is what the page offers.
export const INVITE_ROLES = ['reviewer'] as const;   // W1672 sets the role list; until it lands, a reviewer's alone
export const SEND_IT_YOURSELF = 'Send this link from your own email. It works once and expires in 72 hours.';

type Invited = {
  username: string; name: string; role: string; link: string; expires_at: string;
  replaced_an_unused_link?: boolean;
  tester_role?: string | null; synthetic?: boolean;   // W1673 - said only for a tester's invitation
};
//  W1673 - THE ELEVEN TESTER ROLES, as GET /api/v1/auth/tester-roles lists them for this machine. A tester role names
//  what the account tests and grants nothing (every tester is a reviewer); the page offers only the roles the route
//  says can be invited here, so the child learner only inside a tester sandbox. A synthetic AI tester's account, made
//  up for a test, and every record it makes are labelled AI-simulated. The server decides both.
type TesterRole = {
  id: string; label: string; stands_for: string; main_task: string; live: boolean;
  invitable_here: boolean; invitable_basis: string;
};
type TesterRoles = { roles: TesterRole[]; in_a_tester_sandbox: boolean; ai_simulated_label: string; basis: string };

const BLANK = { name: '', email: '', role: INVITE_ROLES[0] as string, tester_role: '', synthetic: false };

export default function InvitePanel() {
  const [who, setWho] = useState<WhoAmI | null>(null);
  const [form, setForm] = useState(BLANK);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [made, setMade] = useState<Invited | null>(null);
  const [testerRoles, setTesterRoles] = useState<TesterRoles | null>(null);   // W1673
  const [testerNote, setTesterNote] = useState('');
  const [copied, setCopied] = useState<'' | 'copied' | 'refused'>('');
  //  W1700 - THE PERSON THIS PANEL WAS LOADED FOR (review 1). Settings draws it for whoever is signed in when the page
  //  opens, and shows it to an administrator only. A page left open while another tab of this browser signs in as
  //  someone else (the tabs share this storage, and this panel is told nothing) still shows it, and Create the
  //  invitation was sent under the next person's sign-in (made, and its link shown here, when that person is an
  //  administrator too). It now asks first, before anything is sent, whether the person signed in now is the one this
  //  panel was loaded for (lib/outputHistory.ts's stillSignedIn, as Settings' own acts ask); when not, it does nothing
  //  and says why, with a link that reloads the page.
  const [loadedFor] = useState(signInNow);
  const [signInMoved, setSignInMoved] = useState(false);
  const stillTheirs = (): boolean => {
    const theirs = stillSignedIn(loadedFor);
    setSignInMoved(!theirs);
    return theirs;
  };

  useEffect(() => {
    let live = true;
    whoami().then(w => { if (live) setWho(w); });
    return () => { live = false; };
  }, []);

  //  W1673 - the tester roles, read once the session is known to be an administrator's; a read that failed is said,
  //  and the page then invites a person in no tester role
  useEffect(() => {
    if (!who || who.mode !== 'authenticated' || who.role !== 'admin') return;
    let live = true;
    apiJson<TesterRoles>('/api/v1/auth/tester-roles')
      .then(d => { if (live) { setTesterRoles(d); setTesterNote(''); } })
      .catch(e => { if (live) { setTesterRoles(null); setTesterNote(`The tester roles could not be read (${errorMessage(e)}), so this page invites a person in no tester role.`); } });
    return () => { live = false; };
  }, [who]);

  //  only an administrator's session shows the panel: sign-in off, a session not known, or any other role, nothing
  if (!who || who.mode !== 'authenticated' || who.role !== 'admin') return null;

  const link = made ? `${window.location.origin}${made.link}` : '';
  //  W1673 - only the roles the route says can be invited here
  const offered = (testerRoles?.roles ?? []).filter(r => r.invitable_here);
  const labelOf = (id: string) => testerRoles?.roles.find(r => r.id === id)?.label ?? id;

  const send = async () => {
    if (!stillTheirs()) return;   // W1700 - first, before the invitation is sent
    setBusy(true); setError(''); setMade(null); setCopied('');
    try {
      const d = await apiJson<Invited>('/api/v1/auth/invite', {
        method: 'POST', body: {
          name: form.name, email: form.email, role: form.role,
          //  W1673 - a tester role and the synthetic mark only when chosen: a person's invitation is sent as before
          ...(form.tester_role ? { tester_role: form.tester_role } : {}),
          ...(form.synthetic ? { synthetic: true } : {}),
        },
      });
      setMade(d);
      setForm(BLANK);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link);
      setCopied('copied');
    } catch {
      setCopied('refused');   // a browser with no clipboard, or one that refused: the link is still on screen to copy
    }
  };

  const done = () => { setMade(null); setCopied(''); };

  return (
    <Card className="p-8 space-y-4" data-testid="invite-panel">
      <h3 className="text-sm font-black text-white uppercase tracking-wide flex items-center gap-2">
        <UserPlus size={14} /> Invite a person
      </h3>
      <p className="text-[11px] text-slate-500 leading-relaxed">
        Only administrators see this. It makes an account for the person with no password: they set their own from a
        link you send them, and nobody else sees it. The platform sends no email, and self-serve sign-up stays off.
      </p>
      <div className="grid grid-cols-1 @[480px]:grid-cols-3 gap-2">
        <label className="text-[10px] text-slate-400 flex flex-col gap-1">Name
          <input value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} autoComplete="off"
            className="bg-slate-900 border border-slate-800 rounded-lg p-2.5 text-sm text-white" />
        </label>
        <label className="text-[10px] text-slate-400 flex flex-col gap-1">Email address
          <input value={form.email} onChange={e => setForm({ ...form, email: e.target.value })} type="email" autoComplete="off"
            className="bg-slate-900 border border-slate-800 rounded-lg p-2.5 text-sm text-white" />
        </label>
        <label className="text-[10px] text-slate-400 flex flex-col gap-1">Role
          <select value={form.role} onChange={e => setForm({ ...form, role: e.target.value })}
            className="bg-slate-900 border border-slate-800 rounded-lg p-2.5 text-sm text-white">
            {INVITE_ROLES.map(r => <option key={r} value={r}>{r}</option>)}
          </select>
        </label>
      </div>
      {/* W1673 - a tester role, and the mark of a synthetic AI tester */}
      <div className="grid grid-cols-1 @[480px]:grid-cols-2 gap-2">
        <label className="text-[10px] text-slate-400 flex flex-col gap-1">Tester role
          <select value={form.tester_role} onChange={e => setForm({ ...form, tester_role: e.target.value })}
            className="bg-slate-900 border border-slate-800 rounded-lg p-2.5 text-sm text-white">
            <option value="">None: a person invited in no tester role</option>
            {offered.map(r => <option key={r.id} value={r.id}>{r.label}</option>)}
          </select>
        </label>
        <label className="text-[10px] text-slate-400 flex items-center gap-2">
          <input type="checkbox" checked={form.synthetic}
            onChange={e => setForm({ ...form, synthetic: e.target.checked })} />
          Synthetic AI tester
        </label>
      </div>
      {testerNote && <p data-testid="invite-tester-roles-note" className="text-[11px] text-amber-400">{testerNote}</p>}
      {form.synthetic && testerRoles && (
        <p data-testid="invite-synthetic-label" className="text-[11px] text-slate-400">
          Its account and every record it makes are marked: {testerRoles.ai_simulated_label}
        </p>
      )}
      <div className="flex items-center gap-3">
        <Button onClick={send} disabled={busy || !form.name.trim() || !form.email.trim()}
          className="bg-sky-500/20 text-sky-300 text-xs">Create the invitation</Button>
        {error && <p role="alert" data-testid="invite-error" className="text-[11px] text-vital font-bold">{error}</p>}
      </div>
      {signInMoved && <SignInChanged />}
      {made && (
        <div data-testid="invite-made" className="space-y-2 border border-sky-500/30 rounded-xl p-4">
          <p className="text-[11px] text-slate-300">
            Invited {made.name} ({made.username}) as {made.role}.
            {made.replaced_an_unused_link ? ' The link made for this email address before no longer works.' : ''}
          </p>
          {(made.tester_role || made.synthetic) && (
            <p data-testid="invite-made-tester" className="text-[11px] text-slate-300">
              {made.tester_role ? `Tester role: ${labelOf(made.tester_role)}.` : 'No tester role.'}
              {made.synthetic ? ` A synthetic AI tester: ${testerRoles?.ai_simulated_label ?? 'its records are marked AI-simulated.'}` : ''}
            </p>
          )}
          <div className="flex items-center gap-2">
            <input readOnly value={link} aria-label="The set-password link" data-testid="invite-link"
              onFocus={e => e.currentTarget.select()}
              className="flex-1 bg-slate-900 border border-slate-800 rounded-lg p-2.5 text-xs text-white font-mono" />
            <Button onClick={copy} className="bg-slate-800 text-white text-xs"><Copy size={13} /> Copy</Button>
          </div>
          {copied === 'copied' && <p role="status" className="text-[11px] text-emerald-300">Copied.</p>}
          {copied === 'refused' && (
            <p role="status" className="text-[11px] text-amber-300">
              The browser did not copy it: select the link and copy it by hand.
            </p>
          )}
          <p data-testid="invite-send-it-yourself" className="text-sm text-white font-bold">{SEND_IT_YOURSELF}</p>
          <p className="text-[11px] text-slate-500 leading-relaxed">
            It is shown here once: Done, or leaving this page, clears it, and no other page shows it again. It expires
            at {made.expires_at} (UTC). If it runs out unused, invite the same email address again for a new one.
          </p>
          <Button onClick={done} variant="outline" className="text-[10px] border-slate-800 text-slate-400">Done</Button>
        </div>
      )}
    </Card>
  );
}
