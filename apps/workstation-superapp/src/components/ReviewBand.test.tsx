// W1950 (P6.20) - the review band, rendered against the answers GET /api/v1/auth/me gives (agentic_core/auth/core.py,
// review_said): an adult review account with a guardian's notice, a made-up child's account in child mode, and an
// account that is not a review account (nothing drawn), and sign-in off (nothing drawn). Every name is made up.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ReviewBand } from './ReviewBand';

const BAND = 'Review access: not released to the public';

function answer(body: any, status = 200) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status })));
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('W1950 the review band', () => {
  it('draws the band and the guardian notice for an adult review account', async () => {
    answer({ username: 'w1950-adult', role: 'user', review_account: { kind: 'owner-review', mode: 'adult', band: BAND,
      said: "An adult learner's review account: every feature built and held from the public is on for it.",
      guardian_notices: [{ child: 'w1950-child', said: 'A child account, Made-up Child One (a made-up child, age band 8-10), was made with this account as its guardian on 2026-11-29; the guardian\'s consent is recorded.' }] } });
    render(<ReviewBand />);
    await waitFor(() => expect(screen.getByTestId('review-band-text').textContent).toBe(BAND));
    expect(screen.getByTestId('review-band-said').textContent).toContain("adult learner's review account");
    expect(screen.getAllByTestId('guardian-notice').map(n => n.textContent)[0]).toContain('Made-up Child One');
    expect(screen.queryByTestId('review-band-child-view')).toBeNull();
  });

  it('draws child mode for the made-up child, with no guardian notice', async () => {
    answer({ username: 'w1950-child', role: 'user', review_account: { kind: 'owner-review', mode: 'child', band: BAND,
      said: "Child mode: a made-up child's review account (Made-up Child One, age band 8-10).",
      child_view: "Child mode: this account sees the child's own screens in place of the adult app (W1958)." } });
    render(<ReviewBand />);
    await waitFor(() => expect(screen.getByTestId('review-band-said').textContent).toContain('Child mode'));
    expect(screen.queryByTestId('guardian-notice')).toBeNull();
    //  review 2, moved by W1958 (2026-11-29): the band says plainly what the child's view is, now built
    expect(screen.getByTestId('review-band-child-view').textContent).toContain("child's own screens");
  });

  it('draws nothing for an account that is not a review account, or with sign-in off', async () => {
    const f = vi.fn(async () => new Response(JSON.stringify({ username: 'w1950-other', role: 'user' }), { status: 200 }));
    vi.stubGlobal('fetch', f);
    const { unmount } = render(<ReviewBand />);
    await waitFor(() => expect(f).toHaveBeenCalled());
    expect(screen.queryByTestId('review-band')).toBeNull();
    unmount();
    answer({ auth_enabled: false, message: 'Single-user mode' });
    render(<ReviewBand />);
    await new Promise(r => setTimeout(r, 0));
    expect(screen.queryByTestId('review-band')).toBeNull();
  });
});
