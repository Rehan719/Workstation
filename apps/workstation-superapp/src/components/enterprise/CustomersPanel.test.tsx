// FU-2922 (merged round G71; P6.15) - one customer's erasure is asked through AskPerson and sent only with the
// customer's name typed back; a reader the server answers as for nothing is shown nothing.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { CustomersPanel, customersUrl } from './CustomersPanel';

const NAME = 'A Made-up Customer';
function serve() {
  const asked: { url: string; method: string }[] = [];
  let erased = false;
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    asked.push({ url, method });
    if (method === 'POST') { erased = true; return { ok: true, status: 200, statusText: '', json: async () => ({ erased: true }) }; }
    return { ok: true, status: 200, statusText: '', json: async () => ({ said: 'made-up parties only',
      customers: [{ customer_id: 'cu-aaaaaaaaaaaa', name: erased ? '[erased]' : NAME, erased }] }) };
  }));
  return asked;
}

describe('an entity\'s customers and one customer\'s erasure (FU-2922)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('FU-2922 erases only once the customer\'s name is typed back, and sends it', async () => {
    const asked = serve();
    render(<CustomersPanel vsbId="vsb-a" />);
    fireEvent.click(await screen.findByRole('button', { name: "Erase this customer's record" }));
    const erase = await screen.findByRole('button', { name: /Erase the customer's record/ });
    fireEvent.click(erase);
    expect(asked.some(a => a.method === 'POST')).toBe(false);
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: NAME } });
    fireEvent.click(screen.getByRole('button', { name: /Erase the customer's record/ }));
    await waitFor(() => expect(asked.some(a => a.method === 'POST')).toBe(true));
    const del = asked.find(a => a.method === 'POST')!;
    expect(del.url).toBe(`${customersUrl('vsb-a')}/cu-aaaaaaaaaaaa/erase?confirm=${encodeURIComponent(NAME)}`);
    await waitFor(() => expect(screen.getByTestId('customers-said').textContent).toContain('nothing was deleted'));
  });

  it('FU-2922 draws nothing for a reader answered as for nothing', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, statusText: '', json: async () => ({ detail: 'No such entity.' }) })));
    const { container } = render(<CustomersPanel vsbId="vsb-b" />);
    await new Promise(r => setTimeout(r, 20));
    expect(container.textContent).toBe('');
  });
});
