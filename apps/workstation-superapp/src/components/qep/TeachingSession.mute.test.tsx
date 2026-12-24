// G77 (FU-2985; P6.8 clause 2) - a learner in their breakout no longer hears the session's main room, and the main room
// no longer hears them: rendered against the routes' answers in their shape, with a made-up peer connection and a
// made-up microphone (no media is made). Moving into the breakout switches the main room's microphone track and every
// incoming track off (each kept, enabled false); back in the session both are on again. Made-up stand-ins only.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { MAIN_MUTED, TeachingSession } from './TeachingSession';

const ID = 'ts-g77aaaaaaaa';
const B = `/api/v1/qep/teaching/${ID}`;

interface FakeTrack { enabled: boolean; stop: () => void }
const mics: FakeTrack[] = [];
const incoming: FakeTrack[] = [];

class FakePC {
  receivers: { track: FakeTrack }[];
  onicecandidate: unknown = null;
  ontrack: unknown = null;
  constructor() {
    const t = { enabled: true, stop: () => undefined };
    incoming.push(t);
    this.receivers = [{ track: t }];
  }
  addTrack() { return {}; }
  getReceivers() { return this.receivers; }
  async createOffer() { return { type: 'offer', sdp: 'v=0' }; }
  async createAnswer() { return { type: 'answer', sdp: 'v=0' }; }
  async setLocalDescription() { return undefined; }
  async setRemoteDescription() { return undefined; }
  async addIceCandidate() { return undefined; }
  close() { return undefined; }
}

function serve(table: Record<string, { status: number; body: unknown }>) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    const r = table[`${method} ${url}`] ?? { status: 200, body: {} };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body } as unknown as Response;
  }));
}

describe('TeachingSession breakout mutes the main room (G77, FU-2985)', () => {
  afterEach(() => { vi.unstubAllGlobals(); mics.length = 0; incoming.length = 0; });

  it("mutes the main room both ways while the learner is in the breakout, and unmutes it back in the session", async () => {
    vi.stubGlobal('RTCPeerConnection', FakePC);
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: { getUserMedia: async () => { const t = { enabled: true, stop: () => undefined }; mics.push(t); return { getTracks: () => [t] }; } },
    });
    serve({
      'GET /api/v1/qep/teaching': { status: 200, body: { sessions: [{ id: ID, kind: 'group', title: 'G77 made-up group', starts_at: '2026-12-24T10:00Z', minutes: 45, state: 'scheduled', you: 'learner', teacher: 'made-up teacher', learners: 2 }], held: null } },
      [`POST ${B}/live/join`]: { status: 200, body: { peer_id: 'p1', peers: ['p0'], relay: 'none: browser to browser', you: 'learner' } },
      [`GET ${B}/live/signals`]: { status: 200, body: { signals: [] } },
      [`GET ${B}/live/lines?since=0`]: { status: 200, body: { lines: [] } },
      [`GET ${B}/live/materials`]: { status: 200, body: { materials: [] } },
      [`GET ${B}/live/breakouts`]: { status: 200, body: { breakout_id: 'bo-1', groups: 2, said: 'G77 stand-in.' } },
      [`POST ${B}/live/join?room=breakout`]: { status: 200, body: { peer_id: 'p1', peers: ['p2'], relay: 'none', you: 'learner' } },
      [`GET ${B}/live/signals?room=breakout`]: { status: 200, body: { signals: [] } },
      [`POST ${B}/live/leave?room=breakout`]: { status: 200, body: { left: true } },
    });
    render(<TeachingSession signedIn />);
    fireEvent.click(await screen.findByRole('button', { name: 'Open' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Join with audio' }));
    await waitFor(() => expect(screen.getByTestId('teaching-relay')).toBeTruthy());
    const mainMic = mics[0];
    const mainIn = incoming[0];
    expect(mainMic.enabled && mainIn.enabled).toBe(true);

    fireEvent.click(screen.getByRole('button', { name: 'Find my breakout' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Move into my breakout' }));
    await waitFor(() => expect(screen.getByTestId('breakout-joined')).toBeTruthy());
    await waitFor(() => expect(mainMic.enabled).toBe(false));
    expect(mainIn.enabled).toBe(false);
    expect(screen.getByTestId('main-room-muted').textContent).toBe(MAIN_MUTED);
    // the breakout's own microphone and audio are on
    expect(mics[1].enabled && incoming[1].enabled).toBe(true);

    fireEvent.click(screen.getByRole('button', { name: 'Back to the session' }));
    await waitFor(() => expect(mainMic.enabled).toBe(true));
    expect(mainIn.enabled).toBe(true);
    expect(screen.queryByTestId('main-room-muted')).toBeNull();
  });
});
