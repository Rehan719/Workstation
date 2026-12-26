// G146 (FU-3265) - the Owner's panel for a regulatory row's drafted fields, rendered against made-up answers in the
// routes' shapes; each test waits for the server's words, in light and in dark.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { RegulatoryFields } from './RegulatoryFields';

const A = 'ab'.repeat(32);
const B = 'cd'.repeat(32);
type Sent = { url: string; method: string; body: unknown };
function serve(routes: Record<string, [number, object]>) {
  const sent: Sent[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, method: init?.method || 'GET', body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const [status, body] = routes[`${init?.method || 'GET'} ${url}`] || [404, { detail: 'made-up: no such route' }];
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return sent;
}
const answer = (may: boolean) => ({ fields: 2, not_confirmed: 2, may_confirm: may, said: 'made-up: a draft until the Owner confirms',
  refusal: may ? null : 'made-up: refused: only the Owner confirms', rows: [{ id: 'uk-made-up', jurisdiction: 'UK', activity: 'a made-up activity',
    fields: { customer_group: { value: 'made-up adults', status: 'drafted', source: 'a made-up source', shown: A, confirmed: null },
      data_classes: { value: ['health', 'money'], status: 'drafted', source: 'the census', shown: B, confirmed: { value: ['health'],
        source: 'the Owner\'s correction', on: '2026-12-26', digest: A, of_this_draft: false } } } }] });
const GET = 'GET /api/v1/cca/regulatory-fields';
const POST = 'POST /api/v1/cca/regulatory-fields/confirm';
afterEach(() => { vi.unstubAllGlobals(); delete document.documentElement.dataset.appearance; });

describe('a regulatory row\'s drafted fields (G146)', () => {
  for (const theme of ['light', 'dark']) {
    it(`the Owner confirms a field as shown, or corrects it in their own words (${theme})`, async () => {
      document.documentElement.dataset.appearance = theme;
      const sent = serve({ [GET]: [200, answer(true)], [POST]: [200, { value: 'x', owner_record: { on: '2026-12-26' }, said: 'made-up: kept' }] });
      render(<RegulatoryFields />);
      await waitFor(() => expect(screen.getByTestId('regulatory-fields-left').textContent).toBe('2 of 2 fields wait for the Owner.'));
      expect(screen.getByTestId('regulatory-confirmed-uk-made-up-data_classes').textContent).toContain('of an earlier draft');
      fireEvent.click(screen.getByTestId('regulatory-confirm-uk-made-up-customer_group'));
      await waitFor(() => expect(screen.getByTestId('regulatory-fields-said').textContent).toContain('confirmed on 2026-12-26'));
      expect(sent.find(s => s.method === 'POST')?.body).toEqual({ row: 'uk-made-up', field: 'customer_group', shown: A });
      const save = screen.getByTestId('regulatory-save-uk-made-up-data_classes') as HTMLButtonElement;
      expect(save.disabled).toBe(true);
      fireEvent.change(screen.getByTestId('regulatory-correct-uk-made-up-data_classes'), { target: { value: 'health, location' } });
      fireEvent.click(save);
      await waitFor(() => expect(sent.filter(s => s.method === 'POST').length).toBe(2));
      expect(sent.filter(s => s.method === 'POST')[1].body).toEqual({ row: 'uk-made-up', field: 'data_classes', shown: B, value: ['health', 'location'] });
    });
  }

  it('anyone but the Owner is offered no act and reads the server\'s refusal', async () => {
    serve({ [GET]: [200, answer(false)] });
    render(<RegulatoryFields />);
    await waitFor(() => expect(screen.getByTestId('regulatory-fields-refused').textContent).toContain('only the Owner confirms'));
    expect(screen.getByTestId('regulatory-field-uk-made-up-customer_group').textContent).toContain('made-up adults');
    expect(screen.queryByTestId('regulatory-confirm-uk-made-up-customer_group')).toBeNull();
    expect(screen.queryByTestId('regulatory-save-uk-made-up-customer_group')).toBeNull();
  });

  it('a read that fails is said, and nothing is drawn', async () => {
    serve({ [GET]: [503, { detail: 'made-up: could not be read whole' }] });
    render(<RegulatoryFields />);
    await waitFor(() => expect(screen.getByTestId('regulatory-fields-unread').textContent).toContain('could not be read whole'));
    expect(screen.queryByTestId('regulatory-fields-left')).toBeNull();
  });
});
