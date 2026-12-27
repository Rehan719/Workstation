// W1692 - the Owner's sole-trader pack, against what its routes answered on made-up figures (SoleTrader.fixture.json,
// captured by w1692_capture.py from a fresh data root; test_w1692 holds that the routes answer it, the times aside).
// The pack's sentence is said on every view, a refusal's too; each bank line waits for the Owner's category and
// nothing is confirmed by default; a confirmation and a reversal go to their own routes, with what they answered
// said; the summary shows both profits and the lower named, every rate with its page and the date it was read, the
// tie-out, and the pages not read as NOT READ; amounts are said by integer arithmetic. review 2: each line says its
// direction, the import's answer says the date order and which sign was read as paid in, and every confirm and
// reverse step shows, sends and says the date and amount it acts on.
// Capture (W1769): SoleTrader.fixture.json - captured again by g168_capture.py; how it was first captured: W1693 - capture
// SoleTraderDue.fixture.json from the sole-trader routes' own answers, on made-up figures, in a fresh data root, on
// the machine's date fixed at 2026-11-28 (the calendar says each date as passed or to come on it). Its script
// (w1693_capture.py) is not kept in the tree: it gives a switch a value in its own process (sign-in or sign-up turned
// on or off), which no tracked file may do; the tree's tests set one only through monkeypatch.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './SoleTrader.fixture.json';
import { SAID, SoleTrader, direction, money, shown } from './SoleTrader';

type Answer = { status: number; body: any };
const API = '/api/v1/sole-trader';
const answer = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });
const lineOf = (ledger: any, what: string) => ledger.lines.find((l: any) => l.description === `W1692 made-up ${what}`);

//  the ledger answers `before` until a write has been answered, `after` from then; each write's body is kept
function serve(before: Answer, opts: { after?: Answer; summary?: Answer; write?: Answer } = {}) {
  const posted: { url: string; body: any }[] = [];
  const summaries: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url === `${API}/ledger`) return answer(posted.length && opts.after ? opts.after : before);
    if (url.startsWith(`${API}/summary?`)) { summaries.push(url); return answer(opts.summary ?? captured.summary_waiting); }
    if (init?.method === 'POST') {
      posted.push({ url, body: JSON.parse(String(init.body)) });
      return answer(opts.write ?? { status: 404, body: { detail: `not served in this test: ${url}` } });
    }
    return { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) };
  }));
  return { posted, summaries };
}

