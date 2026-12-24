// G83 (FU-2820, P10.25 clause 1) - the GMP panel (HS-7, held), rendered against GET /api/v1/science/gmp/panel's own
// answers: the administrator reads the roster and every record and signs nothing; the account bound to the QA id reads
// its own records and signs as its id through the existing sign route; a reader the hold keeps back reads its sentence;
// every other account is answered 404 and the panel draws nothing.
// Capture (W1769): ScienceGmp.g83.fixture.json - its capture script is not kept; how it was captured:
// integration_tests/test_g83_records.py::test_g83_p1025_ (G83, FU-2820) captures GET /api/v1/science/gmp/panel's
// answers with sign-in on by monkeypatch, made-up accounts and stores in the test's folder, its instants fixed, and
// compares the fixture with them on every run (G83_CAPTURE=1 writes it again).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import fx from './ScienceGmp.g83.fixture.json';
import { ScienceGmp, GMP_PANEL_URL } from './ScienceGmp';

type Reply = { status: number; body: unknown };

function serve(replies: Reply[], sign?: Reply) {
  let n = 0;
  const fn = vi.fn(async (url: string, init?: { method?: string; body?: string }) => {
    let r: Reply;
    if (url === GMP_PANEL_URL) r = replies[Math.min(n++, replies.length - 1)];
    else if (sign && url === `/api/v1/science/gmp/records/${fx.signatory.records[0].record_id}/sign` && init?.method === 'POST') r = sign;
    else r = { status: 404, body: { detail: 'Not Found' } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  });
  vi.stubGlobal('fetch', fn);
  return fn;
}

describe('the GMP panel (FU-2820)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('the administrator reads the roster and every record, no text, and is offered no signing', async () => {
    serve([{ status: 200, body: fx.administrator }]);
    render(<ScienceGmp />);
    await waitFor(() => expect(screen.getAllByTestId('science-gmp-record')).toHaveLength(fx.administrator.records.length));
    expect(screen.getByTestId('science-gmp-said').textContent).toBe(fx.administrator.said);
    const sig = screen.getAllByTestId('science-gmp-signatory');
    expect(sig).toHaveLength(1);
    expect(sig[0].textContent).toContain(`${fx.administrator.roster[0].signatory_id}`);
    expect(sig[0].textContent).toContain(`bound to the account ${fx.administrator.roster[0].account}`);
    expect(screen.getAllByTestId('science-gmp-record')[0].textContent).toContain('awaiting sign-off');
    expect(screen.queryAllByTestId('science-gmp-sign')).toHaveLength(0);
    expect(screen.getByTestId('science-gmp-not-a-signer')).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/made-up batch text|GMP[- ]compliant|certified|QA[- ]approved/i);
  });

  it('the bound signatory reads its own record and signs it as its id; the panel reads again', async () => {
    const fn = serve([{ status: 200, body: fx.signatory }, { status: 200, body: fx.signatory_signed }],
      { status: 200, body: { ok: true } });
    render(<ScienceGmp />);
    const signId = fx.signatory.reader.signs_as[0];
    const btn = await screen.findByRole('button', { name: `Sign as ${signId}` });
    expect(screen.getAllByTestId('science-gmp-record')).toHaveLength(1);
    fireEvent.click(btn);
    await waitFor(() => expect(screen.getByTestId('science-gmp-record').textContent).toContain(`signed, by ${signId}`));
    const post = fn.mock.calls.find(c => (c[1] as any)?.method === 'POST');
    expect(JSON.parse((post![1] as any).body)).toEqual({ signatory_id: signId, approve: true, note: '' });
    expect(screen.queryAllByTestId('science-gmp-sign')).toHaveLength(0);
  });

  it('a reader the hold keeps back reads its sentence, and nothing else', async () => {
    serve([{ status: 423, body: fx.held }]);
    render(<ScienceGmp />);
    await waitFor(() => expect(screen.getByTestId('science-gmp-held').textContent).toBe(`The GMP panel is held: ${fx.held.detail}.`));
    expect(screen.queryByTestId('science-gmp-roster')).toBeNull();
  });

  it('another account is answered as a path that does not exist, and the panel draws nothing', async () => {
    const fn = serve([{ status: 404, body: fx.nothing }]);
    const { container } = render(<ScienceGmp />);
    await waitFor(() => expect(fn).toHaveBeenCalled());
    await new Promise(r => setTimeout(r, 20));
    expect(container.innerHTML).toBe('');
  });
});
