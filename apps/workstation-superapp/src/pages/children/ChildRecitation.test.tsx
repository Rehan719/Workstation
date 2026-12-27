// G158 (FU-2938; P6.16 clause 5) - the child's recorder: not drawn, and no microphone asked for, until the server says the
// child's form is ready; then only with a grown-up there, sent once at the child's press, its tips under the one
// AI-generated label. The words are the server's (child_accounts.RECORDER_CHILD); the sound is a made-up signal.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { ChildMode } from './ChildMode';

const WORDS = { grown_up: 'My grown-up is here with me now.', first: 'Do this with your grown-up.', chapter: 'Chapter number',
  verse: 'Verse number', said: 'Your voice stays on this device until you press Send.', send: 'Send my reading', sending: 'Sending...',
  failed: 'It did not work this time. Tell your grown-up.' };
const LABEL = { label: 'AI-generated, not reviewed by a teacher/scholar', child_label: 'A computer made these tips, not a teacher.',
  spot_check: 'optional', never: 'nobody is placed above anyone', scope: { version: 1, assessed: ['made-up rule'], not_assessed_said: 'the rest is not assessed' },
  confidence: { said: 'made up', rules: [] }, sources: [{ id: 'verified-text', said: 'made up' }] };
const feature = (over: object) => ({ id: 'recitation_scoring', name: 'Check my reading', does: 'Read out loud.', label: 'A computer made these tips.',
  on: true, coming: false, ready: false, said: 'Not checked against real teachers yet.', ...over });
const home = (f: object) => ({ display_name: 'Made-up Child', age_band: '8-10', band: 'Review access', hello: 'Hello!', tools: [], learning: [f],
  tell_someone: { said: 'You can tell someone.', lead_named: true, lead_said: '', urgent: [] }, no_ranking: '', privacy: '' });

let mic: ReturnType<typeof vi.fn>;
let sent: { url: string; init: RequestInit }[];
let answer: [number, object];

class Recorder {
  state = 'inactive'; mimeType = 'audio/webm';
  ondataavailable: ((e: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;
  start() { this.state = 'recording'; }
  stop() { this.state = 'inactive'; this.ondataavailable?.({ data: new Blob([new Uint8Array([1, 2, 3])]) }); this.onstop?.(); }
}
class Offline {
  destination = {};
  async decodeAudioData() { return { duration: 0.01 }; }
  createBufferSource() { return { connect() { return undefined; }, start() { return undefined; }, buffer: null }; }
  async startRendering() { return { getChannelData: () => new Float32Array(160) }; }
}

const open = async (f: object) => {
  vi.stubGlobal('fetch', vi.fn(async (u: string, init: RequestInit = {}) => {
    if (String(u) === '/api/v1/child-mode/home') return new Response(JSON.stringify(home(f)));
    sent.push({ url: String(u), init });
    return new Response(JSON.stringify(answer[1]), { status: answer[0] });
  }));
  render(<ChildMode />);
  fireEvent.click(await screen.findByTestId('child-mode-feature'));
  await screen.findByTestId('child-feature');
};
const record = async () => {
  fireEvent.click(screen.getByTestId('child-grown-up'));
  fireEvent.change(screen.getByTestId('child-chapter'), { target: { value: '112' } });
  fireEvent.change(screen.getByTestId('child-verse'), { target: { value: '1' } });
  fireEvent.click(screen.getByTestId('hear-yourself-start'));
  fireEvent.click(await screen.findByTestId('hear-yourself-stop'));
  await waitFor(() => expect((screen.getByTestId('child-send') as HTMLButtonElement).disabled).toBe(false));
};

describe('the child\'s recorder (G158, FU-2938)', () => {
  beforeEach(() => {
    sent = [];
    answer = [200, { scored: true, kept: false, said: '', tips: ['Word 2: check this word again with your teacher.'], kept_said: 'Your recording was not kept.', ai_label: LABEL }];
    mic = vi.fn(async () => ({ getTracks: () => [{ stop() { return undefined; } }] }));
    vi.stubGlobal('navigator', { ...navigator, mediaDevices: { getUserMedia: mic } });
    vi.stubGlobal('MediaRecorder', Recorder);
    vi.stubGlobal('OfflineAudioContext', Offline);
    vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: () => 'blob:made-up', revokeObjectURL: () => undefined }));
    if (!Blob.prototype.arrayBuffer) Blob.prototype.arrayBuffer = async () => new ArrayBuffer(3);
  });
  afterEach(() => { vi.unstubAllGlobals(); });

  it.each([
    ['not ready', feature({})],
    ['not ready, though its words came', feature({ recorder: WORDS })],
    ['switched off by the guardian', feature({ on: false, ready: true, recorder: WORDS })],
    ['still coming', feature({ coming: true, ready: true, recorder: WORDS })],
    ['ready without its words', feature({ ready: true })],
  ])('draws no recorder while the form is %s', async (_n, f) => {
    await open(f);
    expect(screen.queryByTestId('child-recitation')).toBeNull();
    expect(screen.queryByTestId('hear-yourself-start')).toBeNull();
    expect(mic).not.toHaveBeenCalled();
    expect(sent).toEqual([]);
  });

  it('records only with a grown-up there, sends the one take for the verse chosen, and draws the tips under the label', async () => {
    await open(feature({ ready: true, said: '', recorder: WORDS }));
    expect(screen.queryByTestId('hear-yourself-start')).toBeNull();          // no recorder until the box is ticked
    await record();
    expect(sent).toEqual([]);                                                 // nothing leaves until Send
    fireEvent.click(screen.getByTestId('child-send'));
    await screen.findByTestId('child-tips');
    expect(sent.map(s => s.url)).toEqual(['/api/v1/child-mode/recording?verse=112%3A1']);
    expect((sent[0].init.headers as Record<string, string>)['Content-Type']).toBe('audio/wav');
    expect(new TextDecoder().decode((sent[0].init.body as Uint8Array).slice(0, 4))).toBe('RIFF');
    expect(screen.getByTestId('ai-label-child').textContent).toBe(LABEL.child_label);
    expect(screen.getByTestId('child-tips').textContent).toContain('Word 2: check this word again with your teacher.');
    expect(screen.getByTestId('child-tips').textContent).toContain('Your recording was not kept.');
    expect(screen.getByTestId('child-recitation').textContent).not.toMatch(/score|mark out of|rank|%/i);
    fireEvent.click(screen.getByTestId('child-grown-up'));                    // the grown-up is gone: the take and tips go
    expect(screen.queryByTestId('hear-yourself')).toBeNull();
    expect(screen.queryByTestId('child-tips')).toBeNull();
  });

  it('draws no tip from an answer without its label, and says a refusal in the server\'s words', async () => {
    answer = [200, { scored: true, kept: false, tips: ['Word 2: a made-up tip.'] }];
    await open(feature({ ready: true, said: '', recorder: WORDS }));
    await record();
    fireEvent.click(screen.getByTestId('child-send'));
    await screen.findByTestId('ai-label-missing');
    expect(document.body.textContent).not.toContain('a made-up tip');
    answer = [413, { detail: 'That recording is too long. Try a shorter one.' }];
    fireEvent.click(screen.getByTestId('child-send'));
    await waitFor(() => expect(screen.getByTestId('child-recitation-failed').textContent).toBe('That recording is too long. Try a shorter one.'));
  });
});
