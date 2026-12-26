// G44a (P16.23: FU-2749, FU-2815, FU-2849; P16.25: FU-2980) - the representative's work on one mandate, rendered against
// made-up answers in the routes' shapes, each test waiting for the server's words, in light and in dark: an act is sent
// by ids alone; imported material is drawn only inside its fence; nobody is suggested as a reader; a tool that is off
// says so and offers no run; a round trip's every difference shows its disposition.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { chartOf, FinancePart, MandateWork, ProductsPart, ReadersPart, ToolsPart } from './MandateWork';

const MID = 'made-up-mandate';
const base = `/api/v1/migrations/${MID}`;
type Sent = { url: string; method: string; body: unknown };
function serve(routes: Record<string, [number, object]>) {
  const sent: Sent[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, method: init?.method || 'GET', body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const [status, body] = routes[`${init?.method || 'GET'} ${url}`] || [404, { detail: 'made-up: no such route' }];
    return { ok: status < 400, status, statusText: '', headers: new Headers(), json: async () => body,
      blob: async () => new Blob(['made-up']) } as unknown as Response;
  }));
  return sent;
}
const open = (id: string) => {
  const d = screen.getByTestId(id) as HTMLDetailsElement;
  d.open = true;
  fireEvent(d, new Event('toggle'));
};
const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const posts = (s: Sent[]) => s.filter(x => x.method === 'POST');
afterEach(() => { vi.unstubAllGlobals(); delete document.documentElement.dataset.appearance; });

const FINANCE = { finance: { said: 'made-up: records of the past, never money', imports: [{ import_id: 'fin-1', mode: 'full_history',
  made_at: 'x', journals: 2, currencies: ['GBP'], review: 'not reviewed by a professional' }],
runs: [{ run_id: 'rec-1', kind: 'bank', reconciled: false, compared: 2, exceptions: [{ ref: '<b>1200</b>', difference_minor: 1 }], review: 'not reviewed by a professional' }],
proposals: [{ proposal_id: 'mp-1', status: 'proposed', amount_minor: 1250, currency: 'GBP', date: '2026-04-01', rule: 'the same date and amount', final: false, said: '' }] } };

