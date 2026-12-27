// W1773 (merged round M24: W1773, W1774) — the hidden-verse card's reference player and the lessons about the verse
// being practised, rendered against the routes' own answers (HifzPractice.listen.fixture.json: placeholder words for
// the verse, the recitation publisher stood in by made-up answers in its shape, so no Quran text, reciter or real
// address is kept). The card offers the same player as the review card; listening reveals nothing; beside the player
// are the reciter's name and the riwayah as the publisher states it, or "not declared"; timings the server found are
// for a different text say so; the speed control is offered for a human reciter's recording only; and the lessons
// about this verse are read by its passage id and said in the server's words. Every line is the answer's own.
// Capture (W1769): HifzPractice.listen.fixture.json - captured again by g168_capture.py; how it was first captured: W1773
// (merged round M24): HifzPractice.listen.fixture.json captured from the app's own routes on the built tree, as W1723
// and W1729 captured the practice's and the player's (usage: w1773_capture_listen.py TREE OUT). Its script
// (w1773_capture_listen.py) is not kept in the tree: it stands in for the Quran content provider's module, which only
// the religious-domain API may import (test_w1724's census of its uses).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './HifzPractice.listen.fixture.json';
import { HifzPractice } from './HifzPractice';

type Answer = { status: number; body: unknown };
const PID = captured.hidden_1_1.body.passage_id;
const AUDIO = '/api/v1/qep/recitation/audio/1?reciter_id=7&verse=1';
const LESSONS = `/api/v1/qep/lessons?passage=${encodeURIComponent(PID)}`;
//  the captured answers carry no timings (no tracked file holds a publisher's saved shape): made-up ones for 1:1, six
//  word positions, as the placeholder verse has six words
const TIMED = { verse_key: '1:1', from_ms: 1000, to_ms: 7000, words: [1, 2, 3, 4, 5, 6].map(i => ({ word: i, from_ms: 1000 * i, to_ms: 1000 * (i + 1) })) };
const timed = (a: { status: number; body: object }) => ({ status: a.status, body: { ...a.body, verses: [TIMED] } });

