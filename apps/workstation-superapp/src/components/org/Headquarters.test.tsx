// W2211 (merged round G28; P9.11) - the headquarters: the rendered test clicks every room of the plan, and each lands on
// a route that answers or says "not built"; the list view is always drawn; reduced motion is honoured.
import { fireEvent, render, screen, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { Headquarters, ROOMS } from './Headquarters';

function page() {
  return (
    <MemoryRouter initialEntries={['/hq']}>
      <Routes>
        {/* the routes are made with createElement: App.tsx stays the one file of src/ that writes a route element */}
        {React.createElement(Route, { path: '/hq', element: <Headquarters vsbId="vsb-a" /> })}
        {ROOMS.filter(r => r.to).map(r => React.createElement(Route, { key: r.id, path: r.to as string, element: <p>landed at {r.to}</p> }))}
      </Routes>
    </MemoryRouter>
  );
}

describe('the headquarters (W2211)', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: '',
      json: async () => ({ records: [{ record_id: 'kr-aaaaaaaaaaaa', title: 'Made-up opening SOP', kind: 'sop' }] }) }) as unknown as Response));
  });
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W2211 every room of the plan lands on a route that answers, or says it is not built', async () => {
    expect(ROOMS.length).toBe(10);
    for (const r of ROOMS) {
      const { unmount } = render(page());
      const plan = await screen.findByTestId('hq-plan');
      const el = plan.querySelector(`[data-room="${r.id}"]`) as HTMLElement;
      expect(el).toBeTruthy();
      if (r.to) {
        fireEvent.click(el);
        expect(await screen.findByText(`landed at ${r.to}`)).toBeTruthy();
      } else {
        expect(el.textContent).toMatch(/not built|navigation only|viewer, below/);
      }
      unmount();
    }
  });

  it('W2211 draws the list view always, and the library is an index of the records only', async () => {
    render(page());
    const list = await screen.findByTestId('hq-list');
    expect(list.querySelectorAll('li').length).toBe(ROOMS.length);
    expect(await within(screen.getByTestId('hq-library')).findByText(/Made-up opening SOP/)).toBeTruthy();
    expect(within(screen.getByTestId('hq-studios')).getByText(/simulated, not training certification/, { selector: '[data-testid="model-simulated"]' })).toBeTruthy();
    expect(screen.getByTestId('hq-library').querySelector('button, input, textarea')).toBeNull();
  });

  it('W2212 (review 2) where WebGL is absent the studio shows each part with its SOP record\'s text', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: true, status: 200, statusText: '',
      json: async () => (String(url).endsWith('/knowledge')
        ? { records: [{ record_id: 'kr-aaaaaaaaaaaa', title: 'Made-up opening SOP', kind: 'sop' }] }
        : { record_id: 'kr-aaaaaaaaaaaa', title: 'Made-up opening SOP', kind: 'sop', body: 'Made-up step one: check the guard.' }) }) as unknown as Response));
    render(page());
    const fb = await screen.findByTestId('model-fallback');
    expect(await within(fb).findByText('Made-up step one: check the guard.')).toBeTruthy();
    expect(within(fb).getByText(/Made-up opening SOP/)).toBeTruthy();
  });

  it('W2211 honours reduced motion', async () => {
    vi.stubGlobal('matchMedia', (q: string) => ({ matches: q.includes('reduce'), media: q, addEventListener() {}, removeEventListener() {} }));
    window.matchMedia = (globalThis as unknown as { matchMedia: typeof window.matchMedia }).matchMedia;
    render(page());
    expect((await screen.findByTestId('headquarters')).getAttribute('data-motion')).toBe('reduced');
  });
});
