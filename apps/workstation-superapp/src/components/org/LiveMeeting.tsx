// W2213 + W2214 (merged round G17 (R08); P9.8) - A MEETING JOINED LIVE, AND ITS RECORDS HELD FOR A POLICY. Audio first,
// video optional; browser to browser on the platform's own network with host candidates only (the peer connection is
// made with no ICE servers at all, and a candidate that is not a host candidate is never sent); no media relay is hosted,
// and the page says so. Recording and transcription are held for every account ("held: no recording policy is
// approved"); the records shown are synthetic, each with its expiry policy and the person's own consent and removal.
// Read from /api/v1/org/{vsb_id}/meetings/{meeting_id}/live and /records, and said as the server says it.
// FU-2718 (merged round G52): the screen share and the whiteboard are W1917's own components (components/live/), on the
// meeting's own routes behind the same gate; a shared screen is a track added to these same peer connections.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';
import { ScreenShare } from '../live/ScreenShare';
import { Whiteboard } from '../live/Whiteboard';

interface LiveState { open: boolean; joined: number; mesh_cap: number; relay: string; screen_share: string; host_candidates_only: boolean }
interface Joined { peer_id: string; peers: string[]; mesh_cap: number; relay: string; ice_servers: unknown[] }
interface Signal { from: string; kind: string; payload: string }
interface RecordItem { item_id: string; kind: string; participant_label: string | null; yours: boolean; text: string | null; label: string; removed: string | null; your_consent: string | null; expiry: { policy: string } }

const head = 'text-[10px] font-black uppercase tracking-widest text-highlight';
const small = 'text-[11px] text-slate-400 leading-relaxed';
const act = 'text-[10px] font-bold text-aura underline disabled:text-slate-600 disabled:no-underline';

/** A candidate is passed on only when it is a host candidate (the platform's own network). */
export function hostOnly(candidate: string): boolean {
  return /\btyp\s+host\b/i.test(candidate) && !/\b(stuns?|turns?):/i.test(candidate);
}

