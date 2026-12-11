// W2404 (merged round D03, P11.8) - THE SHARED COMPONENTS SAY THEIR STATE IN WORDS, FROM TOKENS, AND KEEP EVERY CALLER.
// Rendered from packages/ui itself (no page): each of the ten states draws its word and its icon, a role where it
// changes, and Unavailable draws no number (its props refuse a count: the tsc check below fails the frontend job if they
// stop refusing it); a toast is said in the one live region, with the <Toaster /> mounted and without it; Button and
// Badge draw every name a caller uses in its token classes, an unknown name neutral and said in the console, and a
// page's own colour class wins over the variant's (FU-2239).
import { act, fireEvent, render, screen, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import {
  BADGE_COLORS, BUTTON_VARIANTS, Badge, Blocked, Button, Card, Denied, Empty, ErrorState, Loading, PendingReview,
  Refreshing, STATE_WORDS, Simulated, Stale, TOAST_MS, Toaster, Unavailable, toast,
} from '@workstation/ui';

const STATES: Array<[string, React.FC<{ children?: React.ReactNode }>, string, string | null, string]> = [
  // kind, component, word, role, token class
  ['loading', Loading, 'Loading', 'status', 'text-ink-muted'],
  ['refreshing', Refreshing, 'Refreshing', 'status', 'text-ink-muted'],
  ['empty', Empty, 'None yet', null, 'text-ink-muted'],
  ['unavailable', Unavailable, 'Unavailable', null, 'text-unavailable'],
  ['denied', Denied, 'Not open to you', null, 'text-warn'],
  ['simulated', Simulated, 'Simulated', null, 'text-simulated'],
  ['stale', Stale, 'Not current', null, 'text-warn'],
  ['pending-review', PendingReview, 'Waiting for review', 'status', 'text-info'],
  ['blocked', Blocked, 'Blocked', null, 'text-danger'],
  ['error', ErrorState, 'Failed', 'alert', 'text-danger'],
];

afterEach(() => { vi.useRealTimers(); });

describe('the state set (W2404 V1)', () => {
  it('draws each state with its word, its icon, its token colour and its role, and the page\'s sentence after the word', () => {
    for (const [kind, State, word, role, tone] of STATES) {
      const { container, unmount } = render(<State>the page's own sentence</State>);
      const el = container.querySelector(`[data-state="${kind}"]`)!;
      expect([kind, el.textContent]).toEqual([kind, `${word} the page's own sentence`]);
      expect(STATE_WORDS[kind as keyof typeof STATE_WORDS]).toBe(word);
      expect([kind, el.getAttribute('role')]).toEqual([kind, role]);
      expect([kind, el.className.split(' ').includes(tone)]).toEqual([kind, true]);
      const icon = el.querySelector('svg')!;
      expect([kind, icon.getAttribute('aria-hidden')]).toEqual([kind, 'true']);
      //  nothing moves but the spinner of real work
      expect([kind, icon.getAttribute('class')?.includes('animate-spin') ?? false]).toEqual([kind, kind === 'loading']);
      unmount();
    }
  });

  it('says the word alone when the page gives no sentence: no reason is invented', () => {
    for (const [kind, State, word] of STATES) {
      const { container, unmount } = render(<State />);
      expect([kind, container.textContent]).toEqual([kind, word]);
      unmount();
    }
  });

  it('never draws a number for Unavailable, and Empty is another state', () => {
    const { container } = render(<Unavailable {...({ count: 0, value: 3 } as object)}>{0 as unknown as string}</Unavailable>);
    expect(container.textContent).toBe('Unavailable');
    expect(container.textContent).not.toMatch(/\d/);
    expect(container.querySelector('[count], [value]')).toBeNull();
    const { container: empty } = render(<Empty>No entries have been made.</Empty>);
    expect(empty.querySelector('[data-state="empty"]')!.textContent).toBe('None yet No entries have been made.');
    //  the type refuses a count: tsc --noEmit (the frontend job) fails if this line stops being an error
    // @ts-expect-error - an unavailable thing has no count
    const refused = <Unavailable count={0} />;
    expect(refused.props.count).toBe(0);
  });
});

describe('the toaster (W2404 V2)', () => {
  it('says a toast in one live region when no <Toaster /> is mounted, at the page\'s case, dismissible, gone after 5 s', () => {
    vi.useFakeTimers();
    act(() => { toast('Copy failed — clipboard unavailable'); });
    const host = document.body.querySelector('[data-ws-toast-fallback]')!;
    const region = host.querySelector('[data-testid="toast-region"]') as HTMLElement;
    expect(region.getAttribute('role')).toBe('status');
    expect(region.getAttribute('aria-live')).toBe('polite');
    expect(region.textContent).toContain('Copy failed — clipboard unavailable');
    expect(region.querySelector('[data-workstation-toast]')!.className).toContain('text-sm');
    expect(region.querySelector('[data-workstation-toast]')!.className).not.toContain('uppercase');
    expect(document.body.querySelectorAll('[style]').length).toBe(0);   // nothing styled by hand
    act(() => { toast('A second message'); });
    act(() => { fireEvent.click(within(region).getAllByRole('button', { name: 'Dismiss this message' })[0]); });
    expect(region.textContent).not.toContain('Copy failed');
    expect(region.textContent).toContain('A second message');
    act(() => { vi.advanceTimersByTime(TOAST_MS + 10); });
    expect(region.querySelectorAll('[data-workstation-toast]').length).toBe(0);
  });

  it('says a toast in the mounted <Toaster />\'s region, and the fallback region stays silent while it is mounted', () => {
    render(<Toaster />);
    act(() => { toast('Sovereign approval recorded for cr-1 — on the change\'s audit trail'); });
    const regions = Array.from(document.body.querySelectorAll('[data-testid="toast-region"]'));
    const said = regions.filter(r => (r.textContent ?? '').includes('Sovereign approval recorded'));
    expect(said.length).toBe(1);
    expect(said[0].closest('[data-ws-toast-fallback]')).toBeNull();
    //  review 1 of D03: one live region in the page - the fallback made by the first test is not drawn at all now
    expect(document.body.querySelectorAll('[aria-live]').length).toBe(1);
  });
});

describe('Button, Card and Badge (W2404 V4)', () => {
  const BUTTON: Record<string, string[]> = {
    primary: ['bg-accent', 'text-accent-ink'], secondary: ['bg-surface-raised', 'text-ink'],
    outline: ['border-strong', 'text-ink-muted'], ghost: ['bg-transparent', 'text-ink-muted'],
  };
  const BADGE: Record<string, string> = {
    aura: 'text-accent', highlight: 'text-warn', vital: 'text-danger', 'emerald-500': 'text-ok', sovereign: 'text-ink',
    slate: 'text-unavailable', 'slate-500': 'text-unavailable', 'slate-800': 'text-unavailable',
  };

  it('draws every variant and colour a caller uses in its token classes, and nothing scales on hover', () => {
    expect(Object.keys(BUTTON_VARIANTS).sort()).toEqual(Object.keys(BUTTON).sort());
    expect(Object.keys(BADGE_COLORS).sort()).toEqual(Object.keys(BADGE).sort());
    for (const [variant, classes] of Object.entries(BUTTON)) {
      const { getByRole, unmount } = render(<Button variant={variant as keyof typeof BUTTON_VARIANTS}>Go</Button>);
      const cls = getByRole('button', { name: 'Go' }).className.split(' ');
      for (const c of classes) expect([variant, c, cls.includes(c)]).toEqual([variant, c, true]);
      expect(cls.some(c => c.includes('scale'))).toBe(false);
      unmount();
    }
    for (const [color, cls] of Object.entries(BADGE)) {
      const { getByText, unmount } = render(<Badge color={color} title="said">Shown</Badge>);
      const el = getByText('Shown');
      expect([color, el.className.split(' ').includes(cls)]).toEqual([color, true]);
      expect(el.className.split(' ')).toContain('text-xs');
      expect(el.getAttribute('title')).toBe('said');   // W493: the title reaches the element
      unmount();
    }
  });

  it('draws an unknown name in the neutral style and says so in the console', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const { getByText } = render(<Badge color="no-such-colour">Odd</Badge>);
    expect(getByText('Odd').className.split(' ')).toContain('text-unavailable');
    expect(getByText('Odd').className.split(' ')).not.toContain('text-accent');
    expect(warn).toHaveBeenCalledWith(expect.stringContaining('Badge: color "no-such-colour" is not one of its names'));
  });

  it('lets a page\'s own colour classes win over the variant\'s (FU-2239), and passes the element\'s own props on', () => {
    const onClick = vi.fn();
    render(<Button className="flex items-center gap-1.5 bg-slate-900 text-aura text-[10px]" aria-label="Register a made-up agent" onClick={onClick}>Register</Button>);
    const cls = screen.getByRole('button', { name: 'Register a made-up agent' }).className.split(' ');
    expect(cls).toEqual(expect.arrayContaining(['bg-slate-900', 'text-aura', 'text-[10px]']));
    expect(cls).not.toContain('bg-accent');
    expect(cls).not.toContain('text-accent-ink');
    fireEvent.click(screen.getByRole('button', { name: 'Register a made-up agent' }));
    expect(onClick).toHaveBeenCalledTimes(1);
    //  review 1 of D03: a Card keeps its own surface and border and the page's classes follow them (as before the round),
    //  so a page's tint no longer replaces the surface its words were measured on
    const { container } = render(<Card aria-label="a card" className="bg-aura/5 border-slate-700">x</Card>);
    const card = container.querySelector('[aria-label="a card"]')!;
    expect(card.className).toBe('p-8 rounded-3xl bg-slate-900/40 border border-slate-800 backdrop-blur-sm bg-aura/5 border-slate-700');
  });
});
