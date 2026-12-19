// G52 (W1917, P6.8 clause 2; reused by an organisation's meeting, FU-2718) - SCREEN SHARE IN A ROOM. The screen is a
// track the browser adds to the peer connections the room's page already made (with no ICE servers, host candidates
// only): it goes browser to browser to the people in the room only and never to a server. This component asks the
// browser for the screen (getDisplayMedia), tells the room who is sharing ({base}/screen/start, /stop), and hands the
// track to the page, which renegotiates over the room's own signals. It makes no peer connection of its own.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

interface ScreenState { sharing: string | null; yours: boolean; said: string; relay: string }

const small = 'text-[11px] text-slate-400 leading-relaxed';
const act = 'text-[10px] font-bold text-aura underline disabled:text-slate-600 disabled:no-underline';

export const ScreenShare: React.FC<{ base: string; query?: string; onTrack?: (s: MediaStream | null) => void }> = ({ base, query = '', onTrack }) => {
  const [state, setState] = useState<ScreenState | null>(null);
  const [said, setSaid] = useState('');
  const stream = useRef<MediaStream | null>(null);

  const load = useCallback(() => {
    apiJson<ScreenState>(`${base}/screen${query}`).then(s => setState(s && typeof s.said === 'string' ? s : null)).catch(e => setSaid(errorMessage(e)));
  }, [base, query]);
  useEffect(() => { load(); const t = window.setInterval(load, 3000); return () => window.clearInterval(t); }, [load]);

  const stopLocal = () => { stream.current?.getTracks().forEach(t => t.stop()); stream.current = null; onTrack?.(null); };

  const start = async () => {
    setSaid('');
    try {
      await apiJson(`${base}/screen/start${query}`, { method: 'POST' });
      if (!navigator.mediaDevices?.getDisplayMedia) { setSaid('This browser cannot share a screen, so nothing is sent.'); return; }
      stream.current = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: false });
      onTrack?.(stream.current);
      load();
    } catch (e) { setSaid(errorMessage(e)); }
  };
  const stop = () => {
    stopLocal();
    apiJson(`${base}/screen/stop${query}`, { method: 'POST' }).then(load).catch(e => setSaid(errorMessage(e)));
  };

  if (!state) return <p role="status" className={small}>{said}</p>;
  return (
    <div className="space-y-1" aria-label="Screen share">
      <p className={small} data-testid="screen-said">{state.said}</p>
      <p className={small}>{state.sharing ? (state.yours ? 'You are sharing your screen.' : 'Someone in this room is sharing their screen.') : 'No one is sharing a screen.'}</p>
      {state.yours
        ? <button type="button" className={act} onClick={stop}>Stop sharing</button>
        : <button type="button" className={act} disabled={!!state.sharing} onClick={() => { void start(); }}>Share my screen</button>}
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </div>
  );
};

export default ScreenShare;