export const LiveMeeting: React.FC<{ vsbId: string; meetingId: string }> = ({ vsbId, meetingId }) => {
  const base = `/api/v1/org/${encodeURIComponent(vsbId)}/meetings/${encodeURIComponent(meetingId)}`;
  const [state, setState] = useState<LiveState | null>(null);
  const [refused, setRefused] = useState('');
  const [said, setSaid] = useState('');
  const [joined, setJoined] = useState<Joined | null>(null);
  const [video, setVideo] = useState(false);
  const [items, setItems] = useState<RecordItem[]>([]);
  const peers = useRef<Record<string, RTCPeerConnection>>({});
  const media = useRef<MediaStream | null>(null);

  const load = useCallback(() => {
    apiJson<LiveState>(`${base}/live`).then(s => setState(s && typeof s.mesh_cap === 'number' ? s : null)).catch(e => setRefused(errorMessage(e)));
    apiJson<{ items: RecordItem[] }>(`${base}/records`).then(r => setItems(Array.isArray(r?.items) ? r.items : [])).catch(() => setItems([]));
  }, [base]);
  useEffect(load, [load]);

  const send = useCallback((to: string, kind: string, payload: string) =>
    apiJson(`${base}/live/signal`, { method: 'POST', body: { to_peer: to, kind, payload } }).catch(e => setSaid(errorMessage(e))), [base]);

  const connection = useCallback((peer: string): RTCPeerConnection | null => {
    if (typeof RTCPeerConnection === 'undefined') return null;
    if (peers.current[peer]) return peers.current[peer];
    const pc = new RTCPeerConnection({ iceServers: [] });
    pc.onicecandidate = ev => { if (ev.candidate && hostOnly(ev.candidate.candidate)) void send(peer, 'candidate', ev.candidate.candidate); };
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === 'connected' || pc.connectionState === 'failed') {
        void apiJson(`${base}/live/connectivity`, { method: 'POST', body: { outcome: pc.connectionState } }).catch(e => setSaid(errorMessage(e)));
      }
    };
    media.current?.getTracks().forEach(t => pc.addTrack(t, media.current as MediaStream));
    peers.current[peer] = pc;
    return pc;
  }, [base, send]);

  useEffect(() => {
    if (!joined) return undefined;
    const t = window.setInterval(() => {
      apiJson<{ signals: Signal[] }>(`${base}/live/signals`).then(async r => {
        for (const s of r.signals) {
          const pc = connection(s.from);
          if (!pc) continue;
          if (s.kind === 'offer') {
            await pc.setRemoteDescription({ type: 'offer', sdp: s.payload });
            const ans = await pc.createAnswer();
            await pc.setLocalDescription(ans);
            void send(s.from, 'answer', ans.sdp || '');
          } else if (s.kind === 'answer') await pc.setRemoteDescription({ type: 'answer', sdp: s.payload });
          else if (s.kind === 'candidate' && hostOnly(s.payload)) await pc.addIceCandidate({ candidate: s.payload, sdpMid: '0', sdpMLineIndex: 0 });
          else if (s.kind === 'bye') { pc.close(); delete peers.current[s.from]; }
        }
      }).catch(e => setSaid(errorMessage(e)));
    }, 1500);
    return () => window.clearInterval(t);
  }, [joined, base, connection, send]);

  const join = async () => {
    setSaid('');
    try {
      const j = await apiJson<Joined>(`${base}/live/join`, { method: 'POST' });
      if (navigator.mediaDevices?.getUserMedia) media.current = await navigator.mediaDevices.getUserMedia({ audio: true, video });
      setJoined(j);
      for (const p of j.peers) {
        const pc = connection(p);
        if (!pc) { setSaid('This browser cannot make a peer connection, so no media is sent.'); break; }
        const offer = await pc.createOffer();
        await pc.setLocalDescription(offer);
        void send(p, 'offer', offer.sdp || '');
      }
    } catch (e) { setSaid(errorMessage(e)); }
  };

  const shareScreen = async (screen: MediaStream | null) => {
    if (!screen) return;
    for (const [peer, pc] of Object.entries(peers.current)) {
      screen.getTracks().forEach(t => pc.addTrack(t, screen));
      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);
      void send(peer, 'offer', offer.sdp || '');
    }
  };

  const leave = () => {
    Object.values(peers.current).forEach(pc => pc.close());
    peers.current = {};
    media.current?.getTracks().forEach(t => t.stop());
    media.current = null;
    setJoined(null);
    apiJson(`${base}/live/leave`, { method: 'POST' }).then(load).catch(e => setSaid(errorMessage(e)));
  };

  if (refused) return <p role="alert" className="text-xs text-vital">{refused}</p>;
  if (!state) return null;
  return (
    <div className="space-y-2" aria-label="Live meeting">
      <p className={head}>Live</p>
      <p className={small} data-testid="live-relay">{state.relay}</p>
      <p className={small}>At most {state.mesh_cap} people, browser to browser; host candidates only. {state.joined} in the room now.</p>
      <p className={small}>{state.screen_share}</p>
      {joined ? (
        <>
          <button type="button" className={act} onClick={leave}>Leave</button>
          <ScreenShare base={`${base}/live`} onTrack={shareScreen} />
          <Whiteboard base={`${base}/live`} />
        </>
      ) : (
        <div className="flex gap-3 items-center">
          <label className="text-xs text-slate-300"><input type="checkbox" checked={video} onChange={e => setVideo(e.target.checked)} /> Video too (audio first)</label>
          <button type="button" className={act} onClick={() => { void join(); }}>Join with audio</button>
        </div>
      )}
      <p className={head}>Recordings and transcripts</p>
      <button type="button" className={act} onClick={() => apiJson(`${base}/records/capture`, { method: 'POST' }).catch(e => setSaid(errorMessage(e)))}>Record this meeting</button>
      {items.length === 0 && <p className={small}>Nothing is kept for this meeting.</p>}
      <ul className="space-y-1">
        {items.map(it => (
          <li key={it.item_id} className="text-[11px] text-slate-300">
            {it.kind} · {it.label}{it.participant_label ? ` · ${it.participant_label}` : ''} · kept: {it.expiry.policy}
            {it.removed ? ` · ${it.removed}` : it.text ? `: ${it.text}` : ''}
            {it.yours && !it.removed && (
              <button type="button" className={`${act} ms-2`} onClick={() => apiJson(`${base}/records/${it.item_id}/remove`, { method: 'POST' }).then(load).catch(e => setSaid(errorMessage(e)))}>Remove my part</button>
            )}
          </li>
        ))}
      </ul>
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </div>
  );
};

export default LiveMeeting;
