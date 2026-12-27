// G176 review 2 (FU-3489) - under the page a complaint about data is typed on there is no AI box: on a small phone it
// covered a quarter of the page, and words typed there went to the avatar and to no administrator. The real Shell; its
// session, hooks and other panels are stand-ins, as in Shell.overlays.w2405.test.tsx.
import { render, screen } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';

import type { UseAvatarSessionReturn } from '../../hooks/useAvatarSession';

const session = {
  messages: [
    { role: 'user', content: 'What does my plan need next?' },
    { role: 'assistant', content: 'A made-up reply from the floor.', servedBy: 'native', isExternal: false },
  ],
  input: '', setInput: () => undefined, sending: false, notice: null,
  sendError: 'The avatar did not answer: the server could not be reached.', context: 'general',
  sendMessage: () => undefined, clearConversation: () => undefined, pendingImage: null, setPendingImage: () => undefined,
  handleImageFile: () => undefined, speakReplies: false, setSpeakReplies: () => undefined,
} as unknown as UseAvatarSessionReturn;

vi.mock('../../hooks/useAvatarSession', () => ({ useAvatarSession: () => session }));
vi.mock('../../lib/useIdentity', () => ({ useIdentity: () => null }));
vi.mock('../../hooks/useWorkstationBiometrics', () => ({ useWorkstationBiometrics: () => ({ streamsServed: false }) }));
vi.mock('../../hooks/useResilientWebSocket', () => ({ useResilientWebSocket: () => undefined }));
vi.mock('./Sidebar', () => ({
  Sidebar: () => <nav aria-label="made-up navigation"><button type="button">Dashboard</button><button type="button">Law</button></nav>,
}));
vi.mock('./FourthColumn', () => ({ FourthColumn: () => null }));
vi.mock('../avatar/AvatarWidget', () => ({ AvatarWidget: () => null }));
vi.mock('../avatar/VoiceVisualizer', () => ({ VoiceVisualizer: () => null }));
vi.mock('../ReviewBand', () => ({ ReviewBand: () => null }));
vi.mock('../BiometricStatus', () => ({ BiometricStatus: () => null }));

import { Shell } from './Shell';

let phone = true;
const realMatch = window.matchMedia;
beforeAll(() => {
  Element.prototype.scrollIntoView = vi.fn();
  if (!('ResizeObserver' in globalThis)) (globalThis as any).ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
});
beforeEach(() => {
  window.matchMedia = ((q: string) => ({ matches: phone && q.includes('max-width: 767px'), media: q,
    addEventListener: () => undefined, removeEventListener: () => undefined })) as unknown as typeof window.matchMedia;
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: false, status: 404, json: async () => ({ detail: `not served here: ${url}` }) })));
});
afterEach(() => {
  window.matchMedia = realMatch;
  vi.unstubAllGlobals();
  document.documentElement.removeAttribute('dir');
});

describe('the shell round the page for a complaint about data', () => {
  it('draws no AI box under the page a complaint about data is typed on, on a phone or a desktop (G176 review 2)', () => {
    for (const at of [true, false]) {
      phone = at;
      const there = render(<MemoryRouter initialEntries={['/data-complaint']}><Shell>{() => <p>a made-up page</p>}</Shell></MemoryRouter>);
      expect(screen.queryByPlaceholderText('Message the avatar…')).toBeNull();
      if (!at) expect(screen.getByTestId('no-composer-here').textContent).toBe('The assistant is not on this page. Type your complaint in the form above.');
      there.unmount();
      const elsewhere = render(<MemoryRouter initialEntries={['/law']}><Shell>{() => <p>a made-up page</p>}</Shell></MemoryRouter>);
      expect(screen.getByPlaceholderText('Message the avatar…')).toBeTruthy();
      elsewhere.unmount();
    }
    phone = true;
  });
});
