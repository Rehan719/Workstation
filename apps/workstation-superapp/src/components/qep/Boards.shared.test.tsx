// G70 (FU-2935; P6.7 clause 1) - the posts shared with the person, listed on the boards page against the route's answer in
// its shape (agentic_core/religious_domain/community/boards.py shares_mine: each share's id, who shared it, when, and the
// post as shown on its board). None shared says so; a refusal is said in the server's words.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { SharedWithMe } from './Boards';

const POST = { id: 'bp-0000000000000070', kind: 'post', title: 'A made-up shared post', text: 'made-up shared words',
  passages: [], author: 'g70-made-up', author_role: 'a learner', yours: false,
  label: 'typed by a learner; not verified', on: '2026-12-20', taken_down: false, reactions: { thanks: 0 }, mine: [],
  report: { kind: 'board_post', ref: 'bp-0000000000000070' }, helpful: null, helpful_said: null };

function serve(status: number, body: unknown) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = url === '/api/v1/qep/community/shares/mine' ? { status, body } : { status: 404, body: { detail: 'none' } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body } as unknown as Response;
  }));
}

describe('SharedWithMe (G70, FU-2935)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('lists each post shared with the person, who shared it and when', async () => {
    serve(200, { shares: [{ id: 'sh-1', by: 'g70-sharer', on: '2026-12-20', post: POST }], basis: 'G70 stand-in basis.' });
    render(<SharedWithMe reactions={['thanks']} say={() => undefined} />);
    await waitFor(() => expect(screen.getByText('made-up shared words')).toBeTruthy());
    expect(screen.getByText('Shared by g70-sharer · 2026-12-20')).toBeTruthy();
    expect(screen.getByText('A made-up shared post')).toBeTruthy();
    expect(screen.getByText('G70 stand-in basis.')).toBeTruthy();
  });

  it('says when none is shared', async () => {
    serve(200, { shares: [], basis: '' });
    render(<SharedWithMe reactions={[]} say={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('boards-shared-none').textContent).toBe('No post has been shared with you.'));
  });

  it("says a refusal in the server's words", async () => {
    serve(423, { detail: 'G70 stand-in: boards are held.' });
    render(<SharedWithMe reactions={[]} say={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('boards-shared-unread').textContent).toContain('G70 stand-in: boards are held.'));
  });
});
