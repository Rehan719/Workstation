// W1814 (merged round M36; P5.21 clause 4, tool 7) - the TajwidCompanion screen, rendered against its route's own answers
// (TajwidCompanion.fixture.json, captured by scripts/round_tools/captures/w1814_capture.py: held with sign-in on, the
// pack approved and no Owner release; open with the gate opened in that test process only; every rule and feedback
// made up, no Arabic typed). Held, the screen draws the gate's sentence and nothing else; open, the approved rules in
// the route's words, each example as the route says it, and the teacher's feedback. Recording and discarding stay on
// the device: a stand-in microphone and recorder, and no call carries a recording.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './TajwidCompanion.fixture.json';
import { TajwidCompanion } from './TajwidCompanion';

type Answer = { url: string; status: number; body: unknown };
type Sent = { url: string; method: string; body?: unknown };

function serve(answers: Answer[]) {
  const sent: Sent[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, method: init?.method ?? 'GET', body: init?.body });
    const a = answers.find(x => x.url === url) ?? { url, status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}

class StandInRecorder {
  state = 'inactive';
  mimeType = 'audio/webm';
  ondataavailable: ((e: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;
  start() { this.state = 'recording'; }
  stop() {
    this.state = 'inactive';
    this.ondataavailable?.({ data: new Blob(['w1814 made-up sound'], { type: 'audio/webm' }) });
    this.onstop?.();
  }
}

const HELD = captured.held;
const OPEN = captured.open;
const mount = () => render(<MemoryRouter initialEntries={['/children/tajwid-companion?child=1']}><TajwidCompanion /></MemoryRouter>);

describe('the TajwidCompanion screen, held behind the gate and in its route\'s words when open', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('held, draws only the gate\'s sentence, as the route\'s 423 said it', async () => {
    const sent = serve([HELD]);
    mount();
    await waitFor(() => expect(screen.getByTestId('children-tool-held-said').textContent).toBe(HELD.body.detail));
    expect(HELD.status).toBe(423);
    expect(document.body.textContent).toBe(HELD.body.detail);
    expect(screen.queryByTestId('children-tool-open')).toBeNull();
    expect(screen.queryByTestId('hear-yourself')).toBeNull();
    expect(screen.queryAllByRole('button')).toHaveLength(0);
    expect(sent.map(s => s.url)).toEqual([HELD.url]);
  });

  it('open, draws each approved rule in its words with its transmission, and its example as not available', async () => {
    serve([OPEN]);
    mount();
    const b = OPEN.body;
    await waitFor(() => expect(screen.getByTestId('children-tool-name').textContent).toBe(b.screen.name));
    expect(screen.getAllByTestId('companion-rule-text').map(p => p.textContent)).toEqual(b.rules.map(r => r.text));
    expect(screen.getAllByTestId('companion-rule-transmission').map(p => p.textContent)).toEqual(
      b.rules.map(r => r.transmission));
    expect(b.rules.length).toBeGreaterThan(0);
    for (const r of b.rules) expect(r.example).toEqual({ available: false, said: r.example.said });
    expect(screen.getAllByTestId('companion-rule-example').map(p => p.textContent)).toEqual(
      b.rules.map(r => r.example.said));
    expect(document.querySelectorAll('audio')).toHaveLength(0);
    expect([...screen.getByTestId('companion-feedback').querySelectorAll('li')].map(li => li.textContent)).toEqual(
      b.feedback.map(f => `${f.on}: ${f.text}`));
    expect(screen.getByTestId('companion-feedback-basis').textContent).toBe(b.feedback_basis);
    expect(screen.getByTestId('hear-yourself-said').textContent).toBe(b.recorder_said);
  });

  it('records, plays back and discards on the device: no call carries a recording, nothing is stored', async () => {
    const sent = serve([OPEN]);
    const track = { stop: vi.fn() };
    Object.defineProperty(navigator, 'mediaDevices', { configurable: true,
      value: { getUserMedia: vi.fn(() => Promise.resolve({ getTracks: () => [track] })) } });
    vi.stubGlobal('MediaRecorder', StandInRecorder);
    URL.createObjectURL = vi.fn(() => 'blob:w1814-take');
    URL.revokeObjectURL = vi.fn();
    const beacon = vi.fn();
    Object.defineProperty(navigator, 'sendBeacon', { configurable: true, value: beacon });
    const stored = vi.spyOn(Storage.prototype, 'setItem');
    mount();
    await waitFor(() => expect(screen.getByTestId('hear-yourself-start')).toBeTruthy());
    await act(async () => { fireEvent.click(screen.getByTestId('hear-yourself-start')); });
    await waitFor(() => expect(screen.getByTestId('hear-yourself-stop')).toBeTruthy());
    await act(async () => { fireEvent.click(screen.getByTestId('hear-yourself-stop')); });
    await waitFor(() => expect(screen.getByTestId('hear-yourself-replay').getAttribute('src')).toBe('blob:w1814-take'));
    fireEvent.click(screen.getByTestId('hear-yourself-discard'));
    await waitFor(() => expect(screen.queryByTestId('hear-yourself-replay')).toBeNull());
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:w1814-take');
    expect(track.stop).toHaveBeenCalled();
    expect(sent.map(s => `${s.method} ${s.url}`)).toEqual([`GET ${OPEN.url}`]);
    expect(sent.some(s => s.body instanceof Blob || s.body instanceof FormData)).toBe(false);
    expect(beacon).not.toHaveBeenCalled();
    expect(stored).not.toHaveBeenCalled();
  });

  it('the teacher\'s feedback is sent as words only, with the chosen rule, and the screen reads the route again', async () => {
    const sent = serve([OPEN, { url: `${OPEN.url}/feedback`, status: 200, body: OPEN.body }]);
    mount();
    await waitFor(() => expect(screen.getByTestId('companion-feedback-draft')).toBeTruthy());
    fireEvent.change(screen.getByTestId('companion-feedback-draft'), { target: { value: 'w1814 made up: well done' } });
    await act(async () => { fireEvent.click(screen.getByTestId('companion-feedback-keep')); });
    await waitFor(() => expect(sent.map(s => s.method)).toEqual(['GET', 'POST', 'GET']));
    expect(sent[1].url).toBe(`${OPEN.url}/feedback`);
    expect(JSON.parse(String(sent[1].body))).toEqual({ text: 'w1814 made up: well done', rule: OPEN.body.rules[0].content_key });
  });

  it('G168 with no approved rule, says why none is shown; feedback the server refuses is said, and stays typed', async () => {
    serve([{ ...OPEN, body: { ...OPEN.body, rules: [] } }]);
    mount();
    await waitFor(() => expect(screen.getByTestId('companion-no-rule').textContent).toBe(OPEN.body.not_shown_basis));
    expect(screen.queryByTestId('companion-rule')).toBeNull();
    const box = screen.getByRole('textbox') as HTMLTextAreaElement;
    fireEvent.change(box, { target: { value: 'made-up feedback' } });
    fireEvent.click(screen.getByTestId('companion-feedback-keep'));
    await waitFor(() => expect(screen.getByTestId('companion-feedback-refusal').textContent).toContain('not served here: '));
    expect(box.value).toBe('made-up feedback');
  });
});
