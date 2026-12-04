// F02 (W1971; M29's microphone ruling, the row W1775 found) - dictation never takes Arabic by voice. The browser's
// speech recognition is a stand-in here (no microphone, no network): a transcript holding Arabic script, as the voice
// reads it (folded with NFKC, its invisible and bidi characters left out), is never entered and the button says so; a
// transcript with none is entered as before; while the dictation language is Arabic, or another written in Arabic
// script (review 2: Urdu, offered in Settings, among them), the button does not listen at all.
// Test Arabic is made-up abjad letters built from char codes (never a verse, never typed).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { DictateButton, NO_ARABIC_BY_VOICE, NOT_FOR_ARABIC, arabicDictation, heardArabic } from './DictateButton';

const AR = (n: number) => String.fromCharCode(0x0628 + (n % 4), 0x062A, 0x062B);   // made-up abjad letters
const made: any[] = [];

class StandIn {
  lang = ''; continuous = true; interimResults = true;
  onresult: ((e: any) => void) | null = null; onend: (() => void) | null = null; onerror: ((e: any) => void) | null = null;
  started = false;
  constructor() { made.push(this); }
  start() { this.started = true; }
  stop() { this.onend?.(); }
  abort() { this.onend?.(); }
}

function hear(text: string) {
  const rec = made[made.length - 1];
  rec.onresult?.({ results: [[{ transcript: text }]] });
  rec.onend?.();
}

describe('DictateButton: Arabic is never taken by voice (F02, W1971)', () => {
  afterEach(() => {
    made.length = 0;
    vi.unstubAllGlobals();
  });

  it('enters a transcript with no Arabic, as before', async () => {
    vi.stubGlobal('SpeechRecognition', StandIn);
    const got = vi.fn();
    render(<DictateButton onTranscript={got} lang="en-GB" />);
    fireEvent.click(screen.getByRole('button', { name: 'Dictate by voice' }));
    expect(made).toHaveLength(1);
    expect(made[0].lang).toBe('en-GB');
    hear('a made-up question about patience');
    expect(got).toHaveBeenCalledWith('a made-up question about patience');
    expect(screen.queryByTestId('dictate-said')).toBeNull();
  });

  it('never enters a transcript holding Arabic script, however it is written, and says so', async () => {
    vi.stubGlobal('SpeechRecognition', StandIn);
    const got = vi.fn();
    render(<DictateButton onTranscript={got} lang="en-GB" />);
    const heard = [
      `a made-up question ${AR(1)}`,                                       // Arabic letters
      `${AR(2)}`,                                                           // Arabic only
      `a ${String.fromCharCode(0xFE8F, 0xFE91)} b`,                         // presentation forms (folded by NFKC)
      `a ${String.fromCodePoint(0x1EE01, 0x1EE02)} b`,                     // mathematical Arabic letters (folded)
      `a ${String.fromCharCode(0x0628, 0x200F, 0x062A)} b`,                 // a bidi mark inside the Arabic
      `a ${String.fromCharCode(0x0889)} b`,                                 // Arabic Extended-B (the voice's ranges)
      //  review 1: digits, and the Arabic signs that show although Unicode files them as format characters
      `question ${String.fromCharCode(0x0663, 0x0664)}`,                     // Arabic-Indic digits
      `question ${String.fromCharCode(0x06F3)}`,                             // Extended Arabic-Indic digits
      `a ${String.fromCharCode(0x06DD)}12 b`,                               // the end-of-ayah sign over plain digits
      `a ${String.fromCharCode(0x08E2)} b`,                                 // the disputed end-of-ayah sign
      `a ${String.fromCharCode(0x0600)}5 b`,                                // the Arabic number sign
      `a ${String.fromCharCode(0x0890)} b`,                                 // Extended-B's pound mark above
      `a ${String.fromCharCode(0x061C)} b`,                                 // the Arabic letter mark (review 1)
    ];
    for (const text of heard) {
      fireEvent.click(screen.getByRole('button', { name: 'Dictate by voice' }));
      hear(text);
      await waitFor(() => expect(screen.getByTestId('dictate-said').textContent).toBe(NO_ARABIC_BY_VOICE));
      expect(heardArabic(text)).toBe(true);
    }
    expect(got).not.toHaveBeenCalled();
  });

  it('reads the text with its invisible characters left out: a byte-order mark alone is not Arabic', async () => {
    vi.stubGlobal('SpeechRecognition', StandIn);
    const got = vi.fn();
    render(<DictateButton onTranscript={got} lang="en-GB" />);
    fireEvent.click(screen.getByRole('button', { name: 'Dictate by voice' }));
    const text = `a made-up${String.fromCharCode(0xFEFF)} question`;
    expect(heardArabic(text)).toBe(false);
    expect(heardArabic(`a made-up${String.fromCharCode(0x200F, 0x200B)} question`)).toBe(false);   // review 1: bidi, zero-width
    hear(text);
    expect(got).toHaveBeenCalledWith(text);
  });

  it('does not listen at all while the dictation language is Arabic, and says why', () => {
    vi.stubGlobal('SpeechRecognition', StandIn);
    render(<DictateButton onTranscript={vi.fn()} lang="ar-SA" />);
    expect(screen.queryByRole('button', { name: 'Dictate by voice' })).toBeNull();
    expect(screen.getByTestId('dictate-not-for-arabic').textContent).toBe(NOT_FOR_ARABIC);
    expect(made).toHaveLength(0);
  });

  //  review 2: Urdu is offered beside Arabic in Settings; every transcript in it is Arabic script and would be refused
  //  after the voice had gone to the browser's speech service - so no language written in Arabic script is listened to
  it('does not listen while the dictation language is written in Arabic script (Urdu, Persian and the rest)', () => {
    vi.stubGlobal('SpeechRecognition', StandIn);
    for (const lang of ['ur-PK', 'fa-IR', 'ps-AF', 'sd', 'ckb-IQ', 'pa-Arab', 'az-IR', 'und-Arab', 'ar_SA', 'AR', 'arz-EG', 'ar-Latn']) {
      expect(arabicDictation(lang)).toBe(true);
    }
    for (const lang of ['en-GB', 'en-US', 'hi-IN', 'pa-IN', 'ms-MY', 'tr-TR', 'fr-FR', 'id-ID', 'arn', 'az', '']) {
      expect(arabicDictation(lang)).toBe(false);
    }
    render(<DictateButton onTranscript={vi.fn()} lang="ur-PK" />);
    expect(screen.queryByRole('button', { name: 'Dictate by voice' })).toBeNull();
    expect(screen.getByTestId('dictate-not-for-arabic').textContent).toBe(NOT_FOR_ARABIC);
    expect(made).toHaveLength(0);
  });
});
