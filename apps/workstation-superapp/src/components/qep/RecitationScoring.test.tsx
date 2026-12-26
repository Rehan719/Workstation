// W1951 (P6.16 clauses 1-2) - recitation scoring beside the recorder, rendered against made-up answers in the routes'
// shapes. Held, nothing is drawn; open, nothing is sent until Send is pressed, then the take goes once, as 16 kHz WAV
// in base64 in the one field the route reads; each finding is drawn with its word number, time, confidence and "not
// calibrated", under the server's sentence that no teacher has reviewed it; a refusal is said in the server's words.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { RecitationScoring } from './RecitationScoring';
import { NOT_SAID, readScoringHold, SCORING_HELD, type ScoringHold } from '../../lib/recitationScoring';

const ROUTE = '/api/v1/qep/recitation-scoring/score/2/7';
const OPEN: ScoringHold = {
  hold: 'H00', open: true, said: 'Review access: not released to the public',
  scope: { scope_version: 1, assessed: [{ rule: 'madd_natural', family: 'madd', label: 'natural madd (made-up label)', checks: 'x' }],
           not_assessed: ['made-up'], not_assessed_said: 'Not assessed in version 1: made-up.', wording_review: 'made-up wording note' },
  model: { installed: true, said: 'an acoustic model is installed' },
  teacher_said: 'Draft: no teacher has reviewed these findings (made-up).', calibration_said: 'made-up calibration',
  kept_said: 'made-up kept', human_recitation_said: 'made-up human',
  //  review 1 (G53) - the scope answer carries the one label's block, as the server sends it (made-up words)
  ai_label: {
    label: 'made-up label: AI-generated', spot_check: 'made-up spot-check', never: 'made-up never',
    scope: { version: 1, assessed: ['natural madd (made-up label)'], not_assessed_said: 'Not assessed in version 1: made-up.' },
    confidence: { said: 'made-up confidence', rules: [] },
    sources: [{ id: 'verified-text', said: 'made-up source' }],
  },
};
const RESULT = {
  verse: '2:7', band: OPEN.said, not_assessed_said: 'Not assessed in version 1: made-up.',
  calibration_said: 'c', teacher_said: 'Draft: no teacher has reviewed these findings (made-up).', kept_said: 'k', human_recitation_said: 'h',
  rules: [{ rule: 'madd_natural', label: 'natural madd (made-up label)', family: 'madd', instances: 2, checked: 2, findings: 1 }],
  findings: [{ rule: 'madd_natural', word: 3, from_ms: 1200, to_ms: 1310, confidence: 0.59, calibrated: false, said: 'made-up finding said.' }],
  //  W1953 (merged round G53) - the one label's block, in the server's shape (made-up words)
  ai_label: {
    label: 'made-up label: AI-generated', spot_check: 'made-up spot-check', never: 'made-up never',
    scope: { version: 1, assessed: ['natural madd (made-up label)'], not_assessed_said: 'Not assessed in version 1: made-up.' },
    confidence: { said: 'made-up confidence', rules: [{ rule: 'madd_natural', label: 'natural madd (made-up label)', calibrated: false, said: 'made-up not calibrated' }] },
    sources: [{ id: 'verified-text', said: 'made-up source' }],
  },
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
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('recitation-scoring-band').textContent).toBe('Review access: not released to the public'));
    await waitFor(() => expect(screen.getByTestId('recitation-scoring-teacher').textContent).toBe('Draft: no teacher has reviewed these findings (made-up).'));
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

  //  W1952: each rule line says its calibration in the server's words; a finding says not calibrated unless the
  //  server marked it calibrated (from its generated report), and a reading left for the scholar is said
  it('draws each rule\'s calibration in the server\'s words and never calls a finding calibrated on its own (W1952)', async () => {
    vi.stubGlobal('OfflineAudioContext', FakeOffline);
    const rules = [
      { ...RESULT.rules[0], calibrated: false, shown_to_a_learner: false, for_the_scholar: 1, calibration_said: 'made-up: no report calibrates this rule, so a learner is not shown it' },
      { rule: 'qalqalah_sakin', label: 'qalqalah (made-up label)', family: 'qalqalah', instances: 1, checked: 1, findings: 1, calibrated: true, shown_to_a_learner: true, calibration_said: 'made-up: calibrated on 250 instances' },
      { rule: 'ghunnah_ikhfa', label: 'ikhfa (made-up label)', family: 'ghunnah', instances: 0, checked: 0, findings: 0 },
    ];
    const findings = [RESULT.findings[0], { rule: 'qalqalah_sakin', word: 5, from_ms: 2000, to_ms: 2100, confidence: 0.8, calibrated: true, said: 'made-up calibrated finding.' }];
    serve({ status: 200, body: { ...RESULT, rules, findings } });
    render(<RecitationScoring verseRef="2:7" take={madeUpTake()} hold={OPEN} />);
    fireEvent.click(screen.getByTestId('recitation-send'));
    await waitFor(() => expect(screen.getAllByTestId('recitation-rule-calibration').length).toBe(3));
    const cells = screen.getAllByTestId('recitation-rule-calibration').map(c => c.textContent);
    expect(cells[0]).toBe('Not calibrated. made-up: no report calibrates this rule, so a learner is not shown it 1 instance(s) here wait for a scholar\'s reading and are never calibrated.');
    expect(cells[1]).toBe('made-up: calibrated on 250 instances');
    expect(cells[2]).toBe('Not calibrated. Not calibrated: the server did not say.');
    const shown = screen.getAllByTestId('recitation-finding').map(f => f.textContent);
    expect(shown[0]).toContain('Confidence 0.59, not calibrated');
    expect(shown[1]).toContain('Confidence 0.80.');
    expect(shown[1]).not.toContain('not calibrated');
  });

  //  W1953 (P6.16 clause 4; merged round G53) - the one label above every result, with its scope, confidence and
  //  sources; a result that comes without it draws no finding (fails closed)
  it('draws the one AI-generated label with its scope, confidence and sources above the result (W1953)', async () => {
    vi.stubGlobal('OfflineAudioContext', FakeOffline);
    serve({ status: 200, body: RESULT });
    render(<RecitationScoring verseRef="2:7" take={madeUpTake()} hold={OPEN} />);
    fireEvent.click(screen.getByTestId('recitation-send'));
    await waitFor(() => expect(screen.getByTestId('recitation-finding')).toBeTruthy());
    const label = screen.getByTestId('recitation-result').querySelector('[data-testid="ai-label"]');
    expect(label?.querySelector('[data-testid="ai-label-text"]')?.textContent).toBe('made-up label: AI-generated');
    expect(label?.querySelector('[data-testid="ai-label-scope"]')?.textContent).toContain('natural madd (made-up label)');
    expect(label?.querySelector('[data-testid="ai-label-confidence"]')?.textContent).toContain('made-up not calibrated');
    expect(label?.querySelector('[data-testid="ai-label-sources"]')?.textContent).toContain('verified-text: made-up source');
  });

  it('draws no finding when a result comes without its label (W1953)', async () => {
    vi.stubGlobal('OfflineAudioContext', FakeOffline);
    const { ai_label: _gone, ...bare } = RESULT;
    serve({ status: 200, body: bare });
    render(<RecitationScoring verseRef="2:7" take={madeUpTake()} hold={OPEN} />);
    fireEvent.click(screen.getByTestId('recitation-send'));
    await waitFor(() => expect(screen.getByTestId('ai-label-missing').textContent).toContain('without its AI-generated label'));
    expect(screen.queryByTestId('recitation-finding')).toBeNull();
    expect(screen.queryByTestId('recitation-result')).toBeNull();
  });

  //  review 1 (G53) - a scope answer that comes without its label draws no scope (fails closed, as a result does)
  it('draws no scope when the scope answer comes without its label (review 1, G53)', () => {
    serve({ status: 200, body: RESULT });
    const { ai_label: _gone, ...bare } = OPEN;
    render(<RecitationScoring verseRef="2:7" take={null} hold={bare} />);
    expect(screen.getByTestId('ai-label-missing').textContent).toContain('without its AI-generated label');
    expect(screen.queryByTestId('recitation-scoring-scope')).toBeNull();
    expect(screen.queryByTestId('recitation-scoring-not-assessed')).toBeNull();
  });

  //  G167 review 2: a rule that is not calibrated is shown to nobody: the page says the server's "not assessed"
  //  sentence, never that nothing was found, and says the same itself when the answer does not say
  it('says not assessed, never that nothing was found, when no rule was assessed', async () => {
    vi.stubGlobal('OfflineAudioContext', FakeOffline);
    for (const said of ['Not assessed: made-up reason.', undefined]) {
      serve({ status: 200, body: { ...RESULT, rules: [], findings: [], assessed_said: said } });
      const { unmount } = render(<RecitationScoring verseRef="2:7" take={madeUpTake()} hold={OPEN} />);
      fireEvent.click(screen.getByTestId('recitation-send'));
      await waitFor(() => expect(screen.getByTestId('recitation-assessed').textContent).toBe(said ?? NOT_SAID));
      expect(screen.getByTestId('recitation-result').textContent).not.toMatch(/no finding|nothing was found|nothing was flagged/i);
      expect(screen.queryByTestId('recitation-rule')).toBeNull();
      expect(screen.queryByRole('table')).toBeNull();
      unmount();
    }
    expect(NOT_SAID).toMatch(/^Not assessed: /);
  });

  it('says the server refusal in its own words and draws no finding', async () => {
    vi.stubGlobal('OfflineAudioContext', FakeOffline);
    serve({ status: 503, body: { detail: 'Nothing was assessed: no acoustic model is installed on this machine (made-up).' } });
    render(<RecitationScoring verseRef="2:7" take={madeUpTake()} hold={OPEN} />);
    fireEvent.click(screen.getByTestId('recitation-send'));
    await waitFor(() => expect(screen.getByTestId('recitation-refusal').textContent).toContain('no acoustic model is installed'));
    expect(screen.queryByTestId('recitation-result')).toBeNull();
  });

  it('G168 says when no model is installed, and a take with no finding says which rules were assessed', async () => {
    vi.stubGlobal('OfflineAudioContext', FakeOffline);
    serve({ status: 200, body: { ...RESULT, findings: [] } });
    render(<RecitationScoring verseRef="2:7" take={madeUpTake()} hold={{ ...OPEN, model: { installed: false, said: 'made-up: no acoustic model is installed' } }} />);
    expect(screen.getByTestId('recitation-scoring-model').textContent).toBe('made-up: no acoustic model is installed');
    fireEvent.click(screen.getByTestId('recitation-send'));
    //  joined with G167: no finding is never said as nothing wrong; the page says what was assessed, in the server's words
    await waitFor(() => expect(screen.getByTestId('recitation-assessed').textContent).toBe(assessedSaid({ ...RESULT, findings: [] } as never)));
    expect(screen.getByTestId('recitation-assessed').textContent).not.toBe('');
    expect(screen.queryAllByTestId('recitation-finding')).toEqual([]);
  });
});
