// FU-3621 - reads, for the one tick box (components/SendOutside.tsx), whether an outside AI is turned on and a tick could
// send anything now (GET /api/v1/send-outside). Asked for a signed-in person only, or with sign-in off: at boot, at each
// change of who is signed in, and again after a minute when the person comes back to the page or opens another.
import { useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';
import { whoami } from '../../lib/auth';
import { readSendState, setSendState } from '../../lib/sendOutside';

const STALE_MS = 60_000;

export function SendOutsideSync(): null {
  const { pathname } = useLocation();
  const readAt = useRef(0);
  const read = useRef(async (): Promise<void> => {
    readAt.current = Date.now();
    const { mode } = await whoami();
    if (mode === 'authenticated' || mode === 'auth-off') await readSendState(); else setSendState(null);
  });
  useEffect(() => {
    const later = (): void => { if (Date.now() - readAt.current > STALE_MS) void read.current(); };
    const changed = (): void => { setSendState(null); void read.current(); };
    window.addEventListener('focus', later);
    window.addEventListener('ws:identity', changed);
    return () => { window.removeEventListener('focus', later); window.removeEventListener('ws:identity', changed); };
  }, []);
  useEffect(() => { if (Date.now() - readAt.current > STALE_MS) void read.current(); }, [pathname]);
  return null;
}
