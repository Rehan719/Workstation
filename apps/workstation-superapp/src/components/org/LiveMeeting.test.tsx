// W2213 + W2214 (merged round G17; P9.8) - the live meeting: no relay (its sentence), host candidates only, and
// recording held in the server's words for every account.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { LiveMeeting, hostOnly } from './LiveMeeting';

const RELAY = "no media relay is hosted: meetings work only on the platform's own network";
const HELD = 'held: no recording policy is approved. Recording and transcription are held for every account.';

describe('the live meeting (W2213, W2214)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W2213 passes host candidates only', () => {
    expect(hostOnly('candidate:1 1 udp 2122260223 made-up.local 50000 typ host generation 0')).toBe(true);
    expect(hostOnly('candidate:2 1 udp 1686052607 made-up-srflx.invalid 50001 typ srflx raddr made-up-base.invalid rport 50000')).toBe(false);
    expect(hostOnly('candidate:3 1 udp 41885439 made-up-relay.invalid 3478 typ relay raddr made-up-base.invalid rport 0')).toBe(false);
    expect(hostOnly('typ host stun:stun.example.org')).toBe(false);
  });

  it('W2213 says no relay is hosted and W2214 says recording is held in the server\'s words', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      if (url.endsWith('/records/capture')) return { ok: false, status: 423, statusText: '', json: async () => ({ detail: HELD }) } as unknown as Response;
      if (url.endsWith('/records')) return { ok: true, status: 200, statusText: '', json: async () => ({ items: [{ item_id: 'mr-aaaaaaaaaaaa', kind: 'transcript', participant_label: 'P', yours: true, text: 'Synthetic turn 1', label: 'machine transcription (synthetic)', removed: null, your_consent: 'not given', expiry: { policy: "not decided: the Owner's" } }] }) } as unknown as Response;
      return { ok: true, status: 200, statusText: '', json: async () => ({ open: false, joined: 0, mesh_cap: 6, relay: RELAY, screen_share: 'screen share and the whiteboard are not built yet', host_candidates_only: true, init }) } as unknown as Response;
    }));
    render(<LiveMeeting vsbId="vsb-a" meetingId="mt-aaaaaaaaaaaa" />);
    await waitFor(() => expect(screen.getByTestId('live-relay').textContent).toBe(RELAY));
    expect(screen.getByText(/kept: not decided: the Owner's/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Record this meeting' }));
    await waitFor(() => expect(screen.getByRole('status').textContent).toContain('held: no recording policy is approved'));
  });
});
