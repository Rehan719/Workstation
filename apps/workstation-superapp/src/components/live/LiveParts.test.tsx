// G52 (W1917, P6.8 clause 2; FU-2718) - the whiteboard and the screen share, said in the server's words; the meeting
// page renders both (no second implementation).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { LiveMeeting } from '../org/LiveMeeting';
import { ScreenShare } from './ScreenShare';
import { Whiteboard } from './Whiteboard';

const BOARD_SAID = 'This whiteboard is drawn and read by the people in this room only; it is not recorded, not sent to a model, and it ends when the room closes.';
const SCREEN_SAID = "Your screen goes browser to browser to the people in this room only, on the platform's own network (host candidates only); it is never recorded, never sent to a server and never read by a machine.";
const NOTE_LABEL = "typed by a learner; not verified: the typist's own words, never Qur'an text";
const ONE = 'Someone in this room is sharing their screen now: one share at a time. Nothing was started.';
const ok = (body: unknown) => ({ ok: true, status: 200, statusText: '', json: async () => body }) as unknown as Response;
const no = (status: number, detail: string) => ({ ok: false, status, statusText: '', json: async () => ({ detail }) }) as unknown as Response;

describe('the live core parts (W1917, FU-2718)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W1917 the whiteboard draws the server\'s items and says what it is', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ok({ page: 1, seq: 2, said: BOARD_SAID, items: [{ seq: 1, kind: 'text', text: 'Made-up note', at: [0.1, 0.1], colour: 'ink', label: NOTE_LABEL }] })));
    render(<Whiteboard base="/api/v1/qep/teaching/ts-aaaaaaaaaaaa/live" leads />);
    await waitFor(() => expect(screen.getByTestId('whiteboard-said').textContent).toBe(BOARD_SAID));
    // G52 review 2 (FU-2897): each note is listed with the server's label (by role, not verified), never as Qur'an text
    expect(screen.getByTestId('whiteboard-note').textContent).toBe(`Made-up note · ${NOTE_LABEL}`);
    expect(screen.getByRole('button', { name: 'New page' })).toBeTruthy();
  });

  it('W1917 the screen share says the server\'s refusal: one share at a time', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => (url.endsWith('/screen/start')
      ? no(409, ONE) : ok({ sharing: null, yours: false, said: SCREEN_SAID, relay: 'none' }))));
    render(<ScreenShare base="/api/v1/qep/teaching/ts-aaaaaaaaaaaa/live" />);
    await waitFor(() => expect(screen.getByTestId('screen-said').textContent).toBe(SCREEN_SAID));
    fireEvent.click(screen.getByRole('button', { name: 'Share my screen' }));
    await waitFor(() => expect(screen.getByRole('status').textContent).toContain('one share at a time'));
  });

  it('FU-2718 the meeting page renders the same screen share and whiteboard once joined', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (url.endsWith('/live/join')) return ok({ peer_id: 'pe-aaaaaaaaaaaa', peers: [], mesh_cap: 6, relay: 'none', ice_servers: [] });
      if (url.endsWith('/records')) return ok({ items: [] });
      if (url.includes('/live/board')) return ok({ page: 1, seq: 0, said: BOARD_SAID, items: [] });
      if (url.includes('/live/screen')) return ok({ sharing: null, yours: false, said: SCREEN_SAID, relay: 'none' });
      return ok({ open: true, joined: 1, mesh_cap: 6, relay: 'none', screen_share: 'screen share and the whiteboard', host_candidates_only: true });
    }));
    render(<LiveMeeting vsbId="vsb-a" meetingId="mt-aaaaaaaaaaaa" />);
    await waitFor(() => expect(screen.getByRole('button', { name: 'Join with audio' })).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: 'Join with audio' }));
    await waitFor(() => expect(screen.getByTestId('whiteboard-said').textContent).toBe(BOARD_SAID));
    await waitFor(() => expect(screen.getByTestId('screen-said').textContent).toBe(SCREEN_SAID));
  });
});
