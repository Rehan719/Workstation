// G194 (FU-3582) - TURNING A PHONE DROPS NOTHING. The real Shell is mounted with its panels and hooks stood in, as
// Shell.overlays.w2405.test.tsx does, and the 768 px line is crossed both ways while a draft stands: what was typed, the page's
// own state and the focus are still there, the page was mounted once, and each tree draws it in its own main. In both themes.
import { act, fireEvent, render, screen } from '@testing-library/react';
import React, { useEffect, useState } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../../hooks/useAvatarSession', () => ({ useAvatarSession: () => ({ messages: [], input: '', setInput: () => undefined }) }));
vi.mock('../../lib/useIdentity', () => ({ useIdentity: () => null }));
vi.mock('../../hooks/useWorkstationBiometrics', () => ({ useWorkstationBiometrics: () => ({ streamsServed: false }) }));
vi.mock('../../hooks/useResilientWebSocket', () => ({ useResilientWebSocket: () => undefined }));
vi.mock('./Sidebar', () => ({ Sidebar: () => <nav aria-label="made-up navigation" /> }));
vi.mock('./Header', () => ({ Header: () => null }));
vi.mock('./Dock', () => ({ Dock: () => <div data-testid="made-up-dock" /> }));
vi.mock('./CommandPalette', () => ({ CommandPalette: () => null }));
vi.mock('../avatar/AvatarWidget', () => ({ AvatarWidget: () => null }));
vi.mock('../avatar/VoiceVisualizer', () => ({ VoiceVisualizer: () => null }));
vi.mock('../avatar/ConversationPanel', () => ({ ConversationPanel: () => null }));
vi.mock('../conversation/ConversationView', () => ({ ConversationView: () => null }));
vi.mock('../ReviewBand', () => ({ ReviewBand: () => null }));
vi.mock('../BiometricStatus', () => ({ BiometricStatus: () => null }));

import { Shell } from './Shell';

let phone = true;
let heard: ((e: { matches: boolean }) => void)[] = [];
const mounted = vi.fn();
const gone = vi.fn();
const realMatch = window.matchMedia;
beforeAll(() => {
  if (!('ResizeObserver' in globalThis)) (globalThis as any).ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
});
beforeEach(() => {
  phone = true; heard = []; mounted.mockClear(); gone.mockClear();
  window.matchMedia = ((q: string) => ({ get matches() { return phone && q.includes('max-width: 767px'); }, media: q,
    addEventListener: (_: string, f: any) => { if (q.includes('767px')) heard.push(f); }, removeEventListener: () => undefined,
  })) as unknown as typeof window.matchMedia;
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, json: async () => ({}) })));
});
afterEach(() => { window.matchMedia = realMatch; vi.unstubAllGlobals(); document.documentElement.removeAttribute('data-appearance'); });

const turn = (to: boolean) => act(() => { phone = to; heard.forEach(f => f({ matches: to })); });

function MadeUpPage() {
  const [draft, setDraft] = useState('');
  useEffect(() => { mounted(); return () => { gone(); }; }, []);
  return (
    <form>
      <textarea aria-label="a draft" value={draft} onChange={e => setDraft(e.target.value)} />
      <input aria-label="kept by the box alone" />
      <p data-testid="so-far">{draft.length} letters</p>
    </form>
  );
}

describe('the page under the shell (G194, FU-3582)', () => {
  it.each(['light', 'dark'])('is one mounted page across the line, both ways: nothing typed is lost (%s)', theme => {
    document.documentElement.setAttribute('data-appearance', theme);
    render(<MemoryRouter><Shell>{() => <MadeUpPage />}</Shell></MemoryRouter>);
    const draft = screen.getByLabelText('a draft') as HTMLTextAreaElement;
    fireEvent.change(draft, { target: { value: 'half a sentence' } });
    (screen.getByLabelText('kept by the box alone') as HTMLInputElement).value = 'and this';
    act(() => draft.focus());
    draft.scrollTop = 7;
    for (const to of [false, true, false]) {
      turn(to);
      expect(!!screen.queryByTestId('made-up-dock')).toBe(!to);          // the other tree is drawn
      expect(document.querySelectorAll('main')).toHaveLength(1);
      expect(document.querySelector('main')!.contains(draft)).toBe(true);
      expect(screen.getByLabelText('a draft')).toBe(draft);
      expect(draft.value).toBe('half a sentence');
      expect((screen.getByLabelText('kept by the box alone') as HTMLInputElement).value).toBe('and this');
      expect(screen.getByTestId('so-far').textContent).toBe('15 letters');
      expect(document.activeElement).toBe(draft);
      expect(draft.scrollTop).toBe(7);
    }
    expect(mounted).toHaveBeenCalledTimes(1);
    expect(gone).not.toHaveBeenCalled();
  });
});
