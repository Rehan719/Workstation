import { useEffect, useState } from 'react';
import { bodyDetail, bodyOrNull, errorMessage } from './api';

//  G49 (FU-2140) - A TAKE MADE WITH HEAR YOURSELF, SHARED WITH THE LEARNER'S EDUCATOR AT THEIR CLICK. The circle panel
//  (components/qep/CirclePanel.tsx) says here whether the recording share opens for the account signed in: only where
//  the circle's own answer says so (GET /api/v1/qep/circle: recording_open, the server's decision under hold H28 and
//  the recordings' switch). The studio reads it and hands HearYourself an onShare only then; HearYourself itself still
//  sends nothing: the take is handed here at the learner's click on "Share this recording with my educator", and this
//  sends that one take, once, to POST /api/v1/qep/circle/recordings (circle.share_recording: kept 30 days, read only
//  by the learner and their educator, deletable at any time). The answer's sentence is the server's.
let open = false;
const heard = new Set<() => void>();

export function offerRecordingShare(on: boolean): void {
  open = on;
  heard.forEach(h => h());
}

/** Sends the one take; answers the server's sentence, or its refusal in its own words (never rejects). */
export async function shareTake(take: Blob): Promise<string> {
  try {
    const res = await fetch('/api/v1/qep/circle/recordings', {
      method: 'POST',
      headers: { 'Content-Type': take.type || 'audio/webm' },
      body: take,
    });
    const j = await bodyOrNull<{ basis?: string; detail?: unknown }>(res);
    if (!res.ok) return j && typeof j === 'object' && 'detail' in j ? bodyDetail(j, res.statusText) : `Not shared (${res.status}).`;
    return `Shared with your educator. ${j?.basis ?? ''}`.trim();
  } catch (e) {
    return `Not shared: ${errorMessage(e)}`;
  }
}

/** The share to hand HearYourself, or null where the circle's answer does not open it. */
export function useRecordingShare(): ((take: Blob) => Promise<string>) | null {
  const [on, setOn] = useState(open);
  useEffect(() => {
    const h = () => setOn(open);
    heard.add(h);
    h();
    return () => { heard.delete(h); };
  }, []);
  return on ? shareTake : null;
}
