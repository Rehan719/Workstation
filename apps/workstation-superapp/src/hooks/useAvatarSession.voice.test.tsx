// W1826 (merged round M40: W1809, W1826; P5.17 clause 6) — the avatar never hands Arabic script to a synthesised voice.
// The avatar session's speakText (useAvatarSession) is driven with the browser's voice as a stand-in that keeps what it
// is handed, and then with no browser voice, so the avatar's external voice route is asked (a stand-in network that
// keeps what was posted). The Arabic is made-up abjad letters built from char codes (never a verse, never typed), once
// written as the mathematical Arabic symbols, which fold to the same letters. A text holding Arabic script is never
// handed to a voice: its other words are spoken, then the sentence that the Arabic is not read aloud by a synthesised
// voice and where the human recitation is. A text with no Arabic is spoken as it is. No route here holds a fixture.
import { act, render } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useAvatarSession } from './useAvatarSession';
import { NOT_VOICED, holdsArabicScript, voiceable } from '../lib/arabicVoice';

const WORD = String.fromCharCode(0x0627, 0x0628, 0x062C, 0x062F);              // made-up abjad letters
const FOLDED = String.fromCodePoint(0x1EE01, 0x1EE02);                          // mathematical symbols that fold to letters
const axiosRefusal = (status: number, data: unknown) =>
  Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });

let session: ReturnType<typeof useAvatarSession> | null = null;
function Probe() {
  session = useAvatarSession();
  return null;
}

const spoken: string[] = [];
const posted: unknown[] = [];
function standIns(withBrowserVoice: boolean) {
  spoken.length = 0;
  posted.length = 0;
  class Utterance { text: string; volume = 1; onend: null | (() => void) = null; onerror: null | (() => void) = null; constructor(t: string) { this.text = t; } }
  vi.stubGlobal('SpeechSynthesisUtterance', Utterance);
  vi.stubGlobal('speechSynthesis', withBrowserVoice ? { speak: (u: Utterance) => { spoken.push(u.text); }, cancel: () => undefined } : undefined);
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => { throw axiosRefusal(404, { detail: `not served here: ${url}` }); });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string, body?: unknown) => {
    if (url !== '/api/v1/avatar/speak') throw axiosRefusal(404, { detail: `not served here: ${url}` });
    posted.push(body);
    throw axiosRefusal(503, { detail: 'the stand-in plays no audio' });
  });
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served here: ${url}` }) }) as unknown as Response));
}

async function speak(text: string) {
  render(<MemoryRouter initialEntries={['/']}><Probe /></MemoryRouter>);
  await act(async () => { await session!.speakText(text); });
}

describe('useAvatarSession: no Arabic script reaches a synthesised voice (W1826)', () => {
  beforeEach(() => { session = null; });
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('speaks a text with no Arabic as it is', async () => {
    standIns(true);
    await speak('Practise the first verse again tomorrow.');
    expect(spoken).toEqual(['Practise the first verse again tomorrow.']);
  });

  it('hands the browser\'s voice no Arabic: the other words, then the sentence pointing to the human recitation', async () => {
    standIns(true);
    await speak(`Recite ${WORD} ${WORD} slowly, then ${FOLDED} once more.`);
    expect(spoken).toEqual([`Recite slowly, then once more. ${NOT_VOICED}`]);
    expect(spoken.some(holdsArabicScript)).toBe(false);
    expect(NOT_VOICED).toContain('"Listen to a reference recitation"');
  });

  it('says only the sentence when the text is all Arabic', async () => {
    standIns(true);
    await speak(`${WORD} ${WORD}`);
    expect(spoken).toEqual([NOT_VOICED]);
  });

  it('posts no Arabic to the avatar\'s voice route when the browser has no voice', async () => {
    standIns(false);
    await speak(`Recite ${WORD} slowly.`);
    expect(posted).toEqual([{ text: `Recite slowly. ${NOT_VOICED}` }]);
    expect(JSON.stringify(posted).split('').some(holdsArabicScript)).toBe(false);
  });

  it('folds before it reads, so no Arabic letter written another way passes', () => {
    expect(voiceable(FOLDED)).toEqual({ text: NOT_VOICED, withheld: true });
    expect(voiceable('no Arabic here')).toEqual({ text: 'no Arabic here', withheld: false });
  });

  //  review 2 (M40) - the voice reads every block of Arabic script: Extended-B (a letter and a Qur'anic annotation mark),
  //  and the astral blocks (Rumi numerals, Extended-C, a mathematical operator NFKC does not fold)
  it('withholds every block of Arabic script, Extended-B and the astral blocks among them', async () => {
    for (const cp of [0x0889, 0x0898, 0x10E60, 0x10EFD, 0x1EEF0]) {
      expect(voiceable(`a ${String.fromCodePoint(cp, cp)} b`)).toEqual({ text: `a b ${NOT_VOICED}`, withheld: true });
    }
    standIns(true);
    await speak(`Recite ${String.fromCodePoint(0x0889, 0x088A)} slowly.`);
    expect(spoken).toEqual([`Recite slowly. ${NOT_VOICED}`]);
  });
});
