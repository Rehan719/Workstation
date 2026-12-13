// W2406 (merged round G12, D04; P11.11) - THE HEADER CARRIES IDENTITY, PLACE AND ACTIONS, AND NO CONTROL THAT DOES
// NOTHING. The real header is mounted at 1280px and at 375px, on a page of the navigation registry, for a made-up
// signed-in person (the session hook is a stand-in; no request is made but the bell's count, refused here). The
// Active/Rest/Evolution selector and the tagline are gone; the place (section and page) is the registry's; and every
// button the header draws does something a person can see: each is clicked and its effect read.
import { act, fireEvent, render, screen, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { UseAvatarSessionReturn } from '../../hooks/useAvatarSession';

vi.mock('../../lib/useIdentity', () => ({ useIdentity: () => ({ mode: 'authenticated', username: 'made-up-person' }) }));

import { Header } from './Header';
import { OPEN_PALETTE_EVENT } from '../../lib/navRegistry';

const avatar = {
  messages: [], input: '', setInput: () => undefined, sending: false, sendMessage: () => undefined, sendError: null,
} as unknown as UseAvatarSessionReturn;

//  the address the button went to (a test-only element: not a data-testid, as test_w909_ holds every queried testid
//  to one the app declares)
const Where: React.FC = () => <p data-where="">{useLocation().pathname}</p>;
const where = () => document.querySelector('[data-where]')?.textContent;

const mount = (width: number, onFocus?: () => void, at = '/law') => {
  act(() => { (window as any).innerWidth = width; window.dispatchEvent(new Event('resize')); });
  return render(
    <MemoryRouter initialEntries={[at]}>
      <Header avatar={avatar} onFocus={onFocus} />
      <Where />
    </MemoryRouter>,
  );
};

beforeEach(() => {
  //  the bell's count: refused, as for a session the centre does not open for (the bell stays Transparency)
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 423, json: async () => ({ detail: 'held' }) })));
  Element.prototype.scrollIntoView = vi.fn();
});
afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

describe('the header (W2406, P11.11)', () => {
  for (const width of [1280, 375]) {
    it(`at ${width}px: 56px high, the mark and name, the place, no mode selector and no tagline`, () => {
      mount(width);
      const header = screen.getByRole('banner');
      expect(header.className.split(' ')).toContain('h-14');
      expect(within(header).getByText('Workstation')).toBeInTheDocument();
      const place = within(header).getByRole('navigation', { name: 'Where you are' });
      expect(within(place).getByText('Law and care')).toBeInTheDocument();
      expect(within(place).getByText('Law').getAttribute('aria-current')).toBe('page');
      for (const gone of ['Active Mode', 'Rest Mode', 'Evolution Mode']) expect(within(header).queryByTitle(gone)).toBeNull();
      expect(header.textContent).not.toContain('from an idea to a working business');
      expect(header.textContent).not.toContain('v3.0');
    });
  }

  it('says no place on an address the registry does not hold', () => {
    mount(1280, undefined, '/no-such-made-up-page');
    expect(within(screen.getByRole('navigation', { name: 'Where you are' })).queryByRole('listitem')).toBeNull();
  });

  it('every control it draws does something: each is clicked and its effect read', () => {
    const focus = vi.fn();
    const asked = vi.fn();
    window.addEventListener(OPEN_PALETTE_EVENT, asked);
    mount(1280, focus);
    const header = screen.getByRole('banner');
    const effects: Record<string, () => void> = {
      'Find a page': () => expect(asked).toHaveBeenCalledTimes(1),
      'Show technical details': () => expect(screen.getByRole('switch', { name: 'Show technical details' })
        .getAttribute('aria-checked')).toBe('true'),
      'Focus mode': () => expect(focus).toHaveBeenCalledTimes(1),
      'Toggle Sovereign Assistant': () => {
        expect(screen.getByRole('dialog', { name: 'Sovereign Assistant' })).toBeInTheDocument();
        fireEvent.click(screen.getByRole('button', { name: 'Close assistant' }));
      },
      'Constitutional Audit': () => expect(where()).toBe('/audit'),
      'Transparency': () => expect(where()).toBe('/transparency'),
      'Account: made-up-person': () => expect(where()).toBe('/settings'),
    };
    const buttons = () => Array.from(header.querySelectorAll('button'));   // every button the header draws, switches too
    const drawn = buttons().map(b => b.getAttribute('aria-label'));
    expect(drawn.sort()).toEqual(Object.keys(effects).sort());   // no control the list above does not name
    for (const [name, effect] of Object.entries(effects)) {
      const b = buttons().find(x => x.getAttribute('aria-label') === name)!;
      fireEvent.click(b);
      effect();
    }
    window.removeEventListener(OPEN_PALETTE_EVENT, asked);
  });

  it('offers focus mode only when the shell passes it (held with the light theme, H41)', () => {
    mount(1280);
    expect(screen.queryByRole('button', { name: 'Focus mode' })).toBeNull();
  });
});
