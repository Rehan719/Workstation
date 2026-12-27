// W1693 - the sole-trader pack's part 2 on the Owner's page, against what its routes answered on made-up figures
// (SoleTraderDue.fixture.json, captured by w1693_capture.py from a fresh data root on the machine's date fixed at
// 2026-11-28; test_w1693 holds that the routes answer it, the times aside). The calendar says every date the pages
// read gave, with its page and the date it was read, as passed or to come, the ruling's events undated and what was
// not read as NOT READ, and that no reminder is sent; the checklist says each item's when and how with its pages or
// ruling, its figures in pounds and pence by integer arithmetic, and what the ledger says of it; the company pack says
// it is held, the trigger check and each step's cost with its page; a pack that is off says the route's refusal; and
// the summary for 2025-26, whose form was read, names each category's boxes and lists the boxes on each basis.
// Capture (W1769): SoleTraderDue.fixture.json - captured again by g168_capture.py; how it was first captured: W1693 - capture
// SoleTraderDue.fixture.json from the sole-trader routes' own answers, on made-up figures, in a fresh data root, on
// the machine's date fixed at 2026-11-28 (the calendar says each date as passed or to come on it). Its script
// (w1693_capture.py) is not kept in the tree: it gives a switch a value in its own process (sign-in or sign-up turned
// on or off), which no tracked file may do; the tree's tests set one only through monkeypatch.
import { render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import due from './SoleTraderDue.fixture.json';
import { SoleTraderDue, pounds, rulingFact } from './SoleTraderDue';
import { SoleTrader, boxSaid } from './SoleTrader';

type Answer = { status: number; body: any };
const API = '/api/v1/sole-trader';
const answer = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });
const SAID = due.calendar.body.said;

//  each GET is answered from the fixture by its path; anything else is refused
function serve(by: Record<string, Answer>) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    asked.push(`${init?.method || 'GET'} ${url}`);
    const a = by[url];
    return a ? answer(a) : { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) };
  }));
  return asked;
}
const routes = (over: Partial<Record<string, Answer>> = {}) => ({
  [`${API}/calendar`]: due.calendar, [`${API}/checklist`]: due.checklist, [`${API}/company-pack`]: due.company_pack,
  ...over,
} as Record<string, Answer>);
const from = (s: any) => (s.page_status === 'READ' ? ` (${s.page_title}, read ${s.read_on}${(s.plain_read_by || s.read_by) ? ` by ${s.plain_read_by || s.read_by}` : ''})` : ` NOT READ: ${s.page_why}`);

