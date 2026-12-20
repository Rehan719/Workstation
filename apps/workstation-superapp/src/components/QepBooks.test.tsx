// G56 (W1921, P6.11; holds H18, H20) - QEP's own books, its giving through the existing routes and its governance,
// rendered against answers in the server's shape (agentic_core/economy/qep_trust.py). Every figure is made up and no
// person is named.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import QepBooks from './QepBooks';
import QepGovernance from './QepGovernance';

const BOOKS = {
  trust_id: 'qep-trust', purposes: { zakat: 'Zakat-designated funds', sponsor_a_student: 'Sponsor-a-Student' },
  months: [{ month: '2026-10',
    income: { by_purpose: { zakat: { amount_wst: 75, count: 6 }, sponsor_a_student: { withheld: true } }, total_shown_wst: 75, withheld_cells: 1 },
    spending: { by_purpose: { zakat: { amount_wst: 0, count: 0 }, sponsor_a_student: { amount_wst: 0, count: 0 } }, total_shown_wst: 0, withheld_cells: 0 } }],
  totals_shown_wst: { income: { zakat: 75, sponsor_a_student: 0, all: 75 }, spending: { zakat: 0, sponsor_a_student: 0, all: 0 } },
  minimum_count: 5, currency: 'virtual WST: no real money', impact: null,
  impact_said: 'No impact figure is recorded for QEP yet, so none is shown and none is inferred.',
  said: 'Generated from QEP\'s own ledger, never typed. No donor or learner is named.',
  status_said: 'QEP\'s trust is how this platform keeps QEP\'s books apart. It holds no legal registration and claims none.',
};
const MINE = { gifts: [{ gift_id: 'tg-1', at: '2026-12-10T10:00:00Z', purpose: 'zakat', amount_wst: 3 }], total_wst: 3 };
const GOV = { said: 'Each body is proposed, not established, until the Owner records the date it was established.', status_said: '',
  bodies: [{ body_id: 'waqf_board', kind: 'board', name: 'Waqf Endowment Board', role: 'stewards gifts', status: 'proposed, not established', established_on: null }] };

type Call = { url: string; method: string; body: any };
function network(answers: (url: string, method: string) => [number, any]): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal('fetch', vi.fn(async (u: any, init: any = {}) => {
    const url = String(u);
    const method = init.method || 'GET';
    calls.push({ url, method, body: init.body ? JSON.parse(init.body) : undefined });
    const [status, body] = answers(url, method);
    return new Response(JSON.stringify(body), { status });
  }));
  return calls;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('G56 QEP\'s own books', () => {
  it('draws the published books as sent, a withheld figure said as withheld, and gives through the existing route', async () => {
    const calls = network((url, method) => {
      if (url.endsWith('/qep/trust/books')) return [200, BOOKS];
      if (url.endsWith('/qep/trust/mine')) return [200, MINE];
      if (url.endsWith('/contribute/zakat') && method === 'POST') return [200, { amount_wst: 4, purpose_label: 'Zakat-designated funds' }];
      return [404, { detail: 'not here' }];
    });
    render(<QepBooks />);
    await waitFor(() => expect(screen.getByTestId('qep-books-table').textContent).toContain('75 WST (6)'));
    expect(screen.getByTestId('qep-books-table').textContent).toContain('withheld (too few givers to show)');
    expect(screen.getByTestId('qep-books-totals').textContent).toContain('income 75 WST');
    expect(screen.getByTestId('qep-books-mine').textContent).toContain('3 WST');
    expect(screen.getByTestId('qep-books').textContent).not.toMatch(/registered (trust|charity)|charity number|gift aid/i);
    fireEvent.change(screen.getByTestId('qep-give-amount'), { target: { value: '4' } });
    fireEvent.click(screen.getByTestId('qep-give-zakat'));
    await waitFor(() => expect(screen.getByTestId('qep-give-note').textContent).toContain("QEP's own ledger"));
    expect(calls.find(c => c.url.endsWith('/contribute/zakat'))?.body).toEqual({ vsb_id: 'qep-trust', amount_wst: 4 });
  });

  it('draws only the held sentence when the hold is closed', async () => {
    network(() => [423, { detail: 'Held: QEP\'s giving page, its books and its dashboard are built and held (hold H18).' }]);
    render(<QepBooks />);
    await waitFor(() => expect(screen.getByTestId('qep-books-held').textContent).toContain('hold H18'));
    expect(screen.queryByTestId('qep-books-table')).toBeNull();
  });

  it('draws each governance body with the status the server gives, proposed until a dated record', async () => {
    network((url) => (url.endsWith('/qep/trust/governance') ? [200, GOV] : [404, { detail: 'not here' }]));
    render(<QepGovernance />);
    await waitFor(() => expect(screen.getByTestId('qep-governance-body').textContent).toContain('proposed, not established'));
    expect(screen.getByTestId('qep-governance').textContent).not.toMatch(/registered (trust|charity)|charity number/i);
  });
});
