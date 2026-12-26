// G185 (FU-9600) - what a person is told before the browser's speech engines are opened, and where they are never opened.
// The engines are stand-ins (no microphone, no network).
import { act, fireEvent, render, screen } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { DictateButton } from '../components/DictateButton';
import { closedPage, HEARD_ELSEWHERE, HEARD_ON_DEVICE, NO_BROWSER_VOICE, readAloud } from './browserSpeech';
import { SessionAnswer } from './sessionAnswer';

const made: any[] = [];
function engine(available?: (o: unknown) => Promise<string>, local = true) {
  class E { lang = ''; onend: any = null; start() { made.push(this); } abort() { (this as any).aborted = true; this.onend?.(); } stop() { this.onend?.(); } }
  if (local) Object.defineProperty(E.prototype, 'processLocally', { value: false, writable: true });
  if (available) (E as any).available = available;
  vi.stubGlobal('webkitSpeechRecognition', E);
}
const button = () => screen.queryByRole('button', { name: 'Dictate by voice' });
const settle = () => act(async () => { await Promise.resolve(); await Promise.resolve(); });

describe('the browser\'s speech engines (G185, FU-9600)', () => {
  afterEach(() => { made.length = 0; vi.unstubAllGlobals(); window.history.pushState({}, '', '/'); });

  it('says beside the button, before it is pressed, that the voice may leave the device', async () => {
    engine();
    render(<DictateButton onTranscript={() => undefined} />);
    await settle();
    expect(made).toHaveLength(0);
    const said = screen.getByTestId('dictate-where');
    expect(said.textContent).toBe(HEARD_ELSEWHERE);
    expect(button()!.getAttribute('aria-describedby')).toBe(said.id);
    fireEvent.click(button()!);
    expect((made[0] as any).processLocally).toBe(false);
  });

  it('says "on this device" only on the browser\'s plain yes, and then keeps the listening there', async () => {
    const asked: unknown[] = [];
    engine(async o => { asked.push(o); return 'available'; });
    render(<DictateButton onTranscript={() => undefined} lang="en-GB" />);
    await settle();
    expect(asked).toEqual([{ langs: ['en-GB'], processLocally: true }]);
    expect(screen.getByTestId('dictate-where').textContent).toBe(HEARD_ON_DEVICE);
    fireEvent.click(button()!);
    expect((made[0] as any).processLocally).toBe(true);
  });

  it('takes no other answer for a yes', async () => {
    const answers: [(o: unknown) => Promise<string>, boolean][] = [
      [async () => 'downloadable', true], [async () => 'unavailable', true],
      [async () => { throw new Error('no'); }, true], [async () => 'available', false]];   // the last cannot be told to stay
    for (const [a, local] of answers) {
      engine(a, local);
      const { unmount } = render(<DictateButton onTranscript={() => undefined} />);
      await settle();
      expect(screen.getByTestId('dictate-where').textContent).toBe(HEARD_ELSEWHERE);
      unmount();
    }
  });

  it('is never offered on the pages of faith, health and law, for those subjects, or to a child', async () => {
    engine(async () => 'available');
    for (const at of ['/care', '/Care/', '/c%61re', '/law', '/religion', '/qep-religion', '/children/tajwid-companion']) {
      window.history.pushState({}, '', at);
      const { unmount } = render(<DictateButton onTranscript={() => undefined} />);
      await settle();
      expect(button(), at).toBeNull();
      expect(screen.getByTestId('dictate-closed').textContent).toBe(NO_BROWSER_VOICE);
      unmount();
    }
    window.history.pushState({}, '', '/genesis');
    const { rerender, unmount } = render(<DictateButton subject="science" onTranscript={() => undefined} />);
    await settle();
    fireEvent.click(button()!);
    rerender(<DictateButton subject="care" onTranscript={() => undefined} />);      // chosen while listening: stopped
    expect((made[0] as any).aborted).toBe(true);
    expect(button()).toBeNull();
    unmount();
    render(<SessionAnswer.Provider value={{ review_account: { mode: 'child' } }}><DictateButton onTranscript={() => undefined} /></SessionAnswer.Provider>);
    await settle();
    expect(button()).toBeNull();
    expect(closedPage('/careers')).toBe(false);
  });

  it('reads aloud with a voice on this device when there is one, and with no other where only that may read', () => {
    const spoken: any[] = [];
    vi.stubGlobal('SpeechSynthesisUtterance', class { constructor(public text: string) {} });
    const far = { name: 'far', localService: false, lang: 'en-GB', default: true };
    const near = { name: 'near', localService: true, lang: 'en-GB', default: false };
    let voices = [far, near];
    vi.stubGlobal('speechSynthesis', { getVoices: () => voices, speak: (u: any) => spoken.push(u), cancel: () => undefined });
    expect(readAloud('one', { deviceOnly: true })).toBe(true);
    expect(spoken[0].voice).toBe(near);
    voices = [far];
    expect(readAloud('two', { deviceOnly: true })).toBe(false);
    expect(spoken).toHaveLength(1);
    expect(readAloud('three', { deviceOnly: false })).toBe(true);
    expect(spoken[1].voice).toBeUndefined();
  });
});
