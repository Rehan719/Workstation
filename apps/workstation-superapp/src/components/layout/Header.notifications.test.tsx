// W2205 (merged round R04; P9.5 clause 7) - THE BELL READS THE CENTRE. For a signed-in session the header asks
// GET /api/v1/notifications/count and the bell opens /notifications, its dot drawn only for a count above 0; with
// sign-in off (the demo's machine), or while the session is not known, nothing is asked and the bell stays the
// Transparency button W2200 left (no dot). A refusal of the count (the hold) leaves it so too. The real header is
// mounted; the session and the server's answers are stand-ins (no request leaves the test).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

let mode = 'authenticated';
vi.mock('../../lib/useIdentity', () => ({ useIdentity: () => ({ mode }) }));

import { Header } from './Header';
import type { UseAvatarSessionReturn } from '../../hooks/useAvatarSession';

const avatar = {
  messages: [], input: '', setInput: () => undefined, sending: false, sendMessage: () => undefined, sendError: null,
} as unknown as UseAvatarSessionReturn;
const Where: React.FC = () => <p>{`at ${useLocation().pathname}`}</p>;

function serve(status: number, body: any) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return asked;
}
const mount = () => render(<MemoryRouter initialEntries={['/']}><Header avatar={avatar} /><Where /></MemoryRouter>);

describe('the header bell reads the notification centre (W2205)', () => {
  afterEach(() => { vi.unstubAllGlobals(); mode = 'authenticated'; });

  it('W2205 shows the unread count and opens the notices', async () => {
    const asked = serve(200, { unread: 3 });
    mount();
    const bell = await screen.findByRole('button', { name: 'Notifications: 3 unread' });
    expect(screen.getByTestId('header-unread-dot')).toBeTruthy();
    expect(asked).toEqual(['/api/v1/notifications/count']);
    fireEvent.click(bell);
    expect(screen.getByText('at /notifications')).toBeTruthy();
  });

  it('W2205 draws no dot for a count of 0', async () => {
    serve(200, { unread: 0 });
    mount();
    await screen.findByRole('button', { name: 'Notifications: none unread' });
    expect(screen.queryByTestId('header-unread-dot')).toBeNull();
  });

  it('W2205 asks nothing with sign-in off, and the bell stays Transparency with no dot', async () => {
    mode = 'auth-off';
    const asked = serve(200, { unread: 5 });
    mount();
    await waitFor(() => expect(screen.getByRole('button', { name: 'Transparency' })).toBeTruthy());
    expect(asked).toEqual([]);
    expect(screen.queryByTestId('header-unread-dot')).toBeNull();
  });

  it("W2205 a refused count (the hold) leaves the Transparency bell, with no dot", async () => {
    const asked = serve(423, { detail: 'Held: the notification centre is built and held from the public.' });
    mount();
    await waitFor(() => expect(asked.length).toBe(1));
    expect(screen.getByRole('button', { name: 'Transparency' })).toBeTruthy();
    expect(screen.queryByTestId('header-unread-dot')).toBeNull();
  });
});
