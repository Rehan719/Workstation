// G62b (FU-2169, P5.1) - the Cockpit's terms and usage panel and the Genesis panel's free list, rendered against
// answers in the shapes GET /api/v1/pricing/terms and /pricing/usage/{vsb_id} give (agentic_core/api/pricing.py).
// Every sentence drawn is a field of an answer; the made-up sentences below are the test's own, so a typed sentence
// on the page could not pass. Every name is made up.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { CockpitTerms } from './CockpitTerms';
import { GenesisFreeList } from './GenesisFreeList';

const TERMS = '/api/v1/pricing/terms';
const VSB = 'vsb-g62b00000a';
const FREE = { name: 'G62b made-up platform', free: true, said: 'G62b made-up: free always' };
const terms = {
  free_always: { qep: FREE, domains: [{ name: 'g62b-domain', free: true, said: 'G62b made-up: a domain, free' }],
    heading: 'G62b made-up heading', basis: 'G62b made-up basis' },
  entities: [{ vsb_id: VSB, name: 'G62b Made-up Coop', version: 'v1', says: 'G62b made-up: its terms say this',
    means: ['G62b made-up: what that means'] }],
  entities_says: 'G62b made-up', nothing_is_charged: 'G62b made-up: nothing is charged',
  conditions_before_any_charge: [], operating_offer: null, operating_offer_says: null,
};
const usage = { said: 'G62b made-up: its month of AI work', tally_says: 'G62b made-up tally',
  allowance_says: 'G62b made-up allowance' };

function serve(answers: Record<string, { status: number; body: unknown }>) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(String(url));
    const a = answers[String(url)] ?? { status: 404, body: { detail: 'not served here' } };
    return new Response(JSON.stringify(a.body), { status: a.status, headers: { 'Content-Type': 'application/json' } });
  }));
  return asked;
}

describe('G62b - the Cockpit draws the entity\'s terms and usage; Genesis draws what is always free', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

  it('the Cockpit panel: the entity\'s line of the terms, that nothing is charged, and its usage', async () => {
    const asked = serve({ [TERMS]: { status: 200, body: terms }, [`/api/v1/pricing/usage/${VSB}`]: { status: 200, body: usage } });
    render(<CockpitTerms vsbId={VSB} />);
    await waitFor(() => expect(screen.getByTestId('cockpit-terms-says').textContent).toBe('G62b made-up: its terms say this'));
    expect(screen.getByTestId('cockpit-terms-means').textContent).toBe('G62b made-up: what that means');
    expect(screen.getByTestId('cockpit-terms-nothing-charged').textContent).toBe('G62b made-up: nothing is charged');
    await waitFor(() => expect(screen.getByTestId('pricing-usage-said').textContent).toBe('G62b made-up: its month of AI work'));
    expect(asked).toContain(TERMS);
  });

  it('an entity the terms do not list is said as such; a refusal is said with its reason', async () => {
    serve({ [TERMS]: { status: 200, body: { ...terms, entities: [] } } });
    const { unmount } = render(<CockpitTerms vsbId={VSB} />);
    await waitFor(() => expect(screen.getByTestId('cockpit-terms-not-listed')).toBeTruthy());
    expect(screen.queryByTestId('cockpit-terms-says')).toBeNull();
    unmount();
    vi.unstubAllGlobals();
    serve({ [TERMS]: { status: 503, body: { detail: 'G62b made-up refusal' } } });
    render(<CockpitTerms vsbId={VSB} />);
    await waitFor(() => expect(screen.getByTestId('cockpit-terms-unread').textContent).toContain('G62b made-up refusal'));
  });

  it('the Genesis free list: the heading and each item, in the server\'s words; a failed read draws no list', async () => {
    serve({ [TERMS]: { status: 200, body: terms } });
    const { unmount } = render(<GenesisFreeList />);
    await waitFor(() => expect(screen.getAllByTestId('genesis-free-item').map(i => i.textContent)).toEqual([
      'G62b made-up platform · G62b made-up: free always', 'g62b-domain · G62b made-up: a domain, free']));
    expect(screen.getByTestId('genesis-free-list').querySelector('h4')?.textContent).toBe('G62b made-up heading');
    unmount();
    vi.unstubAllGlobals();
    serve({ [TERMS]: { status: 500, body: { detail: 'x' } } });
    render(<GenesisFreeList />);
    await waitFor(() => expect(screen.getByTestId('genesis-free-unread')).toBeTruthy());
    expect(screen.queryByTestId('genesis-free-list')).toBeNull();
  });
});