function serve(audio: Answer) {
  const fixed: Record<string, Answer> = {
    '/api/v1/qep/hifz/practice/1/1': captured.hidden_1_1,
    '/api/v1/qep/recitation/reciters': captured.reciters,
    [AUDIO]: timed(audio as { status: number; body: object }),
    [LESSONS]: captured.lessons_1_1,
  };
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    const a = fixed[url] ?? { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return asked;
}

const begin = async () => {
  render(<HifzPractice uid="w1773-made-up-learner" />);
  fireEvent.click(screen.getByRole('button', { name: 'Begin' }));
  await waitFor(() => expect(screen.getByTestId('hifz-hidden')).toBeTruthy());
};
const listen = () => fireEvent.click(screen.getByRole('button', { name: 'Listen to a reference recitation' }));

describe('HifzPractice: the reference player on the hidden-verse card, and the lessons about this verse (W1773, W1774)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('offers the player on the hidden card, names the reciter, says the riwayah is not declared, and reveals nothing', async () => {
    const asked = serve(captured.audio_1_1_matched);
    await begin();
    const hiddenBefore = screen.getByTestId('hifz-hidden-text').textContent;
    listen();
    const name = captured.reciters.body.reciters[0].name;
    await waitFor(() => expect(screen.getByTestId('listen-reciter').textContent).toBe(`Recited by ${name} · riwayah not declared by the publisher`));
    expect(screen.getByTestId('listen-basis').textContent).toContain(`${name} · ${captured.audio_1_1_matched.body.credit}`);
    expect(screen.getByTestId('listen-play-notice').textContent).toBe(captured.audio_1_1_matched.body.play_notice);
    //  the recitation plays on (a made-up position inside the verse, the timings matching): still nothing is revealed
    const audio = document.querySelector('audio') as HTMLAudioElement;
    Object.defineProperty(audio, 'currentTime', { configurable: true, get: () => 2.5, set: () => undefined });
    fireEvent.timeUpdate(audio);
    await new Promise(r => setTimeout(r, 0));
    expect(screen.getByTestId('hifz-hidden-text').textContent).toBe(hiddenBefore);
    expect(document.querySelector('[data-testid="listen-word-lit"]')).toBeNull();
    //  review 1 (2026-11-29) - the whole DOM, every attribute with it (the audio's src, titles, aria labels), holds none
    //  of the hidden words: the card never had them, and the player brings none
    const shownNow = captured.hidden_1_1.body.shown.split(/\s+/);
    const hiddenWords = captured.reveal_1_1.body.text.split(/\s+/).filter((w: string) => !shownNow.includes(w));
    expect(hiddenWords.length).toBe(captured.hidden_1_1.body.hidden_words);
    const page = document.documentElement.outerHTML;
    for (const w of hiddenWords) expect(page).not.toContain(w);
    expect(audio.getAttribute('aria-label')).toBe(`Reference recitation of 1:1 by ${name}`);
    expect(screen.getByRole('button', { name: 'Show the whole verse' })).toBeTruthy();
    expect(screen.getByRole('combobox', { name: 'Playback speed' })).toBeTruthy();
    expect(asked).toContain(AUDIO);
  });

  it('says the server\'s sentence when the publisher\'s timings are for a different text', async () => {
    serve(captured.audio_1_1_differ);
    await begin();
    listen();
    const said = captured.audio_1_1_differ.body.timings_text.said;
    await waitFor(() => expect(screen.getByTestId('listen-timings-differ').textContent).toBe(said));
    expect(said).toMatch(/^timings for a different text/);
  });

  it('offers no speed control for an answer whose audio is not a human reciter\'s recording', async () => {
    //  a made-up variant of the captured answer: every answer the route gives says its audio is a human recording
    serve({ status: 200, body: { ...captured.audio_1_1_matched.body, human_recitation: false } });
    await begin();
    listen();
    await waitFor(() => expect(screen.getByTestId('listen-reciter')).toBeTruthy());
    expect(screen.queryByRole('combobox', { name: 'Playback speed' })).toBeNull();
    expect(screen.queryByTestId('listen-speed')).toBeNull();
  });

  it('links the verse being practised to its lessons by passage id and says the server\'s sentence', async () => {
    const asked = serve(captured.audio_1_1_matched);
    await begin();
    fireEvent.click(screen.getByRole('button', { name: 'Lessons about this verse' }));
    await waitFor(() => expect(screen.getByTestId('hifz-lessons-said').textContent).toBe(captured.lessons_1_1.body.said));
    expect(screen.getByTestId('hifz-lessons-basis').textContent).toBe(captured.lessons_1_1.body.basis);
    expect(screen.queryAllByTestId('hifz-lesson')).toHaveLength(0);
    expect(asked).toContain(LESSONS);
  });

  it('G168 a lesson a scholar approved is listed with its version and who approved it', async () => {
    serve(captured.audio_1_1_matched);
    const under = globalThis.fetch;
    //  the capture's store holds no approved lesson: one made-up lesson in the shape the route lists
    vi.stubGlobal('fetch', vi.fn(async (url: string) => (url === LESSONS
      ? { ok: true, status: 200, json: async () => ({ ...captured.lessons_1_1.body, lessons: [{ lesson_id: 'made-up', objective: 'made-up objective',
        activity: 'made-up activity', tradition: 'made-up tradition', version: 2, decision: { scholar_id: 'made-up scholar' } }] }) }
      : under(url)) as unknown as Response));
    await begin();
    fireEvent.click(screen.getByRole('button', { name: 'Lessons about this verse' }));
    await waitFor(() => expect(screen.getByTestId('hifz-lesson').textContent).toContain(
      'made-up objective · made-up activity · made-up tradition · version 2, approved by made-up scholar'));
  });
});
