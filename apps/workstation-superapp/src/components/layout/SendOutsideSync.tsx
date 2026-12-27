// FU-9752 - reads, for the one tick box (components/SendOutside.tsx), whether an outside AI is turned on and a tick could
// send anything now (GET /api/v1/send-outside). Asked for a signed-in person only, or with sign-in off: at boot, at each
// change of who is signed in, and again after a minute when the person comes back to the page or opens another. Who is
// signed in is read through useIdentity, as every panel of the shell reads it (W1237): in this tab and in another.
import { useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';
import { readSendState, setSendState } from '../../lib/sendOutside';
import { useIdentity } from '../../lib/useIdentity';

const STALE_MS = 60_000;

export function SendOutsideSync(): null {
  const { pathname } = useLocation();
  const mode = useIdentity()?.mode;
  const may = mode === 'authenticated' || mode === 'auth-off';
  const readAt = useRef(0);
  useEffect(() => {
    if (!may) { setSendState(null); return undefined; }
    const read = (): void => { readAt.current = Date.now(); void readSendState(); };
    const later = (): void => { if (Date.now() - readAt.current > STALE_MS) read(); };
    read();
    window.addEventListener('focus', later);
    return () => { window.removeEventListener('focus', later); };
  }, [may]);
  useEffect(() => {
    if (may && Date.now() - readAt.current > STALE_MS) { readAt.current = Date.now(); void readSendState(); }
  }, [may, pathname]);
  return null;
}
