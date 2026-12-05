// W2701 (an adviser demo; the Owner, 5 Dec 2026) - the first-run tour closes on its first step's dismissal. The
// tooltip's close button moved the library's continuous tour to its next step; it now ends the tour, marked seen, as
// Skip and Escape do. No step's tooltip flips from the side its step names, so the step on the audit button stays below
// the top bar, never over the Appearance button beside it.
import { act, render, screen } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

//  the tour's library stands in: what is read is what the tour asks of it, and what it does with the library's answer
const joyride = vi.hoisted(() => ({ last: null as null | Record<string, unknown> }));
vi.mock('react-joyride', () => ({ default: (p: Record<string, unknown>) => { joyride.last = p; return <p>stub: tour {p.run ? 'running' : 'closed'}</p>; } }));

import { FirstRunTour, TOUR_SEEN } from './FirstRunTour';

describe('W2701 - the first-run tour', () => {
  afterEach(() => { localStorage.clear(); joyride.last = null; });

  it('closes, marked seen, when its first step is dismissed with the close button', async () => {
    //  the library's own word for that button's act (its ACTIONS.CLOSE), read from the library itself
    const real = await vi.importActual<{ ACTIONS: Record<string, string> }>('react-joyride');
    expect(real.ACTIONS.CLOSE).toBe('close');
    render(<FirstRunTour steps={[{ target: 'body', placement: 'center', content: 'w2701 made-up welcome' },
      { target: 'body', placement: 'center', content: 'w2701 made-up second step' }]} />);
    await screen.findByText('stub: tour running');
    expect(joyride.last!.floaterProps).toEqual({ disableFlip: true });
    const callback = joyride.last!.callback as (d: Record<string, unknown>) => void;
    act(() => callback({ action: real.ACTIONS.CLOSE, status: 'running', type: 'step:after', index: 0, lifecycle: 'complete' }));
    await screen.findByText('stub: tour closed');
    expect(localStorage.getItem(TOUR_SEEN)).toBe('1');
  });

  it('runs on through a step that is moved past with Next', async () => {
    render(<FirstRunTour steps={[{ target: 'body', placement: 'center', content: 'w2701 made-up welcome' }]} />);
    await screen.findByText('stub: tour running');
    const callback = joyride.last!.callback as (d: Record<string, unknown>) => void;
    act(() => callback({ action: 'next', status: 'running', type: 'step:after', index: 0, lifecycle: 'complete' }));
    expect(screen.getByText('stub: tour running')).toBeTruthy();
    expect(localStorage.getItem(TOUR_SEEN)).toBeNull();
  });
});
