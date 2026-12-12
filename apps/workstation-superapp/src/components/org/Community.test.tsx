// W2210 (merged round G28; P9.10 clause 1) - the communities panel: each community shows its title and whether you
// joined, nothing else; joining and leaving are your own act; nobody is added by another.
import { fireEvent, render, screen } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Community } from './Community';

describe('the communities panel (W2210)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W2210 shows title and joined only, and joins by the person\'s own act', async () => {
    const calls: string[] = [];
    let joined = false;
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      calls.push(`${init?.method ?? 'GET'} ${url}`);
      if (init?.method === 'POST' && url.endsWith('/join')) joined = true;
      const body = init?.method === 'POST' ? { said: 'You joined this community by your own act.' }
        : { communities: [{ channel_id: 'ch-aaaaaaaaaaaa', title: 'Made-up bakers', joined }], who: 'Only those who joined read it.' };
      return { ok: true, status: 200, statusText: '', json: async () => body } as unknown as Response;
    }));
    render(<Community vsbId="vsb-a" />);
    expect(await screen.findByText(/Made-up bakers/)).toBeTruthy();
    expect(screen.getByText(/not joined/)).toBeTruthy();
    expect(screen.queryByText(/members?:/i)).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Join' }));
    expect(await screen.findByText(/You joined this community by your own act/)).toBeTruthy();
    expect(calls).toContain('POST /api/v1/org/vsb-a/communities/ch-aaaaaaaaaaaa/join');
    expect(await screen.findByRole('button', { name: 'Leave' })).toBeTruthy();
  });

  it('W2210 says a refusal as the server says it', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, statusText: 'Not Found',
      json: async () => ({ detail: 'Nothing of that id is open to you for this, so nothing was read or changed.' }) }) as unknown as Response));
    render(<Community vsbId="vsb-b" />);
    expect(await screen.findByRole('alert')).toBeTruthy();
  });
});
