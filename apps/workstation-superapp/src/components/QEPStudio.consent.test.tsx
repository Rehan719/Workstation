// W1729 (merged round M14: W1729, W1746, W1772) — the studio's opt-in, the player's sentence and what is kept, rendered
// against the routes' own answers (QEPStudio.consent.fixture.json, captured on the built tree by
// w1729_capture_consent.py with sign-in on for one made-up account; the Quran cache planted with made-up placeholders
// and the recitation publisher stood in, so no Quran text, surah name or real address is kept). Every line is the
// answer's own words. Kept in its own file so W1073's nine cases stay as test_w1073 counts them.
// Capture (W1769): QEPStudio.consent.fixture.json - captured again by g168_capture.py; how it was first captured: W1729
// (merged round M14): QEPStudio.consent.fixture.json captured from the app's own routes on the built tree, as W1073
// and W1723 captured the studio's (usage: w1729_capture_consent.py TREE OUT). Its script (w1729_capture_consent.py)
// is not kept in the tree: it imports the Quran content provider's module, which only the religious-domain API may
// import (test_w1724's census of its uses).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './QEPStudio.consent.fixture.json';
import { QEPStudio } from './QEPStudio';

const practice = vi.fn();
vi.mock('./HifzPractice', () => ({ HifzPractice: (p: { keepsFacts?: boolean }) => { practice(p.keepsFacts); return <p>memorisation practice stand-in</p>; } }));

type Answer = { status: number; body: unknown };
const TIMED = { verse_key: '1:2', from_ms: 1000, to_ms: 6000, words: [1, 2, 3, 4, 5].map(i => ({ word: i, from_ms: 1000 * i, to_ms: 1000 * (i + 1) })) };
const UID = captured.uid;

function serve(optedIn: boolean) {
  const fixed: Record<string, Answer> = {
    '/api/v1/auth/me': captured.me,
    '/api/v1/qep/suwar': captured.suwar,
    '/api/v1/qep/status': captured.status,
    '/api/v1/qep/translation/status': captured.translation_status,
    '/api/v1/qep/consent': optedIn ? { status: 200, body: { needed: true, ...(captured.opted_in.body as object) } } : captured.consent_before,
    '/api/v1/qep/consent/opt-in': captured.opted_in,
    [`/api/v1/qep/hifz/progress/${UID}`]: captured.progress,
    [`/api/v1/qep/gamification/${UID}`]: captured.gamification,
    '/api/v1/qep/ayah/1/2': captured.ayah_1_2,
    '/api/v1/qep/recitation/reciters': captured.reciters,
    //  the captured answer carries no timings (no tracked file holds a publisher's saved shape): made-up ones for 1:2
    //  W1774 (M24) - the player asks for the verse it plays, so the server can check the timings against its text
    '/api/v1/qep/recitation/audio/1?reciter_id=7&verse=2': { status: 200, body: { ...captured.audio.body, verses: [TIMED] } },
  };
  const sent: { url: string; body?: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const a = fixed[url] ?? { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}

describe('QEPStudio: consent first, the player says so first (W1729, W1746, W1772)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    practice.mockClear();
  });

  it('shows the opt-in wording and its state, and opts in with the fingerprint shown', async () => {
    const sent = serve(false);
    render(<QEPStudio />);
    const before = captured.consent_before.body;
    await waitFor(() => expect(screen.getByTestId('qep-consent-wording').textContent).toBe(before.wording));
    expect(screen.getByTestId('qep-consent-state').textContent).toBe(`${before.wording_basis} · ${before.opted_in_basis}`);
    expect(screen.queryByTestId('qep-consent-withdraw')).toBeNull();
    expect(practice).toHaveBeenLastCalledWith(false);
    // W1976 (F06) - with sign-in on, the learner's own record is offered to keep or to remove (W852)
    await waitFor(() => expect(screen.getByTestId('hifz-export').textContent).toBe('download my record'));
    expect(screen.getByTestId('hifz-delete').textContent).toBe('delete my record');
    fireEvent.click(screen.getByTestId('qep-consent-opt-in'));
    await waitFor(() => expect(screen.getByTestId('qep-consent-message').textContent).toBe(captured.opted_in.body.opted_in_basis));
    expect(sent.find(x => x.url === '/api/v1/qep/consent/opt-in')!.body).toEqual(captured.opt_in_ask);
    await waitFor(() => expect(screen.getByTestId('qep-consent-withdraw')).toBeTruthy());
    await waitFor(() => expect(practice).toHaveBeenLastCalledWith(true));
  });

  it('says what pressing play loads before play, beside a player that loads nothing until then', async () => {
    serve(true);
    const { container } = render(<QEPStudio />);
    await waitFor(() => expect(screen.getByRole('button', { name: '1:2' })).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: '1:2' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Listen to a reference recitation' })).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: 'Listen to a reference recitation' }));
    await waitFor(() => expect(screen.getByTestId('listen-play-notice').textContent).toBe(captured.audio.body.play_notice));
    const audio = container.querySelector('audio') as HTMLAudioElement;
    expect(audio.getAttribute('preload')).toBe('none');
    expect(audio.paused).toBe(true);
    const notice = screen.getByTestId('listen-play-notice');
    expect(notice.compareDocumentPosition(audio) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('G168 a record that could not be downloaded says so beside its button', async () => {
    serve(true);
    render(<QEPStudio />);
    fireEvent.click(await screen.findByTestId('hifz-export'));
    await waitFor(() => expect(screen.getByTestId('hifz-record-message').textContent).toContain(`not served here: /api/v1/qep/learner/${UID}/export`));
  });
});