describe('SoleTraderDue, the sole-trader pack part 2 (W1693)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('says every date the pages read gave, with its page and read date, as passed or to come, and sends no reminder', async () => {
    const asked = serve(routes());
    render(<SoleTraderDue />);
    const cal = due.calendar.body;
    await waitFor(() => expect(screen.getByTestId('due-reminders').textContent).toBe(`On ${cal.on}, the machine's date. ${cal.reminders}`));
    expect(cal.reminders).toContain('the platform sends no reminder');
    const dated = screen.getByTestId('due-dated');
    expect(within(dated).getAllByRole('listitem').length).toBe(cal.dated.length);
    for (const d of cal.dated as any[]) {
      expect(dated.textContent).toContain(`${d.date} · ${d.tax_year} · ${d.what} · ${d.when}${d.derived ? ` (${d.derived})` : ''}${from(d)}`);
    }
    expect((cal.dated as any[]).map(d => [d.date, d.when])).toEqual([['2026-10-05', 'passed'], ['2026-10-31', 'passed'],
      ['2026-12-30', 'to come'], ['2027-01-31', 'to come'], ['2027-01-31', 'to come'], ['2027-10-05', 'to come']]);
    const undated = screen.getByTestId('due-undated').textContent;
    for (const u of cal.undated as any[]) {
      //  W2704 (an adviser demo) - a ruling and an event in the server's plain words, never "decision 8" or "the outside reviewer"
      //  CHANGED ON PURPOSE (2026-12-06, W2708): the page draws the ruling's facts without "decided by the Owner on <date>"
      if (u.ruling) expect(u.ruling.plain.startsWith('decided by the Owner on ')).toBe(true);   // the API keeps it
      expect(undated).toContain(u.ruling ? `${u.what}: ${u.plain_as_said || u.as_said} (${rulingFact(u.ruling.plain)})` : `${u.what}: ${u.as_said}${from(u)}`);
    }
    for (const internal of ['outside reviewer', 'AI testers', 'decision ', '07:30', 'decided by the Owner']) expect(undated).not.toContain(internal);
    const notRead = screen.getByTestId('due-not-read').textContent;
    for (const n of cal.not_read as any[]) expect(notRead).toContain(`${n.what}${n.tax_year ? ` (${n.tax_year})` : ''}: NOT READ: ${n.why}`);
    expect(cal.not_read.length).toBeGreaterThan(0);
    const reg = screen.getByTestId('due-registering').textContent;
    for (const r of cal.registering) expect(reg).toContain(r.said);
    expect(asked.every(a => a.startsWith('GET '))).toBe(true);
  });

  it('lists the checklist the Owner works through: when and how, each figure in pounds with its page, the ruling, and the ledger', async () => {
    serve(routes());
    render(<SoleTraderDue />);
    const list = due.checklist.body;
    await waitFor(() => expect(screen.getByTestId('due-kept').textContent).toBe(list.kept));
    expect((list.items as any[]).map(i => i.id)).toEqual(['ico-fee', 'business-name', 'self-assessment', 'own-check']);
    for (const it of list.items as any[]) {
      const row = screen.getByTestId(`due-item-${it.id}`).textContent;
      expect(row).toContain(it.plain_what || it.what);
      //  CHANGED ON PURPOSE (2026-12-06, W2708): the ruling's facts without "decided by the Owner on <date>"
      expect(row).toContain(`When: ${it.plain_when || it.when}${it.ruling ? ` (${rulingFact(it.ruling.plain)})` : ''}`);
      for (const internal of ['outside reviewer', 'AI testers', 'decision ', '07:30', 'decided by the Owner']) expect(row).not.toContain(internal);
      expect(row).toContain(`How: ${it.how}`);
      for (const f of it.figures) expect(row).toContain(`${f.what}: ${pounds(f.pence)}${from(f)}`);
      for (const r of it.rules) expect(row).toContain(`“${r.words}”${from(r)}`);
      for (const n of it.not_read) expect(row).toContain(`${n.plain_title || n.page_title}: NOT READ: ${n.page_why}`);
      const led = it.from_the_ledger ? (Array.isArray(it.from_the_ledger) ? it.from_the_ledger : [it.from_the_ledger]) : [];
      for (const l of led) expect(row).toContain(l.said);
      expect(row).toContain(it.platform);
    }
    //  the item ids are the page's own (due-item-${id}), so they are queried as built
    const [icoId, ownId] = [list.items[0].id, list.items[3].id];
    const ico = screen.getByTestId(`due-item-${icoId}`).textContent;
    expect(ico).toContain('The fee for tier 1 (micro organisations): £52.00');
    expect(ico).toContain('Tier 1, paid by direct debit: £47.00');
    expect(screen.getByTestId(`due-item-${ownId}`).textContent).toContain('the earliest dated 2025-04-06');
  });

  it('says the company pack is held, the trigger check, and each step with its cost and page', async () => {
    serve(routes());
    render(<SoleTraderDue />);
    const pack = due.company_pack.body;
    //  CHANGED ON PURPOSE (2026-12-06, W2708): the ruling's facts without "decided by the Owner on <date>"
    await waitFor(() => expect(screen.getByTestId('due-held').textContent).toBe(`${pack.held} (${rulingFact(pack.ruling.plain)})`));
    expect(screen.getByTestId('due-company-pack').textContent).not.toContain('decided by the Owner');
    expect(screen.getByTestId('due-company-pack').textContent).toContain(`Drawn from ${pack.source_plain}.`);
    expect(screen.getByTestId('due-company-pack').textContent).not.toContain('FORMATION_WORKPACK');
    expect(screen.getByTestId('due-trigger-check').textContent).toBe(pack.trigger_check);
    expect(pack.trigger_check).not.toBe(due.company_pack_empty.body.trigger_check);
    const triggers = screen.getByTestId('due-triggers').textContent;
    for (const t of pack.triggers) expect(triggers).toContain(`${t.n}. ${t.trigger} ${t.reads}`);
    const steps = screen.getByTestId('due-steps').textContent;
    for (const s of pack.steps as any[]) {
      expect(steps).toContain(`${s.n}. ${s.step}`);
      for (const f of s.figures) expect(steps).toContain(`${f.what}: ${pounds(f.pence)}${from(f)}`);
    }
    expect(steps).toContain('Incorporation, online: £100.00');
    expect(steps).toContain('Form TM16, to record a change of ownership: £60.00');
    const contents = screen.getByTestId('due-contents').textContent;
    for (const c of pack.contents) expect(contents).toContain(`${c.what}: ${c.held}`);
  });

  it('says the route\'s refusal where the pack is off on this machine, each with the pack\'s sentence', async () => {
    serve(routes({ [`${API}/calendar`]: due.off, [`${API}/checklist`]: due.off, [`${API}/company-pack`]: due.off }));
    render(<SoleTraderDue />);
    const said = `Failed (HTTP ${due.off.status}): ${due.off.body.detail}`;
    await waitFor(() => expect(screen.getByTestId('due-calendar-failed').textContent).toBe(`The calendar could not be read: ${said}`));
    expect(screen.getByTestId('due-checklist-failed').textContent).toBe(`The checklist could not be read: ${said}`);
    expect(screen.getByTestId('due-company-pack-failed').textContent).toBe(`The company pack could not be read: ${said}`);
    expect(due.off.body.detail.endsWith(SAID)).toBe(true);
  });

  it('names each category\'s boxes for 2025-26, whose form was read, and lists the boxes on each basis', async () => {
    const s = due.summary_2025_26.body;
    serve(routes({ [`${API}/ledger`]: due.ledger, [`${API}/summary?tax_year=2025-26`]: due.summary_2025_26 }));
    render(<SoleTrader />);
    await waitFor(() => expect(screen.getByTestId('summary-boxes')).toBeInTheDocument());
    expect(screen.getByTestId('summary-income').textContent).toContain(`(${boxSaid(s.income.short_pages_box)})`);
    expect(boxSaid(s.income.short_pages_box)).toBe('box 9 of the short pages: turnover');
    const exp = screen.getByTestId('summary-expenses').textContent;
    for (const x of s.expenses as any[]) expect(exp).toContain(boxSaid(x.short_pages_box));
    const bases = screen.getAllByTestId('summary-box-rows');
    expect(bases.length).toBe(s.boxes.bases.length);
    s.boxes.bases.forEach((b: any, i: number) => {
      for (const r of b.rows) expect(bases[i].textContent).toContain(`Box ${r.box} (${r.label}): ${r.said}${r.notes ? ` (the notes: ${r.notes})` : ''}`);
    });
    const actual = s.boxes.bases[0].rows;
    const twenty: any = actual.find((r: any) => r.box === '20');
    const own = actual.filter((r: any) => ['11', '12', '13', '14', '15', '16', '17', '18', '19'].includes(r.box) && r.pence !== null);
    expect(own.reduce((t: number, r: any) => t + r.pence, 0) + s.boxes.groups.reduce((t: number, g: any) => t + g.pence, 0)).toBe(twenty.pence);
    expect(twenty.pence).toBe(s.expenses_total_pence);
    expect(screen.getByTestId('summary-box20').textContent).toBe(s.boxes.box20_only.said);
    //  review 1: the form's own line, since the notes' line says who read them too
    expect(screen.getByTestId('summary-boxes').textContent).toContain(`${s.boxes.form.page_title}, read ${s.boxes.form.read_on} by ${s.boxes.form.read_by})`);
    //  review 1: the notes for 2025-26 were read by the Owner's local session too, and what they say stands beside
    //  its box (box 12's business share of car running costs, box 19's client entertaining) and in general
    const notes = s.boxes.notes;
    expect([notes.page_status, notes.read_by]).toEqual(['READ', "the Owner's local session"]);
    expect(screen.getByTestId('summary-box-notes').textContent).toBe(`${notes.page_title}: read ${notes.read_on} by ${notes.read_by}: ${Object.values(s.boxes.notes_general).join('; ')}`);
    expect(bases[0].textContent).toContain('(the notes: client entertaining is not an allowable expense)');
    expect(screen.getByTestId('summary-pages').textContent).toContain(`${notes.page_title}: read ${notes.read_on} by ${notes.read_by}`);
  });

  it('says integer pence as pounds and pence by integer arithmetic', () => {
    expect(pounds(4700)).toBe('£47.00');
    expect(pounds(9000000)).toBe('£90,000.00');
    expect(pounds(-29)).toBe('-£0.29');
    expect(pounds(0)).toBe('£0.00');
  });

  it('G168 the calendar and the checklist say what could not be read, each in its own place', async () => {
    const torn = { status: 503, body: { detail: 'made-up: the dates file could not be read' } };
    serve(routes({ [`${API}/calendar`]: torn }));
    render(<SoleTraderDue />);
    await waitFor(() => expect(screen.getByTestId('due-calendar').textContent).toContain('The calendar could not be read: Failed (HTTP 503): made-up: the dates file could not be read'));
    await waitFor(() => expect(screen.getByTestId('due-checklist').textContent).toContain(due.checklist.body.kept));
    expect(screen.getByTestId('due-checklist').textContent).not.toContain('could not be read: Failed');
  });
});
