// W1908 (P6.4 clause 2) - a segment and a loop of the reference recitation, in W1774's player, only where the
// publisher's register row permits playing a fetched recitation again. The server's answers are made up in their shape
// (placeholder words, a made-up reciter and address; no Quran text, reciter or real address is kept). Held: no control.
// Open with the row not permitting it: the controls are shown disabled with the server's sentence and the verse plays
// once. Open with a made-up permitting answer: a word range and a count of plays, from the page's own audio element
// only; nothing is written to browser storage.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { ReferencePlayer } from './ReferencePlayer';

const WORDS = ['w1', 'w2', 'w3', 'w4', 'w5', 'w6'];
const TIMED = { verse_key: '1:1', from_ms: 1000, to_ms: 7000, words: [1, 2, 3, 4, 5, 6].map(i => ({ word: i, from_ms: 1000 * i, to_ms: 1000 * (i + 1) })) };
const NEXT = { verse_key: '1:2', from_ms: 7000, to_ms: 9000, words: [] };
const AUDIO = {
  audio_url: 'https://audio.example.com/made-up/1.mp3', reciter_id: 7, credit: 'made-up credit', verses: [TIMED, NEXT],
  timings_text: { verse_key: '1:1', matches: true, said: 'the timings are for the text shown' }, human_recitation: true,
  play_notice: 'made-up notice',
};
const HELD_SAID = "Segments and loops are held: looping is not permitted by this source's terms. (made-up)";
const extras = (open: boolean, permitted: boolean) => ({
  hold: 'Hxx', open, said: open ? 'Review access: not released to the public' : 'held (made-up)',
  loop: open ? { permitted, said: permitted ? 'permitted (made-up)' : HELD_SAID, stored: false, most_loops: 10, most_verses: 10 } : undefined,
});

function serve(x: object) {
  const fixed: Record<string, object> = {
    '/api/v1/qep/recitation/reciters': { reciters: [{ id: 7, name: 'made-up reciter', riwayah: null }] },
    '/api/v1/qep/recitation/audio/1?reciter_id=7&verse=1': AUDIO,
    '/api/v1/qep/memorisation/extras': x,
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const b = fixed[url];
    return { ok: !!b, status: b ? 200 : 404, statusText: '', json: async () => b ?? { detail: 'not served' } } as unknown as Response;
  }));
}

let at = 0;
const paused = vi.fn();
const audioNow = () => {
  const a = document.querySelector('audio') as HTMLAudioElement;
  Object.defineProperty(a, 'currentTime', { configurable: true, get: () => at, set: (v: number) => { at = v; } });
  Object.defineProperty(a, 'pause', { configurable: true, value: paused });
  return a;
};
const listen = async () => {
  render(<ReferencePlayer verseRef="1:1" shownWords={WORDS} />);
  fireEvent.click(screen.getByRole('button', { name: 'Listen to a reference recitation' }));
  await waitFor(() => expect(screen.getByTestId('listen-reciter').textContent).toContain('made-up reciter'));
};

describe('ReferencePlayer: a segment and a loop only where the source permits it (W1908)', () => {
  beforeEach(() => { at = 0; paused.mockReset(); });
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

  it('draws no segment or loop control while the hold is closed', async () => {
    serve(extras(false, false));
    await listen();
    await new Promise(r => setTimeout(r, 0));
    expect(screen.queryByTestId('listen-loop')).toBeNull();
  });

  it('shows the controls disabled with the server sentence, and plays the verse once, when the row does not permit it', async () => {
    serve(extras(true, false));
    await listen();
    await waitFor(() => expect(screen.getByTestId('listen-loop-said').textContent).toBe(HELD_SAID));
    expect((screen.getByTestId('listen-loop') as HTMLFieldSetElement).disabled).toBe(true);
    expect(screen.queryByTestId('listen-from-word')).toBeNull();
    const a = audioNow();
    at = 1.0; fireEvent.play(a);
    at = 7.0; fireEvent.timeUpdate(a);
    expect(paused).toHaveBeenCalledTimes(1);
    expect(at).toBe(7.0);
  });

  it('plays a chosen word range the chosen number of times when a made-up answer permits it, keeping nothing', async () => {
    const set = vi.spyOn(Storage.prototype, 'setItem');
    serve(extras(true, true));
    await listen();
    await waitFor(() => expect((screen.getByTestId('listen-loop') as HTMLFieldSetElement).disabled).toBe(false));
    fireEvent.change(screen.getByTestId('listen-from-word'), { target: { value: '1' } });
    fireEvent.change(screen.getByTestId('listen-to-word'), { target: { value: '2' } });
    fireEvent.change(screen.getByTestId('listen-loops'), { target: { value: '3' } });
    const a = audioNow();
    fireEvent.loadedMetadata(a);
    expect(at).toBe(2.0);                                    // word 2 begins at 2000 ms
    fireEvent.play(a);
    for (let i = 0; i < 2; i++) { at = 4.0; fireEvent.timeUpdate(a); expect(at).toBe(2.0); }   // word 3 ends at 4000 ms
    expect(paused).not.toHaveBeenCalled();
    at = 4.0; fireEvent.timeUpdate(a);
    expect(paused).toHaveBeenCalledTimes(1);
    expect(set).not.toHaveBeenCalled();
  });

  it('runs a segment through a later verse by its key when permitted', async () => {
    serve(extras(true, true));
    await listen();
    await waitFor(() => expect((screen.getByTestId('listen-loop') as HTMLFieldSetElement).disabled).toBe(false));
    fireEvent.change(screen.getByTestId('listen-until'), { target: { value: '1:2' } });
    const a = audioNow();
    at = 1.0; fireEvent.play(a);
    at = 7.5; fireEvent.timeUpdate(a);
    expect(paused).not.toHaveBeenCalled();                   // still inside 1:2
    at = 9.0; fireEvent.timeUpdate(a);
    expect(paused).toHaveBeenCalledTimes(1);
  });
});
