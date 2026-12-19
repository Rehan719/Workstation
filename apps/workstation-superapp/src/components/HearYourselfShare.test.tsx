// G49 (FU-2140) - a take made with hear yourself is shared with the learner's educator only at their click, and only
// where the page hands the recorder a share (the studio does only where the circle's own answer opens it). The recorder
// itself still sends nothing: the stand-in share below is the page's. Then the page's share sends that one take once to
// the circle's recordings route and says the server's sentence. Stand-ins for the microphone and recorder; no Arabic.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { HearYourself } from './HearYourself';
import { offerRecordingShare, shareTake } from '../lib/circleRecordingShare';

class StandInRecorder {
  state = 'inactive';
  mimeType = 'audio/webm';
  ondataavailable: ((e: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;
  start() { this.state = 'recording'; }
  stop() {
    this.state = 'inactive';
    this.ondataavailable?.({ data: new Blob(['made-up sound'], { type: 'audio/webm' }) });
    this.onstop?.();
  }
}

function standIn() {
  const track = { stop: vi.fn() };
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true,
    value: { getUserMedia: vi.fn(() => Promise.resolve({ getTracks: () => [track] })) } });
  vi.stubGlobal('MediaRecorder', StandInRecorder);
  URL.createObjectURL = vi.fn(() => 'blob:g49-take');
  URL.revokeObjectURL = vi.fn();
}

async function record() {
  fireEvent.click(screen.getByTestId('hear-yourself-start'));
  await waitFor(() => expect(screen.getByTestId('hear-yourself-stop')).toBeTruthy());
  fireEvent.click(screen.getByTestId('hear-yourself-stop'));
  await waitFor(() => expect(screen.getByTestId('hear-yourself-replay')).toBeTruthy());
}

describe('FU-2140: the take shared with the educator at the learner\'s click', () => {
  afterEach(() => { vi.unstubAllGlobals(); offerRecordingShare(false); });

  it('offers no share where the page hands none, and sends nothing itself', async () => {
    standIn();
    const fetchSpy = vi.fn();
    vi.stubGlobal('fetch', fetchSpy);
    render(<HearYourself said="made-up sentence" />);
    await record();
    expect(screen.queryByTestId('hear-yourself-share')).toBeNull();
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('hands the one take to the page at the click and says the page\'s sentence; nothing before the click', async () => {
    standIn();
    const fetchSpy = vi.fn();
    vi.stubGlobal('fetch', fetchSpy);
    const onShare = vi.fn(async (b: Blob) => `made-up: shared ${b.size} bytes`);
    render(<HearYourself said="made-up sentence" onShare={onShare} />);
    await record();
    expect(onShare).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('Share this recording with my educator'));
    await waitFor(() => expect(screen.getByTestId('hear-yourself-share-said').textContent).toContain('made-up: shared'));
    expect(onShare).toHaveBeenCalledTimes(1);
    expect(onShare.mock.calls[0][0]).toBeInstanceOf(Blob);
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('the page\'s share sends the take once to the circle\'s recordings route and says the server\'s words', async () => {
    const sent: { url: string; method: string; type: string; body: unknown }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      sent.push({ url, method: String(init?.method), type: String((init?.headers as Record<string, string>)['Content-Type']), body: init?.body });
      return { ok: true, status: 200, statusText: '', json: async () => ({ basis: 'made-up: kept 30 days' }) } as unknown as Response;
    }));
    const take = new Blob(['made-up sound'], { type: 'audio/webm' });
    expect(await shareTake(take)).toBe('Shared with your educator. made-up: kept 30 days');
    expect(sent).toEqual([{ url: '/api/v1/qep/circle/recordings', method: 'POST', type: 'audio/webm', body: take }]);
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 409, statusText: 'Conflict',
      json: async () => ({ detail: 'made-up: recordings cannot be shared yet' }) } as unknown as Response)));
    expect(await shareTake(take)).toBe('made-up: recordings cannot be shared yet');     // a refusal said, never thrown
  });
});
