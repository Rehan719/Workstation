// W1951 (P6.16 clauses 1-2) - recitation scoring beside the recorder, rendered against made-up answers in the routes'
// shapes. Held, nothing is drawn; open, nothing is sent until Send is pressed, then the take goes once, as 16 kHz WAV
// in base64 in the one field the route reads; each finding is drawn with its word number, time, confidence and "not
// calibrated", under the server's sentence that no teacher has reviewed it; a refusal is said in the server's words.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { RecitationScoring } from './RecitationScoring';
import { readScoringHold, SCORING_HELD, type ScoringHold } from '../../lib/recitationScoring';

const ROUTE = '/api/v1/qep/recitation-scoring/score/2/7';
const OPEN: ScoringHold = {
  hold: 'H00', open: true, said: 'Review access: not released to the public',
  scope: { scope_version: 1, assessed: [{ rule: 'madd_natural', family: 'madd', label: 'natural madd (made-up label)', checks: 'x' }],
           not_assessed: ['made-up'], not_assessed_said: 'Not assessed in version 1: made-up.', wording_review: 'made-up wording note' },
  model: { installed: true, said: 'an acoustic model is installed' },
  teacher_said: 'Draft: no teacher has reviewed these findings (made-up).', calibration_said: 'made-up calibration',
  kept_said: 'made-up kept', human_recitation_said: 'made-up human',
};
const RESULT = {
  verse: '2:7', band: OPEN.said, not_assessed_said: 'Not assessed in version 1: made-up.',
  calibration_said: 'c', teacher_said: 'Draft: no teacher has reviewed these findings (made-up).', kept_said: 'k', human_recitation_said: 'h',
  rules: [{ rule: 'madd_natural', label: 'natural madd (made-up label)', family: 'madd', instances: 2, checked: 2, findings: 1 }],
  findings: [{ rule: 'madd_natural', word: 3, from_ms: 1200, to_ms: 1310, confidence: 0.59, calibrated: false, said: 'made-up finding said.' }],
};

function serve(answer: { status: number; body: object }) {
  const sent: { url: string; method: string; body: string | undefined }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, method: String(init?.method ?? 'GET'), body: init?.body as string | undefined });
    const a = url === ROUTE ? answer : { status: 404, body: { detail: 'not served' } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}
class FakeOffline {
  destination = {};
  constructor(public ch: number, public len: number, public rate: number) {}
  async decodeAudioData() { return { duration: 0.5 }; }
  createBufferSource() { return { buffer: null, connect() {}, start() {} }; }
  async startRendering() { return { getChannelData: () => new Float32Array(8000).fill(0.25) }; }
}
const madeUpTake = () => {
  const b = new Blob([new Uint8Array([1, 2, 3])], { type: 'audio/webm' });
  if (typeof (b as Blob & { arrayBuffer?: unknown }).arrayBuffer !== 'function') Object.defineProperty(b, 'arrayBuffer', { value: async () => new ArrayBuffer(3) });
  return b;
};

describe('RecitationScoring: held, sent once at the learner\'s choice, every finding a draft (W1951)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws nothing while held, and the hold is held when the answer does not say open', async () => {
    const sent = serve({ status: 200, body: {} });
    const { container } = render(<RecitationScoring verseRef="2:7" take={madeUpTake()} hold={SCORING_HELD} />);
    expect(container.textContent).toBe('');
    expect(sent.length).toBe(0);
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ open: 'yes', said: 'made-up held' }) }) as unknown as Response));
    expect((await readScoringHold()).open).toBe(false);
  });

  it('sends nothing until Send is pressed, and nothing without a take', async () => {
    const sent = serve({ status: 200, body: RESULT });
    render(<RecitationScoring verseRef="2:7" take={null} hold={OPEN} />);
    expect((screen.getByTestId('recitation-send') as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByTestId('recitation-no-take').textContent).toContain('nothing is sent until you press Send');
    expect(screen.getByTestId('recitation-scoring-not-assessed').textContent).toBe('Not assessed in version 1: made-up.');
    expect(sent.length).toBe(0);
  });

  it('sends the take once as WAV and draws each finding with its word, confidence and not calibrated', async () => {
    vi.stubGlobal('OfflineAudioContext', FakeOffline);
    const sent = serve({ status: 200, body: RESULT });
    render(<RecitationScoring verseRef="2:7" take={madeUpTake()} hold={OPEN} />);
    expect(sent.length).toBe(0);
    fireEvent.click(screen.getByTestId('recitation-send'));
    await waitFor(() => expect(screen.getByTestId('recitation-finding').textContent).toContain('Word 3, 1.20-1.31 s'));
    expect(screen.getByTestId('recitation-finding').textContent).toContain('Confidence 0.59, not calibrated');
    expect(screen.getByTestId('recitation-result-teacher').textContent).toBe(RESULT.teacher_said);
    const posts = sent.filter(s => s.method === 'POST');
    expect(posts.map(s => s.url)).toEqual([ROUTE]);
    const body = JSON.parse(String(posts[0].body));
    expect(Object.keys(body)).toEqual(['take_wav_base64']);
    const head = atob(body.take_wav_base64).slice(0, 12);
    expect(head.slice(0, 4) + head.slice(8, 12)).toBe('RIFFWAVE');
    expect(atob(body.take_wav_base64).length).toBe(44 + 8000 * 2);
    expect(document.body.textContent).not.toMatch(/rank|leaderboard|overall/i);
  });

  it('says the server refusal in its own words and draws no finding', async () => {
    vi.stubGlobal('OfflineAudioContext', FakeOffline);
    serve({ status: 503, body: { detail: 'Nothing was assessed: no acoustic model is installed on this machine (made-up).' } });
    render(<RecitationScoring verseRef="2:7" take={madeUpTake()} hold={OPEN} />);
    fireEvent.click(screen.getByTestId('recitation-send'));
    await waitFor(() => expect(screen.getByTestId('recitation-refusal').textContent).toContain('no acoustic model is installed'));
    expect(screen.queryByTestId('recitation-result')).toBeNull();
  });
});
