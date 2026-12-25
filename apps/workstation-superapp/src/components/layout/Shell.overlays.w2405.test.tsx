// W2405 (merged round D03, P11.9) and W2404 (P11.8) - THE SHELL'S OVERLAYS ARE THE SHARED DIALOG, AND ITS OUTPUT COLUMN
// IS THE ONE CONVERSATION VIEW. The real Shell, Header and palette are mounted; the avatar's session is a made-up value
// and the shell's other panels and hooks are stand-ins (no request is made; jsdom has no showModal: the Dialog opens by
// its attribute). For each of the four overlays - the palette, the header's assistant, the phone's menu drawer and its
// Output sheet - opened by its trigger: focus is inside it, Tab stays inside it, Escape closes it and focus is back on
// the trigger (the Output sheet, since review 1 of D03, is not modal: the composer below it stays usable). In Arabic (dir=rtl) the menu drawer opens at the right. On a desktop the Output column says, under each
// reply, who served it.
import { act, fireEvent, render, screen, within } from '@testing-library/react';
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

const mount = () => render(<MemoryRouter><Shell>{() => <p>a made-up page</p>}</Shell></MemoryRouter>);
const tab = () => fireEvent.keyDown(document.activeElement ?? document.body, { key: 'Tab' });

function holdsFocus(dialog: HTMLElement, trigger: HTMLElement) {
  expect(dialog.tagName).toBe('DIALOG');
  expect(dialog.contains(document.activeElement)).toBe(true);
  for (let i = 0; i < 6; i += 1) { tab(); expect(dialog.contains(document.activeElement)).toBe(true); }
  act(() => { fireEvent.keyDown(document.activeElement!, { key: 'Escape' }); });
  expect(document.body.contains(dialog)).toBe(false);
  expect(document.activeElement).toBe(trigger);
}

describe('the shell\'s four overlays (W2405 V1, V3)', () => {
  it('the phone\'s menu drawer: opened by Menu, focus in and kept in, Escape closes it, focus back on Menu', () => {
    phone = true;
    mount();
    const menu = screen.getByRole('button', { name: '☰ Menu' });
    menu.focus();
    fireEvent.click(menu);
    const drawer = screen.getByRole('dialog', { name: 'Menu' });
    expect(drawer.getAttribute('data-edge')).toBe('left');
    expect(within(drawer).getByRole('navigation', { name: 'made-up navigation' })).toBeInTheDocument();
    expect(within(drawer).getByTestId('mobile-nav-drawer')).toBeInTheDocument();
    holdsFocus(drawer, menu);
  });

  it('the phone\'s Output sheet: not modal - focus in and Tab kept in, the composer below stays usable; Escape inside closes it, focus back on Output', () => {
    phone = true;
    mount();
    const out = screen.getByRole('button', { name: 'Output (2)' });
    out.focus();
    fireEvent.click(out);
    const sheet = screen.getByRole('dialog', { name: 'Output' });
    expect(sheet.getAttribute('data-edge')).toBe('bottom');
    expect(sheet.getAttribute('data-modal')).toBe('false');
    expect(sheet.getAttribute('aria-modal')).toBeNull();
    expect(sheet.className).toContain('bottom-24');                  // above the footer, as it was
    expect(within(sheet).getByText('structured floor — not model analysis')).toBeInTheDocument();
    //  G79 (FU-3029, P11.9: tab never leaves an open dialog) - focus moved in as it opened, and Tab and Shift+Tab stay in
    expect(sheet.getAttribute('data-holds-tab')).toBe('true');
    expect(sheet.contains(document.activeElement)).toBe(true);
    //  jsdom moves no focus on a Tab by itself, so each Tab is read as taken by the sheet (its default prevented: the
    //  browser's own move out is cancelled) and focus as still inside it
    for (let i = 0; i < 6; i += 1) {
      expect(fireEvent.keyDown(document.activeElement!, { key: 'Tab' })).toBe(false);
      expect(sheet.contains(document.activeElement)).toBe(true);
    }
    for (let i = 0; i < 3; i += 1) {
      expect(fireEvent.keyDown(document.activeElement!, { key: 'Tab', shiftKey: true })).toBe(false);
      expect(sheet.contains(document.activeElement)).toBe(true);
    }
    const composer = screen.getAllByRole('textbox').find(el => !sheet.contains(el))!;
    composer.focus();
    expect(document.activeElement).toBe(composer);
    expect(composer.closest('[inert]')).toBeNull();
    expect(screen.getByRole('dialog', { name: 'Output' })).toBe(sheet);   // still open while the person types
    const inner = within(sheet).getByTestId('mobile-output-sheet');
    inner.tabIndex = -1;                                              // the person moves into the sheet
    inner.focus();
    act(() => { fireEvent.keyDown(inner, { key: 'Escape' }); });
    expect(document.body.contains(sheet)).toBe(false);
    expect(document.activeElement).toBe(out);
  });

  it('in Arabic or Urdu (dir=rtl) the menu drawer opens at the right', () => {
    phone = true;
    document.documentElement.setAttribute('dir', 'rtl');
    mount();
    fireEvent.click(screen.getByRole('button', { name: '☰ Menu' }));
    expect(screen.getByRole('dialog', { name: 'Menu' }).getAttribute('data-edge')).toBe('right');
  });

  it('the header\'s assistant: opened by its button, focus in and kept in, Escape closes it, focus back on the button', () => {
    phone = false;
    mount();
    const toggle = screen.getByRole('button', { name: 'Toggle Sovereign Assistant' });
    toggle.focus();
    fireEvent.click(toggle);
    const pop = screen.getByRole('dialog', { name: 'Sovereign Assistant' });
    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    holdsFocus(pop, toggle);
  });

  it('the palette: opened by Ctrl+K, focus in its field and kept in, Escape closes it, focus back where it was', () => {
    phone = false;
    mount();
    const before = screen.getByRole('button', { name: 'Toggle Sovereign Assistant' });
    before.focus();
    act(() => { fireEvent.keyDown(document, { key: 'k', ctrlKey: true }); });
    const pal = screen.getByRole('dialog', { name: 'Find a page' });
    expect(document.activeElement).toBe(within(pal).getByRole('combobox'));
    holdsFocus(pal, before);
  });

  it('the palette is a light menu: a click on its shade closes it and focus goes back (review 1 of D03)', () => {
    phone = false;
    mount();
    const before = screen.getByRole('button', { name: 'Toggle Sovereign Assistant' });
    before.focus();
    act(() => { fireEvent.keyDown(document, { key: 'k', ctrlKey: true }); });
    const pal = screen.getByRole('dialog', { name: 'Find a page' });
    act(() => { fireEvent.mouseDown(within(pal).getByTestId('dialog-backdrop')); });
    expect(screen.queryByRole('dialog', { name: 'Find a page' })).toBeNull();
    expect(document.activeElement).toBe(before);
  });

  it('on a desktop, the Output column is the one conversation view: each reply says who served it (W2404 V3)', () => {
    phone = false;
    mount();
    const out = screen.getByTestId('sovereign-output');
    expect(within(out).getByText('structured floor — not model analysis')).toBeInTheDocument();
    expect(within(out).getByTestId('avatar-send-error').textContent).toBe('The avatar did not answer: the server could not be reached.');
  });
});
