// G115b (FU-3179, P18.9 part 2) — EACH SOLUTION KIT'S PAGE, RENDERED, COMPLETES ONE WORKFLOW AND SURVIVES A RELOAD.
//
// The five kits (agentic_core/vbs/kits.py: appointments, catalogue and orders, courses, intake and proposals,
// requests and reports) are pages the entity's own web app generator writes, with the kit's vanilla script. Their
// guards read the written bytes; none ran a page. This runs each page as the generator wrote it
// (EntityKits.fixture.json, captured by scripts/round_tools/captures/g115b_capture.py from made-up entities, each with
// a made-up offer) in jsdom: the page's own data, the kit's own script, the browser's own storage. One workflow per
// kit is completed through the page's own buttons, the page is loaded again, and what was entered is still there.
// The page makes no network call (fetch and XMLHttpRequest are stood in, and never called); the offer shows a price
// only where its owner approved one; the courses kit asks no age, refuses an enrolment not declared 18 or over and keeps no age.
import { screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import captured from './EntityKits.fixture.json';

type Page = { name: string; index_html: string };
const pages = captured.pages as Record<string, Page>;
const KIT_JS = captured.kit_js as string;
const KITS = ['appointments', 'catalogue_orders', 'courses', 'intake_proposals', 'requests_reports'];

let calls: string[] = [];
beforeEach(() => {
  localStorage.clear();
  calls = [];
  vi.stubGlobal('fetch', vi.fn(async (u: unknown) => { calls.push(`fetch ${String(u)}`); throw new Error('no network'); }));
  vi.stubGlobal('XMLHttpRequest', vi.fn(() => { calls.push('xhr'); throw new Error('no network'); }));
});
afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = '';
});

function dataOf(kit: string): any {
  const html = pages[kit].index_html;
  const m = html.match(/<script type="application\/json" id="appdata">([\s\S]*?)<\/script>/);
  return JSON.parse(m ? m[1] : '{}');
}

//  the page's body as written (a script set by innerHTML does not run), then the kit's own script, as the page loads it
function load(kit: string) {
  const html = pages[kit].index_html;
  document.body.innerHTML = html.slice(html.indexOf('<body>') + 6, html.indexOf('</body>'));
  // eslint-disable-next-line no-new-func
  new Function(KIT_JS)();
}
const reload = load;

function type(id: string, value: string) {
  const el = document.getElementById(id) as HTMLInputElement | null;
  if (!el) throw new Error(`the page has no field ${id}`);
  el.value = value;
}
function press(name: string) {
  screen.getByRole('button', { name }).click();
}
function tab(label: string) {
  const b = Array.from(document.querySelectorAll('nav button')).find((x) => x.textContent === label) as HTMLButtonElement;
  if (!b) throw new Error(`no tab ${label}`);
  b.click();
}
async function says(text: string) {
  await waitFor(() => expect(document.getElementById('app')?.textContent).toContain(text));
}
function stored(kit: string): any {
  return JSON.parse(localStorage.getItem(dataOf(kit).kit.store_key) || 'null');
}

