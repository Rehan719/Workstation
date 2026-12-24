// G52 (W1916, W1917; P6.8) - THE LIVE CORE'S ROOM IN A PAGE: join, the room's signals, leave, and a shared screen's
// track. Every peer connection is made with no ICE servers, and only a host candidate is sent or taken (the platform's
// own network; no relay, no STUN or TURN server). G70 (FU-2896): query (e.g. '?room=breakout') is added to each of the
// room's routes, so the same hook joins a teaching session's breakout room. The microphone is asked for when the person joins and its audio
// goes browser to browser to the room's people only: nothing here records, transcribes or sends it to a server or a
// machine. base: a room's live routes ({base}/join, /signal, /signals, /leave), each behind its domain's own gate.
// G77 (FU-2985): quiet(true) mutes the room both ways while its person is elsewhere (a teaching session's breakout): the
// person's microphone stops reaching the room's people, and the room's incoming audio is switched off, each track kept
// (enabled false), so quiet(false) brings both back without joining again. A track that arrives while quiet comes in
// switched off.
import { useCallback, useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';
import { hostOnly } from '../org/LiveMeeting';

interface Signal { from: string; kind: string; payload: string }

export function useLiveRoom<J extends { peers: string[] }>(base: string, onSaid: (s: string) => void, query = '') {
  const [joined, setJoined] = useState<J | null>(null);
  const peers = useRef<Record<string, RTCPeerConnection>>({});
  const media = useRef<MediaStream | null>(null);
  const silent = useRef(false);

  const send = useCallback((to: string, k: string, payload: string) =>
    apiJson(`${base}/signal${query}`, { method: 'POST', body: { to_peer: to, kind: k, payload } }).catch(e => onSaid(errorMessage(e))), [base, onSaid, query]);

  const connection = useCallback((peer: string): RTCPeerConnection | null => {
    if (typeof RTCPeerConnection === 'undefined') return null;
    if (peers.current[peer]) return peers.current[peer];
    const pc = new RTCPeerConnection({ iceServers: [] });
    pc.onicecandidate = ev => { if (ev.candidate && hostOnly(ev.candidate.candidate)) void send(peer, 'candidate', ev.candidate.candidate); };
    media.current?.getTracks().forEach(t => pc.addTrack(t, media.current as MediaStream));
    pc.ontrack = ev => { if (ev.track) ev.track.enabled = !silent.current; };
    peers.current[peer] = pc;
    return pc;
  }, [send]);

  useEffect(() => {
    if (!joined) return undefined;
    const t = window.setInterval(() => {
      apiJson<{ signals: Signal[] }>(`${base}/signals${query}`).then(async r => {
        for (const sg of r.signals) {
          const pc = connection(sg.from);
          if (!pc) continue;
          if (sg.kind === 'offer') {
            await pc.setRemoteDescription({ type: 'offer', sdp: sg.payload });
            const ans = await pc.createAnswer();
            await pc.setLocalDescription(ans);
            void send(sg.from, 'answer', ans.sdp || '');
          } else if (sg.kind === 'answer') await pc.setRemoteDescription({ type: 'answer', sdp: sg.payload });
          else if (sg.kind === 'candidate' && hostOnly(sg.payload)) await pc.addIceCandidate({ candidate: sg.payload, sdpMid: '0', sdpMLineIndex: 0 });
          else if (sg.kind === 'bye') { pc.close(); delete peers.current[sg.from]; }
        }
      }).catch(e => onSaid(errorMessage(e)));
    }, 1500);
    return () => window.clearInterval(t);
  }, [joined, base, query, connection, send, onSaid]);

  const join = async () => {
    onSaid('');
    try {
      const j = await apiJson<J>(`${base}/join${query}`, { method: 'POST' });
      if (navigator.mediaDevices?.getUserMedia) media.current = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
      setJoined(j);
      for (const p of j.peers) {
        const pc = connection(p);
        if (!pc) { onSaid('This browser cannot make a peer connection, so no media is sent.'); break; }
        const offer = await pc.createOffer();
        await pc.setLocalDescription(offer);
        void send(p, 'offer', offer.sdp || '');
      }
    } catch (e) { onSaid(errorMessage(e)); }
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

  const leave = (then?: () => void) => {
    Object.values(peers.current).forEach(pc => pc.close());
    peers.current = {};
    media.current?.getTracks().forEach(t => t.stop());
    media.current = null;
    setJoined(null);
    apiJson(`${base}/leave${query}`, { method: 'POST' }).then(() => then?.()).catch(e => onSaid(errorMessage(e)));
  };

  const quiet = useCallback((on: boolean) => {
    silent.current = on;
    media.current?.getTracks().forEach(t => { t.enabled = !on; });
    Object.values(peers.current).forEach(pc => {
      (typeof pc.getReceivers === 'function' ? pc.getReceivers() : []).forEach(r => { if (r.track) r.track.enabled = !on; });
    });
  }, []);

  return { joined, join, leave, shareScreen, quiet };
}