describe('the representative\'s work (G44a)', () => {
  it('nothing is read until a part is opened', () => {
    const sent = serve({});
    render(<MandateWork mid={MID} />);
    expect(sent).toEqual([]);
  });

  //  P16.23 ACCEPT (1), (2) and (3) on this part of the page (G44a review 2)
  it('nothing run says not run in every part, and no part draws a percentage, a score or a progress word', async () => {
    serve({ [`GET ${base}/finance`]: [200, { finance: { said: 'made-up', imports: [], runs: [], proposals: [] } }],
      [`GET ${base}/products`]: [200, { products: { profiles: [], runs: [], roundtrips: [] } }],
      [`GET ${base}/readers`]: [200, { readers: { records: [], members: {}, acts: [] } }],
      [`GET ${base}/tools`]: [200, { tools: { tools: [{ tool: 'changes', off: 'made-up: off' }], label: 'made-up', entities: [],
        activation_waits: null, activation_needs: 'made-up' } }] });
    const { container } = render(<MandateWork mid={MID} />);
    for (const id of ['finance', 'products', 'readers', 'tools']) open(`centre-${id}`);
    for (const id of ['finance-imports', 'finance-runs', 'finance-proposals', 'products-runs', 'products-roundtrips', 'readers-acts']) {
      await waitFor(() => expect(screen.getByTestId(`centre-${id}`).textContent).toMatch(/^Not run: /));
    }
    await waitFor(() => expect(screen.getByTestId('centre-tool-changes').textContent).toContain('off. made-up: off'));
    expect(container.textContent).not.toMatch(/%|per ?cent|progress|score|completeness|ratio\b/i);
    expect(container.querySelector('progress, meter, [role="progressbar"]')).toBeNull();
  });

  for (const theme of ['light', 'dark']) {
    it(`finance: an import names its upload, an exception is fenced, a match is a person's decision (${theme})`, async () => {
      document.documentElement.dataset.appearance = theme;
      const sent = serve({ [`GET ${base}/finance`]: [200, FINANCE],
        [`POST ${base}/finance/import`]: [200, { finance: { import_id: 'fin-2' } }],
        [`POST ${base}/finance/decide`]: [200, { finance: {} }] });
      const { container } = render(<FinancePart mid={MID} />);
      open('centre-finance');
      await waitFor(() => expect(screen.getByTestId('centre-finance-imports').textContent).toContain('not reviewed by a professional'));
      expect(container.querySelector('b')).toBeNull();
      expect(container.querySelector('[data-fenced]')?.textContent).toContain('<b>1200</b>');
      const go = screen.getByTestId('centre-finance-history') as HTMLButtonElement;
      expect(go.disabled).toBe(true);
      type('Upload id', 'up-1'); type('Report profile', 'xero'); type('Currency', 'GBP');
      type('Chart of accounts (code=kind, separated by commas)', '1200=asset, 4000=income');
      fireEvent.click(go);
      await waitFor(() => expect(screen.getByTestId('centre-finance-said').textContent).toContain('fin-2'));
      expect(posts(sent)[0].body).toEqual({ mode: 'full_history', chart: { 1200: 'asset', 4000: 'income' },
        journals_from: { item_id: 'up-1', profile: 'xero', currency: 'GBP' } });
      fireEvent.click(screen.getByTestId('centre-finance-reject-mp-1'));
      await waitFor(() => expect(screen.getByTestId('centre-finance-said').textContent).toContain('Your decision is recorded'));
      expect(posts(sent)[1].body).toEqual({ proposal_id: 'mp-1', decision: 'reject' });
    });

    it(`products: the basis is said, a run names each upload, every difference shows its disposition (${theme})`, async () => {
      document.documentElement.dataset.appearance = theme;
      const sent = serve({ [`GET ${base}/products`]: [200, { products: { profiles: [{ profile: 'xero', product: 'Made-up Books',
        basis: 'from memory; the export shape is unverified', verified: 'not verified against the live service', round_trip: true,
        exports: [{ export: 'contacts', file: 'contacts.csv' }] }], runs: [], roundtrips: [{ id: 'rt-1', profile: 'xero', at: 'x', unaccounted: 0,
        said: 'made-up', exports: [{ export: 'contacts', records: 1, fields_equal: 2, unaccounted: [], differences: [
          { source_ref: '<i>up-1</i>:0:1', field: 'Name', disposition: 'renamed by the profile', line_id: 'l1' }] }] }] } }],
        [`POST ${base}/products/run`]: [409, { detail: 'made-up: the upload is held in quarantine' }],
        [`POST ${base}/products/roundtrip`]: [200, { roundtrip: { said: 'made-up: compared, nothing cut over' } }] });
      const { container } = render(<ProductsPart mid={MID} />);
      open('centre-products');
      await waitFor(() => expect(screen.getByTestId('centre-products-roundtrips').textContent).toContain('renamed by the profile (line l1)'));
      expect(container.querySelector('[data-fenced]')?.textContent).toBe('<i>up-1</i>:0:1');
      fireEvent.change(screen.getByLabelText('Profile'), { target: { value: 'xero' } });
      expect(screen.getByTestId('centre-products-basis').textContent).toContain('from memory; the export shape is unverified');
      expect((screen.getByTestId('centre-products-run') as HTMLButtonElement).disabled).toBe(true);
      type('Upload id for contacts (contacts.csv)', 'up-1');
      fireEvent.click(screen.getByTestId('centre-products-run'));
      await waitFor(() => expect(screen.getByTestId('centre-products-said').textContent).toContain('held in quarantine'));
      expect(posts(sent)[0].body).toEqual({ profile: 'xero', uploads: { contacts: 'up-1' } });
      fireEvent.click(screen.getByTestId('centre-products-roundtrip'));
      await waitFor(() => expect(screen.getByTestId('centre-products-said').textContent).toContain('nothing cut over'));
    });

    it(`readers: nobody is chosen for the person, and the act names exactly whom they chose (${theme})`, async () => {
      document.documentElement.dataset.appearance = theme;
      const sent = serve({ [`GET ${base}/readers`]: [200, { readers: { records: [{ ws_id: 'ws-p', object_type: 'person', vsb_id: 'vsb-1' },
        { ws_id: 'ws-c', object_type: 'channel', vsb_id: 'vsb-1' }], members: { 'vsb-1': ['acct-1', 'acct-2'] },
        acts: [{ at: '2026-12-26T00:00:00Z', by: 'acct-1', act: 'name_readers', ws_id: 'ws-c', accounts: [] }] } }],
        [`POST ${base}/readers/person`]: [200, { readers: {} }], [`POST ${base}/readers/record`]: [200, { readers: {} }],
        [`POST ${base}/crosswalk/confirm`]: [200, { entry: {} }] });
      render(<ReadersPart mid={MID} />);
      open('centre-readers');
      await waitFor(() => expect(screen.getByTestId('centre-readers-acts').textContent).toContain('named nobody for ws-c'));
      fireEvent.change(screen.getByLabelText('Imported person or record'), { target: { value: 'ws-p' } });
      expect((screen.getByLabelText('member acct-2') as HTMLInputElement).checked).toBe(false);
      expect((screen.getByTestId('centre-readers-person') as HTMLButtonElement).disabled).toBe(true);
      fireEvent.click(screen.getByLabelText('member acct-2'));
      fireEvent.click(screen.getByTestId('centre-readers-person'));
      await waitFor(() => expect(screen.getByTestId('centre-readers-said').textContent).toContain('is that member'));
      fireEvent.change(screen.getByLabelText('Imported person or record'), { target: { value: 'ws-c' } });
      fireEvent.click(screen.getByTestId('centre-readers-record'));
      await waitFor(() => expect(screen.getByTestId('centre-readers-said').textContent).toContain('nobody reads it'));
      expect(posts(sent).map(p => p.body)).toEqual([{ ws_id: 'ws-p', account_id: 'acct-2', vsb_id: 'vsb-1' },
        { ws_id: 'ws-c', accounts: [], vsb_id: 'vsb-1' }]);
      expect((screen.getByTestId('centre-record-confirm') as HTMLButtonElement).disabled).toBe(true);
      type('How you checked this record against its source', 'made-up: read beside the export');
      fireEvent.click(screen.getByTestId('centre-record-confirm'));
      await waitFor(() => expect(screen.getByTestId('centre-record-said').textContent).toContain('you checked this record'));
      expect(posts(sent)[2].body).toEqual({ ws_id: 'ws-c', why: 'made-up: read beside the export' });
    });

    it(`tools: off is said and offers no run; an answer is labelled made-up and fenced; activation waits (${theme})`, async () => {
      document.documentElement.dataset.appearance = theme;
      const sent = serve({ [`GET ${base}/tools`]: [200, { tools: { tools: [{ tool: 'changes', off: 'SERVICE_CDC is off' },
        { tool: 'text', off: null }], label: 'made-up data only', entities: ['vsb-1'], activation_waits: 'the Owner\'s release is not recorded',
          activation_needs: 'made-up: both must agree' } }],
        [`POST ${base}/approvals`]: [200, {}],
        [`POST ${base}/tools/text`]: [200, { tool: { label: 'made-up data only', result: { text: '<img src=x> made-up words' } } }],
        'POST /api/v1/genesis/established/activate': [409, { detail: 'made-up: only after the Owner\'s customer-import release' }] });
      const { container } = render(<ToolsPart mid={MID} />);
      open('centre-tools');
      await waitFor(() => expect(screen.getByTestId('centre-tool-changes').textContent).toContain('off. SERVICE_CDC is off'));
      expect(screen.queryByTestId('centre-tool-run-changes')).toBeNull();
      expect(screen.getByTestId('centre-activation-waits').textContent).toContain('not recorded');
      type('Upload id of the document', 'up-9');
      fireEvent.click(screen.getByTestId('centre-tool-run-text'));
      await waitFor(() => expect(screen.getByTestId('centre-tool-result').textContent).toContain('made-up words'));
      expect(screen.getByTestId('centre-tool-result').textContent).toContain('made-up data only');
      expect(container.querySelector('img')).toBeNull();
      expect(screen.getByTestId('centre-activation-needs').textContent).toContain('both must agree');
      fireEvent.click(screen.getByTestId('centre-ask-activation-vsb-1'));          // G164 (FU-3454)
      await waitFor(() => expect(screen.getByTestId('centre-activation-said').textContent).toContain('nothing is decided by asking'));
      type('Approval id for vsb-1', 'CCA-1');
      fireEvent.click(screen.getByTestId('centre-activate-vsb-1'));
      await waitFor(() => expect(screen.getByTestId('centre-activation-said').textContent).toContain('customer-import release'));
      expect(posts(sent).map(p => p.body)).toEqual([{ item_id: 'up-9' }, { vsb_id: 'vsb-1' },
        { mandate_id: MID, vsb_id: 'vsb-1', approval_id: 'CCA-1' }]);
    });
  }

  it('a chart that is not code=kind is not sent', () => {
    expect(chartOf('1200=asset')).toEqual({ 1200: 'asset' });
    expect(chartOf('1200')).toBeNull();
    expect(chartOf('')).toBeNull();
  });
});

describe('G168 what a representative decides on, and a table that did not arrive', () => {
  it('G168 a proposed match is drawn with its amount, its rule and its state, before anyone decides it', async () => {
    serve({ [`GET ${base}/finance`]: [200, FINANCE] });
    render(<FinancePart mid={MID} />);
    open('centre-finance');
    await waitFor(() => expect(screen.getByTestId('centre-finance-proposals').textContent).toContain(
      'mp-1: 1250 minor units GBP on 2026-04-01, by the same date and amount; proposed'));
  });

  it('G168 a table the server refuses is said beside its runs', async () => {
    serve({ [`GET ${base}/products`]: [200, { products: { profiles: [], roundtrips: [], runs: [{ id: 'run-1', profile: 'xero', at: 'x', unaccounted: 0,
      exports: [{ export: 'contacts', records: 2, imported: 2, failed: 0, unresolved: 0 }] }] } }] });
    render(<ProductsPart mid={MID} />);
    open('centre-products');
    fireEvent.click(await screen.findByTestId('centre-table-csv-run-1-contacts'));
    await waitFor(() => expect(screen.getByTestId('centre-table-said').textContent).toContain('made-up: no such route'));
  });
});