describe('G115b: each kit page, as generated', () => {
  it('has one capture per kit, and each page shows only its archetype\'s modules', async () => {
    expect(Object.keys(pages).sort()).toEqual([...KITS].sort());
    for (const kit of KITS) {
      load(kit);
      const k = dataOf(kit).kit;
      expect(k.kit).toBe(kit);
      await waitFor(() => expect(document.querySelectorAll('nav button').length).toBe(Object.keys(k.modules).length));
      const labels = Array.from(document.querySelectorAll('nav button')).map((b) => b.textContent);
      expect(labels).toEqual(Object.keys(k.modules).map((m) => k.modules[m].label));
      expect(pages[kit].index_html).toContain("connect-src 'none'");
      document.body.innerHTML = '';
    }
  });

  it('appointments: a booking is requested, confirmed, and still there after a reload', async () => {
    load('appointments');
    await says('Sports massage');
    await says('45 an hour');
    await says('Price on request');
    press('Book an appointment');
    await says('Request the booking');
    type('bk-who', 'A Made Up Client');
    type('bk-day', '2027-01-04');
    type('bk-time', '10:00');
    press('Request the booking');
    await says('Booking requested.');
    press('Confirm');
    await says('confirmed');
    reload('appointments');
    tab('Scheduling');
    await says('Sports massage for A Made Up Client');
    await says('confirmed');
    expect(stored('appointments').db.bookings).toHaveLength(1);
    expect(calls).toEqual([]);
  });

  it('catalogue_orders: an order is requested with no payment, and survives a reload', async () => {
    load('catalogue_orders');
    await says('Sourdough loaf');
    press('Place an order');
    await says('Payment is not available in this app');
    type('or-who', 'A Made Up Customer');
    type('or-qty', '2');
    press('Request the order');
    await says('Order requested.');
    reload('catalogue_orders');
    tab('Orders');
    await says('2 x Sourdough loaf for A Made Up Customer');
    expect(stored('catalogue_orders').db.orders[0].state).toBe('requested');
    expect(document.body.innerHTML).not.toMatch(/checkout|card number|pay now/i);
    expect(calls).toEqual([]);
  });

  it('courses: an enrolment not declared 18 or over is refused, an adult\'s is kept with no age, and survives a reload', async () => {
    load('courses');
    await says('120 for ten evenings');
    press('Enrol on a course');
    await says('adults only');
    //  G115b review 1 - no age and no date of birth is asked: the learner ticks "I am 18 or over" themselves
    expect(document.querySelector('#app input[type="number"], #app input[type="date"], #en-age')).toBeNull();
    expect((document.getElementById('en-adult') as HTMLInputElement).checked).toBe(false);
    await says('I am 18 or over');
    type('en-who', 'A Made Up Learner');
    press('Ask to enrol');
    await says('Refused: this course is for adults only');
    expect(stored('courses')).toBeNull();
    type('en-who', 'A Made Up Adult');
    (document.getElementById('en-adult') as HTMLInputElement).checked = true;
    press('Ask to enrol');
    await says('Enrolment requested.');
    const kept = stored('courses').db.enrolments;
    expect(kept).toHaveLength(1);
    expect(Object.keys(kept[0]).sort()).toEqual(['at', 'state', 'what', 'who']);
    expect(JSON.stringify(kept)).not.toContain('"age"');
    reload('courses');
    tab('Scheduling');
    await says('Bookkeeping for adults for A Made Up Adult');
    expect(calls).toEqual([]);
  });

  it('intake_proposals: a brief moves to a proposal, a document is kept, and both survive a reload', async () => {
    load('intake_proposals');
    await says('Garden design proposal');
    press('Describe what you need');
    type('br-who', 'A Made Up Firm');
    type('br-what', 'A courtyard garden');
    press('Describe it');
    await says('Brief received.');
    press('Proposal drafted');
    await says('proposal drafted');
    tab('Documents');
    type('doc-title', 'Courtyard proposal');
    type('doc-for', 'A Made Up Firm');
    type('doc-body', 'Two beds and a path.');
    press('Keep it');
    await says('Kept as a draft.');
    press('Mark final');
    await says('final');
    reload('intake_proposals');
    tab('Projects and workflows');
    await says('A courtyard garden - A Made Up Firm');
    await says('proposal drafted');
    tab('Reporting');
    await waitFor(() => expect(document.getElementById('report')?.textContent).toContain('Briefs'));
    expect(stored('intake_proposals').db.documents[0].state).toBe('final');
    expect(calls).toEqual([]);
  });

  it('requests_reports: a report is made, moved on, and survives a reload', async () => {
    load('requests_reports');
    await says('Repair visit');
    press('Make a request or report a fault');
    type('rq-kind', 'report');
    type('rq-who', 'A Made Up Tenant');
    type('rq-what', 'A dripping tap');
    type('rq-where', 'Flat 2');
    press('Make it');
    await says('Kept as open.');
    tab('Projects and workflows');
    press('Move to in progress');
    await says('in progress');
    reload('requests_reports');
    tab('Projects and workflows');
    await says('report: A dripping tap (Flat 2) - A Made Up Tenant');
    await says('in progress');
    expect(calls).toEqual([]);
  });

  it('keeps each business\'s records under its own key: one kit never reads another\'s', async () => {
    load('appointments');
    press('Book an appointment');
    type('bk-who', 'Only Here');
    press('Request the booking');
    await says('Booking requested.');
    load('catalogue_orders');
    tab('Orders');
    await says('No orders yet.');
    expect(dataOf('appointments').kit.store_key).not.toBe(dataOf('catalogue_orders').kit.store_key);
  });
});