describe('SoleTrader, the Owner\'s sole-trader pack (W1692)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('says the pack\'s sentence, lists each line waiting for its category, and counts nothing before it is confirmed', async () => {
    const { summaries } = serve(captured.ledger_waiting);
    render(<SoleTrader />);
    await waitFor(() => expect(screen.getByTestId('sole-trader-said').textContent).toBe(SAID));
    expect(SAID).toBe(captured.ledger_waiting.body.said);
    for (const l of captured.ledger_waiting.body.lines) {
      const row = await screen.findByTestId(`line-${l.line_id}`);
      expect(within(row).getByText('Waits for your category.')).toBeInTheDocument();
      expect(row.textContent).toContain(`${l.date} · ${l.description} · ${money(l.amount_pence)} · ${direction(l.amount_pence)}`);
      expect(within(row).getByRole('button', { name: `Confirm ${l.date}, ${shown(l.amount_pence)}` })).toBeInTheDocument();
    }
    expect(screen.getByTestId('sole-trader-signs').textContent).toContain('above nought is paid in');
    await waitFor(() => expect(screen.getByTestId('summary-waiting').textContent).toBe(captured.summary_waiting.body.waiting));
    expect(summaries[0]).toBe(`${API}/summary?tax_year=${captured.ledger_waiting.body.tax_year_shown}`);
    expect(screen.getByTestId('summary-income').textContent).toContain('Income from the trade: £0.00');
    expect(screen.getByTestId('summary-tie-out').textContent).toContain('Ties to the ledger: yes');
    // W1976 (F06) - the summary opens on its period and what it counted, in the server's words
    const sm = captured.summary_waiting.body;
    await waitFor(() => expect(screen.getByTestId('sole-trader-summary').textContent).toContain(`${sm.from} to ${sm.to}: ${sm.counted}.`));
  });

  it('confirms nothing by default, then confirms the chosen category through its route and reads the ledger again', async () => {
    const fee = lineOf(captured.ledger_waiting.body, 'client fee');
    const { posted } = serve(captured.ledger_waiting, { after: captured.ledger_after, write: captured.confirm });
    render(<SoleTrader />);
    const row = await screen.findByTestId(`line-${fee.line_id}`);
    //  review 2: the confirm step shows the date and the amount it confirms, and sends them to be held against the line's
    const button = `Confirm ${fee.date}, ${shown(fee.amount_pence)}`;
    expect(button).toBe('Confirm 2026-04-07, £1,200.00 paid in');
    fireEvent.click(within(row).getByRole('button', { name: button }));
    expect(within(row).getByTestId(`line-said-${fee.line_id}`).textContent).toBe('Choose a category first: nothing is confirmed by default.');
    expect(posted).toEqual([]);
    fireEvent.change(within(row).getByLabelText(`Category for ${fee.line_id}`), { target: { value: 'income' } });
    fireEvent.change(within(row).getByLabelText(`Note for ${fee.line_id}`), { target: { value: captured.confirm.body.entry.note } });
    fireEvent.click(within(row).getByRole('button', { name: button }));
    await waitFor(() => expect(posted).toEqual([{ url: `${API}/ledger/confirm`,
      body: { line_id: fee.line_id, category: 'income', note: captured.confirm.body.entry.note, amount_pence: fee.amount_pence, date: fee.date } }]));
    await waitFor(() => expect(screen.getByTestId(`line-said-${fee.line_id}`).textContent).toBe(
      `Confirmed: ${captured.confirm.body.confirmed}`));
    expect(captured.confirm.body.confirmed).toBe(
      `2026-04-07, £1,200.00 paid in, confirmed as Income from the trade (${captured.confirm.body.entry.entry_id}): it adds £1,200.00 to the income from the trade.`);
    await waitFor(() => expect(within(screen.getByTestId(`line-${fee.line_id}`)).getByText(/^Confirmed as Income from the trade/)).toBeInTheDocument());
  });

  it('answers a wrong entry by a reversal through its own route, with the reason, and says the line waits again', async () => {
    const wrong = captured.ledger_wrong.body;
    const st = lineOf(wrong, 'stationery');
    expect(st.state).toBe('confirmed');
    const { posted } = serve(captured.ledger_wrong, { write: captured.reverse });
    render(<SoleTrader />);
    const row = await screen.findByTestId(`line-${st.line_id}`);
    expect(within(row).getByText(`Confirmed as Car, van and travel expenses (${st.entry_id}).`)).toBeInTheDocument();
    fireEvent.click(within(row).getByRole('button', { name: 'Reverse' }));
    fireEvent.change(within(row).getByLabelText(`Why ${st.entry_id} is reversed`), { target: { value: captured.reverse.body.entry.reason } });
    fireEvent.click(within(row).getByRole('button', { name: `Reverse the entry: ${st.date}, ${shown(st.amount_pence)}` }));
    await waitFor(() => expect(posted).toEqual([{ url: `${API}/ledger/reverse`,
      body: { entry_id: st.entry_id, reason: captured.reverse.body.entry.reason } }]));
    expect(captured.reverse.body.entry.amount_pence).toBe(-st.amount_pence);
    await waitFor(() => expect(screen.getByTestId(`line-said-${st.line_id}`).textContent).toBe(
      `Reversed: ${captured.reverse.body.reversed} The line waits for your category again, and both entries stay in the ledger.`));
    expect(captured.reverse.body.reversed).toContain(`${st.date}, £4.35 paid out, confirmed as Car, van and travel expenses (${st.entry_id})`);
  });

  it('says the import\'s date order with the earliest and latest dates, and which sign was read as paid in', async () => {
    //  review 2: a month-first export whose days are all 12 or under, and a card's purchases written above nought,
    //  are said in the import's answer, so the Owner sees them before any line is confirmed
    const { posted } = serve(captured.ledger_waiting, { write: captured.import });
    render(<SoleTrader />);
    const input = await screen.findByTestId('sole-trader-file');
    fireEvent.change(input, { target: { files: [new File(['W1692 made-up'], 'w1692.csv', { type: 'text/csv' })] } });
    const im = captured.import.body;
    await waitFor(() => expect(screen.getByTestId('sole-trader-import-said').textContent).toBe(
      `Read ${im.read} line(s) as ${im.shape}: ${im.added} added, ${im.already_held} already held. ${im.dates.said} ${im.signs.said} Each line added waits for your category.`));
    expect(posted).toEqual([{ url: `${API}/ledger/import`, body: { csv: 'W1692 made-up' } }]);
    expect(im.dates.said).toContain(`the earliest ${im.dates.earliest}, the latest ${im.dates.latest}.`);
    expect(im.dates.either_way).toBe(true);
    expect(im.dates.said).toContain('would read month first too');
    expect(im.signs.said).toContain('an amount above nought is read as paid in');
    expect(im.signs.said).toContain(`${im.signs.paid_in.count} line(s) paid in, ${money(im.signs.paid_in.total_pence)}`);
  });

  it('shows the summary: both profits and the lower named, each figure with its page and date, the tie-out, and what was not read', async () => {
    serve(captured.ledger_after, { summary: captured.summary_after });
    render(<SoleTrader />);
    const s = captured.summary_after.body;
    await waitFor(() => expect(screen.getByTestId('summary-lower').textContent).toBe(s.allowance_compared.sentence));
    const allowance = screen.getByTestId('summary-allowance').textContent;
    expect(allowance).toContain(`Profit with the actual expenses: ${money(s.allowance_compared.profit_with_expenses_pence)}.`);
    expect(allowance).toContain(`Profit with the trading allowance (${money(s.allowance_compared.allowance_deducted_pence)} deducted): ${money(s.allowance_compared.profit_with_allowance_pence)}.`);
    expect(allowance).toContain(`(${s.allowance_compared.allowance.page_title}, read ${s.allowance_compared.allowance.read_on})`);
    expect(screen.getByTestId('summary-income').textContent).toContain(`Income from the trade: ${money(s.income.total_pence)}`);
    expect(screen.getByTestId('summary-expenses-total').textContent).toContain(`Allowable expenses in all: ${money(s.expenses_total_pence)}.`);
    const rates = screen.getByTestId('summary-rates').textContent;
    for (const r of s.rates) {
      expect(r.page && r.read_on).toBeTruthy();
      expect(rates).toContain(`${r.what}: ${typeof r.pence === 'number' ? money(r.pence) : `${r.percent}%`} (${r.page_title}, read ${r.read_on})`);
    }
    //  review 1: each check says where the figure stands by its page's own test, and a rule read from another page
    //  carries that page and the date it was read
    const checks = screen.getByTestId('summary-checks').textContent;
    for (const c of s.checks) expect(checks).toContain(`${c.against} ${money(c.figure_pence)}, ${c.position} (${c.rule})`);
    expect(s.checks.map((c: any) => c.position)).toContain('below it');
    const ruled: any[] = s.checks.filter((c: any) => c.rule_source);
    expect(ruled.length).toBeGreaterThan(0);
    for (const c of ruled) expect(checks).toContain(`${c.rule}) (${c.page_title}, read ${c.read_on}) (${c.rule_source.page_title}, read ${c.rule_source.read_on})`);
    const deadlines = screen.getByTestId('summary-deadlines').textContent;
    for (const d of s.deadlines) expect(deadlines).toContain(d.status === 'NOT READ' ? `NOT READ: ${d.why}` : `${d.what}: ${d.date}`);
    expect(screen.getByTestId('summary-tie-out').textContent).toContain(
      `Ties to the ledger: yes. Lines ${s.tie_out.lines.count}, ${money(s.tie_out.lines.total_pence)};`);
    const read = screen.getByTestId('summary-pages').textContent;
    //  W1693 (2026-11-28), CHANGED ON PURPOSE: the SA103S form and notes for 2025-26 were read by the Owner's local
    //  session, so every page the summary reads is read now (the fixture's pages carry no page_why, so they are read as
    //  any here); those two say who read them
    for (const p of s.pages as any[]) expect(read).toContain(p.page_status === 'READ' ? `${p.page_title}: read ${p.read_on}` : `${p.page_title}: NOT READ (${p.page_why})`);
    expect(s.pages.filter((p: any) => p.read_by).map((p: any) => p.id)).toEqual(['short-pages-form-2025-26', 'short-pages-notes-2025-26']);
  });

  it('says the route\'s refusal of a file it cannot read, and of a pack that is off on this machine, with the sentence still shown', async () => {
    const { posted } = serve(captured.ledger_waiting, { write: captured.import_refused });
    const first = render(<SoleTrader />);
    const input = await screen.findByTestId('sole-trader-file');
    fireEvent.change(input, { target: { files: [new File(['Item,Cost\nW1692 made-up item,1.00\n'], 'w1692.csv', { type: 'text/csv' })] } });
    await waitFor(() => expect(screen.getByTestId('sole-trader-import-said').textContent).toBe(
      `Not imported: Failed (HTTP ${captured.import_refused.status}): ${captured.import_refused.body.detail}`));
    expect(posted).toEqual([{ url: `${API}/ledger/import`, body: { csv: 'Item,Cost\nW1692 made-up item,1.00\n' } }]);
    expect(captured.import_refused.body.detail.endsWith(SAID)).toBe(true);
    first.unmount();
    vi.unstubAllGlobals();

    serve(captured.off);
    render(<SoleTrader />);
    //  CHANGED ON PURPOSE (2026-12-05, W2407 first-impression): a pack that is off is said plainly, in the route's own
    //  sentence (its 404), not as a read that failed
    expect(captured.off.status).toBe(404);
    await waitFor(() => expect(screen.getByTestId('sole-trader-off').textContent).toBe(captured.off.body.detail));
    expect(screen.queryByTestId('sole-trader-read-failed')).toBeNull();
    expect(screen.getByTestId('sole-trader-said').textContent).toBe(SAID);
    expect(captured.off.body.detail.endsWith(SAID)).toBe(true);
  });

  it('says integer pence as pounds and pence by integer arithmetic', () => {
    expect(shown(-435)).toBe('£4.35 paid out');
    expect(shown(120000)).toBe('£1,200.00 paid in');
    expect(shown(0)).toBe('£0.00');
    expect(money(0)).toBe('£0.00');
    expect(money(-29)).toBe('-£0.29');
    expect(money(435)).toBe('£4.35');
    expect(money(123456789)).toBe('£1,234,567.89');
  });

  it('G168 a pack that could not be read says so with the reason, never as a pack that is off', async () => {
    serve({ status: 500, body: { detail: 'made-up: its file is torn' } } as never);
    render(<SoleTrader />);
    await waitFor(() => expect(screen.getByTestId('sole-trader-read-failed').textContent?.trim()).toBe(
      'The sole-trader pack could not be read: Failed (HTTP 500): made-up: its file is torn'));
    expect(screen.queryByTestId('sole-trader-off')).toBeNull();
  });
});
