// W1787 (merged round M38, P5.2) - A LISTING MADE FROM AN ENTITY'S DELIVERABLE, rendered against the routes' own answers.
//
// LivingMarketplace.price.fixture.json is captured by scripts/round_tools/captures/w1787_capture.py: a made-up entity's
// two deliverables listed from it on a fresh store, one with a declared cost of 60 WST and one with none. The server
// reads each one's price on every read (the declared cost by the ruled formula); the page draws the server's own
// sentence for it, offers no price box for it, and sends no price when it is saved. The catalogue answers as
// LivingMarketplace.fixture.json captured it.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import catalogue from './LivingMarketplace.fixture.json';
import captured from './LivingMarketplace.price.fixture.json';
import { LivingMarketplace } from './LivingMarketplace';

type Answer = { url: string; status: number; body: any };
type Sent = { url: string; method: string; body: any };

function serve(): Sent[] {
  const sent: Sent[] = [];
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    if (url !== '/api/v1/catalog/products') throw new Error(`not served here: ${url}`);
    return { status: catalogue.catalog.status, data: catalogue.catalog.body };
  });
  const byUrl: Record<string, Answer> = {
    [captured.listings.url]: captured.listings as Answer,
    [captured.priced_detail.url]: captured.priced_detail as Answer,
    [captured.unpriced_detail.url]: captured.unpriced_detail as Answer,
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { method?: string; body?: string }) => {
    const method = init?.method ?? 'GET';
    sent.push({ url, method, body: init?.body ? JSON.parse(init.body) : undefined });
    const a = byUrl[url];                       // a save answers the listing as read (the server's own answer)
    if (!a) return { ok: false, status: 404, statusText: 'not served', json: async () => ({ detail: 'not served' }) };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body };
  }));
  return sent;
}

const fromEntity = () => (captured.listings.body as any[]).filter(l => l.source_deliverable_id);
const card = (name: string) => screen.getByText(name).closest('div.p-4') as HTMLElement;

describe('LivingMarketplace, a listing made from an entity\'s deliverable, rendered', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('draws each one\'s price as the server read it: the priced one can be bought, the other says why it cannot', async () => {
    serve();
    render(<MemoryRouter><LivingMarketplace /></MemoryRouter>);
    const [priced, unpriced] = [fromEntity().find(l => l.priced), fromEntity().find(l => !l.priced)];
    expect(priced.price_wst).toBe(100);
    expect(unpriced.price_says.startsWith('not priced: its cost is not declared')).toBe(true);
    await waitFor(() => expect(screen.getAllByTestId('listing-price-read').length).toBe(2));
    expect(within(card(priced.name)).getByTestId('listing-price-read').textContent).toBe(priced.price_says);
    expect(within(card(priced.name)).getByText(`${priced.price_wst.toLocaleString()} WST`)).toBeTruthy();
    expect(within(card(priced.name)).getByText('Purchase')).toBeTruthy();
    expect(within(card(unpriced.name)).getByTestId('listing-price-read').textContent).toBe(unpriced.price_says);
    expect(within(card(unpriced.name)).getByTestId('listing-unpriced').getAttribute('title')).toBe(unpriced.price_basis);
    expect(within(card(unpriced.name)).queryByText('Purchase')).toBeNull();
  });

  it('the drawer shows the server\'s basis in place of a price box, and a save sends no price', async () => {
    const sent = serve();
    render(<MemoryRouter><LivingMarketplace /></MemoryRouter>);
    const unpriced = fromEntity().find(l => !l.priced);
    await waitFor(() => expect(screen.getAllByTestId('listing-price-read').length).toBe(2));
    fireEvent.click(card(unpriced.name));
    await waitFor(() => expect(screen.getByTestId('drawer-price-read').textContent).toBe(captured.unpriced_detail.body.price_basis));
    expect(screen.queryByLabelText('listing price')).toBeNull();
    fireEvent.click(screen.getByText('Save'));
    await waitFor(() => expect(sent.some(s => s.method === 'PATCH')).toBe(true));
    const patch = sent.find(s => s.method === 'PATCH') as Sent;
    expect(Object.keys(patch.body).sort()).toEqual(['description', 'name']);
  });

  it('a hand price on such a listing is refused by the server, naming the rule', () => {
    expect(captured.hand_price.status).toBe(409);
    expect(String(captured.hand_price.body.detail)).toContain('it is never typed (P5.2)');
  });

  it('G168 a saved listing the screen could not assess says it is held and that nothing was assessed', async () => {
    serve();
    render(<MemoryRouter><LivingMarketplace /></MemoryRouter>);
    const unpriced = fromEntity().find(l => !l.priced);
    await waitFor(() => expect(screen.getAllByTestId('listing-price-read').length).toBe(2));
    fireEvent.click(card(unpriced.name));
    await screen.findByTestId('drawer-price-read');
    const before = globalThis.fetch;
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { method?: string }) => (init?.method === 'PATCH'
      ? { ok: true, status: 200, statusText: '', json: async () => ({ ...captured.unpriced_detail.body, status: 'held',
        compliance: { overall: 'error', error: 'made-up: the rules file is torn' } }) } as unknown as Response : before(url, init as RequestInit))));
    fireEvent.click(screen.getByText('Save'));
    await waitFor(() => expect(screen.getByTestId('held-reason').textContent).toContain('nothing about this listing was assessed, so it is held off the marketplace'));
    await waitFor(() => expect(screen.getByTestId('screen-error').textContent).toBe(
      'The screen could not run: made-up: the rules file is torn — nothing about this listing was assessed, and it is held.'));
  });
});
