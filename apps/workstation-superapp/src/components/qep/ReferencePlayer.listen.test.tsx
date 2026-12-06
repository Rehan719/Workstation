// W1976f (F06, part 6) - the Quran studio's reference-recitation player is a place to LISTEN to a reciter, and nothing
// in it listens to the learner (W717; the card's "a recitation can be listened to", t2). Rendered against what the
// player's routes answered on a server where the publisher's credentials are not set (ReferencePlayer.listen.fixture.json,
// captured by w1976f_recitation_capture.py): the listen control is drawn under its verse; pressed, the player asks the
// reciters route and says its refusal in the route's words; and no microphone is asked for at any point. The roadmap's
// memorization card (components/QEPFlagshipFeatures.tsx, its words the page's own, no answer behind them) is read
// beside it: it says the one verse can be listened to and names what is not built (t2's claim), and the listen
// control its sentence points at is drawn (review 1).
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ReferencePlayer.listen.fixture.json';
import { ReferencePlayer } from './ReferencePlayer';
import { QEPFlagshipFeatures } from '../QEPFlagshipFeatures';

type Answer = { status: number; body: any };
const answers = captured.answers as unknown as Record<string, Answer>;

function serve() {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    const a = answers[url] ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return new Response(JSON.stringify(a.body), { status: a.status, headers: { 'Content-Type': 'application/json' } });
  }));
  const mic = vi.fn(async () => { throw new Error('a microphone was asked for'); });
  Object.defineProperty(navigator, 'mediaDevices', { value: { getUserMedia: mic }, configurable: true });
  return { asked, mic };
}

describe('ReferencePlayer: a reference recitation is listened to, and nothing listens to the learner (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws the listen control, says the reciters route\'s refusal when pressed, and asks for no microphone', async () => {
    const { asked, mic } = serve();
    render(<ReferencePlayer verseRef="1:1" />);
    const box = screen.getByTestId('listen-reference');
    fireEvent.click(within(box).getByRole('button', { name: 'Listen to a reference recitation' }));
    const why = answers['/api/v1/qep/recitation/reciters'].body.detail;
    await waitFor(() => expect(within(screen.getByTestId('listen-reference')).getByTestId('listen-refusal').textContent)
      .toBe(`Failed (HTTP 503): ${why}`));
    expect(asked).toEqual(['/api/v1/qep/recitation/reciters']);
    expect(mic).not.toHaveBeenCalled();
    expect(screen.getByTestId('listen-reference').querySelector('audio')).toBeNull();
  });

  it('the memorization card names what is not built, and the listen control its sentence names is drawn', async () => {
    const { asked, mic } = serve();
    const card = render(<QEPFlagshipFeatures />);
    const name = await screen.findByText('Memorization Suite');
    const desc = name.parentElement!.querySelector('p') as HTMLElement;
    await waitFor(() => expect(desc.textContent).toContain('A reference recitation of one verse can be listened to.'));
    expect(desc.textContent).toContain('Flashcards and progress heatmaps are not built.');
    expect(within(name.parentElement!).getByTestId('qep-feature-chip').textContent).toBe('live');
    card.unmount();
    render(<ReferencePlayer verseRef="1:1" />);
    await waitFor(() => expect(within(screen.getByTestId('listen-reference')).getByRole('button', { name: 'Listen to a reference recitation' })).toBeTruthy());
    expect(asked).toEqual([]);
    expect(mic).not.toHaveBeenCalled();
  });
});
