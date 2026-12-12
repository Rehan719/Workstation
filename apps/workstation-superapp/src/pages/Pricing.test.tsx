// W1785 (merged round M34, P5.2; FU-1976) - THE PRICING PAGE, rendered against the routes' own answers.
//
// Pricing.fixture.json is captured by scripts/round_tools/captures/w1785_capture.py: a made-up founder's and a made-up
// administrator's answers from GET /api/v1/pricing/terms, /estimate and /would-bill on a fresh store. Every sentence
// and amount the page draws is a field of those answers; the founder's page shows no operating figure, and the
// would-bill view, drawn only for the administrator, says HYPOTHETICAL in the server's own word.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Pricing.fixture.json';
import { Pricing } from './Pricing';

type Answer = { url: string; status: number; body: any };

//  each read answers what its route answered; what was asked is kept
function serve(map: Record<string, Answer>) {
  const sent: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    sent.push(url);
    const a = map[url];
    if (!a) return { ok: false, status: 404, statusText: 'not served', json: async () => ({ detail: 'not served' }) };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body };
  }));
  return sent;
}
const byUrl = (...as: Answer[]) => Object.fromEntries(as.map(a => [a.url, a]));

describe('Pricing, the commercial terms from the backend, rendered', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('the founder: QEP and every Domain by name in the server words, their own terms, and no operating figure', async () => {
    const t = captured.founder_terms.body;
    const sent = serve(byUrl(captured.founder_terms, captured.founder_estimate, captured.founder_estimate_nd,
                             captured.founder_usage));
    render(<Pricing />);
    await waitFor(() => expect(screen.getAllByTestId('pricing-free-item').length).toBe(1 + t.free_always.domains.length));
    expect(screen.getAllByTestId('pricing-free-item').map(e => e.textContent)).toEqual(
      [t.free_always.qep, ...t.free_always.domains].map((f: any) => `${f.name} · ${f.said}`));
    expect(screen.getByTestId('pricing-entities-says').textContent).toBe(t.entities_says);
    expect(screen.getAllByTestId('pricing-entity-means').map(e => e.textContent)).toEqual(t.entities[0].means);
    expect(screen.getByTestId('pricing-nothing-charged').textContent).toBe(t.nothing_is_charged);
    expect(screen.getAllByTestId('pricing-gate').length).toBe(t.conditions_before_any_charge.length);
    expect(screen.queryByTestId('pricing-operating-offer')).toBeNull();
    expect(screen.getByTestId('pricing-operating-withheld').textContent).toBe(t.operating_offer_says);
    await waitFor(() => expect(screen.getByTestId('pricing-estimate-price').textContent).toBe(
      captured.founder_estimate.body.generation.said.price));
    await waitFor(() => expect(screen.getByTestId('pricing-usage-said').textContent).toBe(captured.founder_usage.body.said));
    expect(screen.getByTestId('pricing-usage-allowance').textContent).toBe(captured.founder_usage.body.allowance_says);
    expect(screen.queryByTestId('pricing-would-bill')).toBeNull();
    expect(sent).not.toContain('/api/v1/pricing/would-bill');
  });

  it('the estimator asks again for an entity that distributes nothing, and draws the server waiver', async () => {
    const nd = captured.founder_estimate_nd.body;
    serve(byUrl(captured.founder_terms, captured.founder_estimate, captured.founder_estimate_nd));
    render(<Pricing />);
    await waitFor(() => expect(screen.getByTestId('pricing-estimate-price')).toBeTruthy());
    fireEvent.click(screen.getByTestId('pricing-estimate-commercial'));
    fireEvent.click(screen.getByTestId('pricing-estimate-distributing'));
    await waitFor(() => expect(screen.getByTestId('pricing-estimate-waived').textContent).toBe(nd.generation.said.waived));
    expect(screen.getByTestId('pricing-estimate-not-charged').textContent).toBe(nd.generation.said.not_charged);
  });

  it('an earlier description\'s estimate that lands after the latest is not drawn over it', async () => {
    const nd = captured.founder_estimate_nd.body;
    const first = captured.founder_estimate;
    let release: () => void = () => {};
    const held = new Promise<void>(r => { release = r; });
    const map = byUrl(captured.founder_terms, captured.founder_estimate_nd);
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (url === first.url) {
        await held;                                    //  the first description's answer lands last
        return { ok: true, status: first.status, statusText: '', json: async () => first.body };
      }
      const a = map[url];
      if (!a) return { ok: false, status: 404, statusText: 'not served', json: async () => ({ detail: 'not served' }) };
      return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body };
    }));
    render(<Pricing />);
    fireEvent.click(screen.getByTestId('pricing-estimate-commercial'));
    fireEvent.click(screen.getByTestId('pricing-estimate-distributing'));
    await waitFor(() => expect(screen.getByTestId('pricing-estimate-waived').textContent).toBe(nd.generation.said.waived));
    release();
    await new Promise(r => setTimeout(r, 20));
    expect(screen.getByTestId('pricing-estimate-waived').textContent).toBe(nd.generation.said.waived);
    expect(screen.getByTestId('pricing-estimate-price').textContent).toBe(nd.generation.said.price);
  });

  it('the administrator: the operating offer as the server labels it, and the would-bill view in its own word', async () => {
    const a = captured.admin_terms.body;
    const w = captured.admin_would_bill.body;
    serve(byUrl(captured.admin_terms, captured.admin_would_bill, captured.founder_estimate));
    render(<Pricing />);
    await waitFor(() => expect(screen.getByTestId('pricing-operating-shown-as').textContent).toBe(a.operating_offer.shown_as));
    expect(screen.getAllByTestId('pricing-operating-quote').map(e => e.textContent)).toEqual(
      a.operating_offer.offers.map((o: any) => o.said.price));
    await waitFor(() => expect(screen.getByTestId('pricing-would-bill-label').textContent).toBe(w.label));
    expect(w.label).toBe('HYPOTHETICAL');
    expect(screen.getByTestId('pricing-would-bill-says').textContent).toBe(w.says);
    expect(screen.getAllByTestId('pricing-would-bill-row').length).toBe(w.entities.length);
    expect(screen.queryByTestId('pricing-would-bill-partial')).toBeNull();
  });

  it('a would-bill list the server says is truncated is drawn as a partial list', async () => {
    const w = { ...captured.admin_would_bill.body, truncated: true, entities_total: 523, next_page:
      '/api/v1/pricing/would-bill?offset=500&limit=500', page_says: 'PARTIAL LIST: entities 1-1 of 523 listed' };
    serve(byUrl(captured.admin_terms, { ...captured.admin_would_bill, body: w }, captured.founder_estimate));
    render(<Pricing />);
    await waitFor(() => expect(screen.getByTestId('pricing-would-bill-partial').textContent).toContain('Partial list'));
    expect(screen.getByTestId('pricing-would-bill-partial').textContent).toContain('523');
    expect(screen.getByTestId('pricing-would-bill-partial').textContent).toContain(w.page_says);
    expect(screen.getAllByTestId('pricing-would-bill-row').length).toBe(w.entities.length);
  });

  it('terms that are held or cannot be read are said in the server words, and nothing else is drawn', async () => {
    serve({ '/api/v1/pricing/terms': { url: '/api/v1/pricing/terms', status: 423, body: { detail: 'held, as the server says' } } });
    render(<Pricing />);
    await waitFor(() => expect(screen.getByTestId('pricing-terms-error').textContent).toContain('held, as the server says'));
    expect(screen.queryByTestId('pricing-free-always')).toBeNull();
  });
});
