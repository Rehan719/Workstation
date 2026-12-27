// W1774 (merged round M24: W1773, W1774) — the review card's words light only when the server found the publisher's
// timings are for the text shown, word for word, never by their count. Rendered against the routes' own answers:
// the studio's from QEPStudio.consent.fixture.json, the player's from HifzPractice.listen.fixture.json, each player
// answer moved to the due verse 1:2 and its timings made five word positions, as many as the placeholder text shown
// has (made-up variants: the captured answers carry no timings, as no tracked file holds a publisher's saved shape). Kept in its own file so W1073's nine cases
// stay as test_w1073 counts them.
// Capture (W1769): QEPStudio.consent.fixture.json - captured again by g168_capture.py; how it was first captured: W1729
// (merged round M14): QEPStudio.consent.fixture.json captured from the app's own routes on the built tree, as W1073
// and W1723 captured the studio's (usage: w1729_capture_consent.py TREE OUT). Its script (w1729_capture_consent.py)
// is not kept in the tree: it imports the Quran content provider's module, which only the religious-domain API may
// import (test_w1724's census of its uses).
// Capture (W1769): HifzPractice.listen.fixture.json - captured again by g168_capture.py; how it was first captured: W1773
// (merged round M24): HifzPractice.listen.fixture.json captured from the app's own routes on the built tree, as W1723
// and W1729 captured the practice's and the player's (usage: w1773_capture_listen.py TREE OUT). Its script
// (w1773_capture_listen.py) is not kept in the tree: it stands in for the Quran content provider's module, which only
// the religious-domain API may import (test_w1724's census of its uses).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import studio from './QEPStudio.consent.fixture.json';
import player from './HifzPractice.listen.fixture.json';
import { QEPStudio } from './QEPStudio';

vi.mock('./HifzPractice', () => ({ HifzPractice: () => <p>memorisation practice stand-in</p> }));

type Answer = { status: number; body: unknown };
const UID = studio.uid;
const TIMED = { verse_key: '1:2', from_ms: 1000, to_ms: 6000, words: [1, 2, 3, 4, 5].map(i => ({ word: i, from_ms: 1000 * i, to_ms: 1000 * (i + 1) })) };
const at12 = (a: typeof player.audio_1_1_matched) => ({ status: 200, body: { ...a.body, verses: [TIMED], timings_text: { ...a.body.timings_text, verse_key: '1:2' } } });

function serve(audio: Answer) {
  const fixed: Record<string, Answer> = {
    '/api/v1/auth/me': studio.me,
    '/api/v1/qep/suwar': studio.suwar,
    '/api/v1/qep/status': studio.status,
    '/api/v1/qep/translation/status': studio.translation_status,
    '/api/v1/qep/consent': { status: 200, body: { needed: true, ...(studio.opted_in.body as object) } },
    [`/api/v1/qep/hifz/progress/${UID}`]: studio.progress,
    [`/api/v1/qep/gamification/${UID}`]: studio.gamification,
    '/api/v1/qep/ayah/1/2': studio.ayah_1_2,
    '/api/v1/qep/recitation/reciters': player.reciters,
    '/api/v1/qep/recitation/audio/1?reciter_id=7&verse=2': audio,
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const a = fixed[url] ?? { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
}

const play = async (audio: Answer) => {
  serve(audio);
  const { container } = render(<QEPStudio />);
  await waitFor(() => expect(screen.getByRole('button', { name: '1:2' })).toBeTruthy());
  fireEvent.click(screen.getByRole('button', { name: '1:2' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Listen to a reference recitation' })).toBeTruthy());
  fireEvent.click(screen.getByRole('button', { name: 'Listen to a reference recitation' }));
  await waitFor(() => expect(container.querySelector('audio')).toBeTruthy());
  const audioEl = container.querySelector('audio') as HTMLAudioElement;
  Object.defineProperty(audioEl, 'currentTime', { configurable: true, get: () => 2.5, set: () => undefined });
  fireEvent.timeUpdate(audioEl);
};

describe('QEPStudio: the words light only for timings of the text shown (W1774)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('lights the word being recited when the server found the timings are for this text', async () => {
    await play(at12(player.audio_1_1_matched));
    //  the lit word's id is one the page builds (data-testid={litWord === i ? ... }), so it is read by its attribute
    await waitFor(() => expect(document.querySelector('[data-testid="listen-word-lit"]')?.textContent).toBe('words1 '));
    expect(screen.queryByTestId('listen-timings-differ')).toBeNull();
  });

  it('lights nothing, and says why, when the timings are for a different text of the same word count', async () => {
    await play(at12(player.audio_1_1_differ));
    await waitFor(() => expect(screen.getByTestId('listen-timings-differ').textContent).toBe(player.audio_1_1_differ.body.timings_text.said));
    expect(document.querySelector('[data-testid="listen-word-lit"]')).toBeNull();
  });
});
