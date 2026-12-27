// FU-9752, FU-9755 - what the shell reads for the tick box and for the reasons follows who is signed in.
import { act, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';

import { setSendState, useSendState } from '../../lib/sendOutside';
import { SendOutsideSync } from './SendOutsideSync';

const Now: React.FC = () => { const s = useSendState(); return <p data-testid="now">{`${s.on === true}/${s.possible}`}</p>; };
afterEach(() => { vi.unstubAllGlobals(); setSendState(null); });

it('reads the switch for a signed-in person, holds it with no send possible, and forgets it at a sign-out', async () => {
  let me = 200;
  let asked = 0;
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url === '/api/v1/auth/me') return new Response(JSON.stringify({ username: 'made-up', role: 'user' }), { status: me });
    if (url === '/api/v1/send-outside') asked += 1;
    return new Response(JSON.stringify({ possible: false, on: true, doors: [] }));
  }));
  render(<MemoryRouter><SendOutsideSync /><Now /></MemoryRouter>);
  await waitFor(() => expect(screen.getByTestId('now').textContent).toBe('true/false'));
  expect(asked).toBe(1);
  me = 401;
  await act(async () => { window.dispatchEvent(new Event('ws:identity')); });
  await waitFor(() => expect(screen.getByTestId('now').textContent).toBe('false/false'));
  expect(asked).toBe(1);
});
