// G47 (FU-2838, P6.19 clause 1) - A CHILD SIGNS IN WITH THE ONE-TIME CODE ITS GUARDIAN GAVE. On the sign-in page, below
// the password form: a child has no password of its own, so this is how a child signs in on a device the guardian is
// not signed in on (the guardian can also hand its own signed-in device to the child, components/GuardianPanel.tsx).
// The code works once, for that child only, for a few minutes; the server's sentence is shown when it does not work.
import React, { useState } from 'react';
import { bodyDetail, bodyOrNull, errorMessage } from '../lib/api';

type Pair = { access_token: string; refresh_token: string };

export const ChildCodeSignIn: React.FC<{ onSignedIn: (d: Pair) => void | Promise<void> }> = ({ onSignedIn }) => {
  const [code, setCode] = useState('');
  const [said, setSaid] = useState('');
  const [busy, setBusy] = useState(false);
  const go = async () => {
    if (!code.trim()) return;
    setBusy(true); setSaid('');
    try {
      const r = await fetch('/api/v1/auth/child-code', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code: code.trim() }),
      });
      const d = await bodyOrNull(r) as any;      // W927 - a body that is not JSON reads as none
      if (!r.ok || !d || typeof d.access_token !== 'string') {
        setSaid(bodyDetail(d, 'That code did not work. Ask your grown-up for a new one.'));   // W1013 - one reading
      } else {
        setCode('');
        await onSignedIn(d as Pair);
      }
    } catch (e) { setSaid(errorMessage(e)); }
    setBusy(false);
  };
  return (
    <div data-testid="child-code-sign-in" className="p-6 rounded-2xl border border-subtle space-y-3">
      <p className="text-sm text-ink font-bold">A code from your grown-up</p>
      <input data-testid="child-code" value={code} onChange={e => setCode(e.target.value)} aria-label="The code from your grown-up"
        autoComplete="one-time-code" onKeyDown={e => e.key === 'Enter' && void go()}
        className="w-full bg-surface border border-subtle rounded-xl p-3 text-lg tracking-widest text-ink font-mono" />
      <button type="button" data-testid="child-code-go" onClick={() => void go()} disabled={busy || !code.trim()}
        className="px-4 py-2 rounded-xl border border-subtle text-ink text-sm font-bold">Use the code</button>
      {said && <p role="alert" data-testid="child-code-said" className="text-danger text-sm">{said}</p>}
    </div>
  );
};

export default ChildCodeSignIn;
