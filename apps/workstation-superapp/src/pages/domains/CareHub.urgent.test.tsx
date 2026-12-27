// W1816 (P5.13 clause 3) — Care's urgent routes, from the one list, drawn before anything else of every Care answer.
//
// Each Care answer carries the urgent routes first (`urgent`: someone seriously ill or injured, a mental health crisis,
// someone getting worse), each step in the words of the NHS website's page that gives it. The page draws them before
// the answer's heading, its badge and tier box, its score or hold, and its text; on the risk page the text, which opens
// with the 999 line, then comes before the score. Mounted against the Care routes' own answers recaptured with their
// routes (CareHub.urgent.fixture.json, captured by scripts/round_tools/captures/w1816_capture.py on a fresh store), and
// the page's own reads from CareHub.fixture.json (W976's capture and the rounds after it). W1760 review 1: each answer
// opens with the server's 999 line (danger_first), drawn first, above the routes.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import { DANGER_LINE, STEPS_NOT_SHOWN } from '../../components/NidirectSteps';
import { URGENT_MISSING } from '../../components/UrgentRoutes';
import page from './CareHub.fixture.json';
import answers from './CareHub.urgent.fixture.json';
import { CareHub } from './CareHub';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const OPTIONS: Record<string, unknown> = {
  '/api/v1/care/handover': page.review_handover, '/api/v1/care/risk-assess': page.review_risk,
  '/api/v1/care/care-plan': page.review_care_plan, '/api/v1/care/safeguarding': page.review_safeguarding,
};
function serve() {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const reply = ({ status, body }: Reply) => ({ ok: status < 400, status, statusText: '', json: async () => body });
    if (url === '/api/v1/care/tools') return reply(ok(page.tools));
    if (url === '/api/v1/care/hazards') return reply(ok(page.hazards));
    if (url === '/api/v1/native-ai/status') return reply(ok(page.status));
    const ep = decodeURIComponent(url.replace('/api/v1/review-options?endpoint=', ''));
    if (ep in OPTIONS) return reply(ok(OPTIONS[ep]));
    return reply({ status: 404, body: { detail: `not served in this test: ${url}` } });
  }));
}
function mount() {
  render(<MemoryRouter><AdaptiveUIProvider><CareHub /></AdaptiveUIProvider></MemoryRouter>);
}
const before = (a: Element, b: Element) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
const OBS = 'resp_rate: 22\nspo2: 93\noxygen: air\nsystolic_bp: 105\npulse: 112\ntemp: 38.4\nconsciousness: alert';

async function ask(kind: string) {
  await screen.findAllByTestId('care-source-tool');
  if (kind === 'risk') {
    fireEvent.click(screen.getByRole('button', { name: 'Risk Assess' }));
    fireEvent.change(await screen.findByLabelText('Observations / data (key: value per line)'), { target: { value: OBS } });
    fireEvent.click(screen.getByRole('button', { name: /Assess risk/ }));
  } else if (kind === 'safeguarding') {
    fireEvent.click(screen.getByRole('button', { name: 'Safeguarding' }));
    fireEvent.change(await screen.findByLabelText('Who is the concern about?'), { target: { value: 'an adult' } });
    fireEvent.change(screen.getByLabelText('Safeguarding concern'), { target: { value: 'W1816 made up' } });
    fireEvent.click(screen.getByRole('button', { name: /Set out the process/ }));
  } else if (kind === 'care-plan') {
    fireEvent.click(screen.getByRole('button', { name: 'Care Plan' }));
    fireEvent.change(await screen.findByLabelText('Care needs (one per line)'), { target: { value: 'W1816 made-up need' } });
    fireEvent.click(screen.getByRole('button', { name: /Build care plan/ }));
  } else {
    fireEvent.change(await screen.findByLabelText('Patient summary'), { target: { value: 'W1816 made-up 84F' } });
    fireEvent.change(screen.getByLabelText('Current situation'), { target: { value: 'W1816 made up' } });
    fireEvent.click(screen.getByRole('button', { name: /Compose handover/ }));
  }
}

const CASES: [string, string, any][] = [
  ['a NEWS2 score for training', 'risk', answers.news2_training],
  ['a NEWS2 score held for someone\'s care', 'risk', answers.news2_held],
  ['a concern about a child', 'safeguarding', answers.safeguarding_child],
  ['a concern about an adult', 'safeguarding', answers.safeguarding_adult],
  ['a care plan organiser\'s draft', 'care-plan', answers.care_plan],
  ['a clinical handover\'s draft', 'handover', answers.handover],
];

describe('CareHub draws Care\'s urgent routes before every answer (W1816)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it.each(CASES)('%s: the three routes first, each step in its page\'s words, the 999 line first', async (_n, kind, got) => {
    serve();
    vi.spyOn(axios, 'post').mockResolvedValue({ data: got } as never);
    mount();
    await ask(kind);
    const box = await screen.findByTestId('care-urgent');
    //  W1760 review 1 - the server's 999 line is the first thing drawn of the answer, before the routes
    const first = within(box).getByTestId('care-danger-first');
    expect(first.textContent).toBe(got.danger_first);
    expect(got.danger_first).toBe('If anyone is in immediate danger, call 999 now.');
    expect(box.textContent?.startsWith('If anyone is in immediate danger, call 999 now.')).toBe(true);
    const routes = within(box).getAllByTestId('urgent-route');
    expect(before(first, routes[0])).toBe(true);
    expect(routes.map(r => within(r).getByTestId('urgent-situation').textContent)).toEqual(got.urgent.map((u: any) => u.situation));
    expect(within(box).getAllByTestId('urgent-step').map(s => s.textContent)).toEqual(got.urgent.flatMap((u: any) => u.steps));
    expect(within(box).getAllByTestId('urgent-step')[0].textContent).toContain('999');
    expect(within(box).getAllByTestId('urgent-not-read').map(s => s.textContent)).toEqual(
      got.urgent.map((u: any) => `Not read: ${u.not_read_said}.`));
    //  before the answer's text, its tier box and, on the risk page, its score or its hold
    const text = screen.getByTestId('tool-result-text');
    expect(before(box, text)).toBe(true);
    const tier = screen.queryByTestId('domain-review-tier');
    if (tier) expect(before(box, tier)).toBe(true);
    const held = screen.queryByTestId('care-held');
    const score = screen.queryByTestId('care-score');
    if (kind === 'risk') {
      expect(held || score).not.toBeNull();
      expect(before(box, (held || score) as Element)).toBe(true);
      expect(text.textContent?.startsWith('If anyone is in immediate danger, call 999 now.')).toBe(true);
      if (score) expect(before(text, score)).toBe(true);
    }
  });

  //  G174 (FU-3016) - nidirect's steps: a block for Northern Ireland only, a 999 line first, the text to the character.
  //  G174 review 1 - 999 and whom to call are open, never behind a press; and no number of its anywhere else on the page
  it.each(CASES)('%s: Northern Ireland\'s steps are drawn apart, 999 and whom to call open, and nowhere among England\'s', async (_n, kind, got) => {
    serve();
    vi.spyOn(axios, 'post').mockResolvedValue({ data: got } as never);
    mount();
    await ask(kind);
    const box = await screen.findByTestId('care-urgent');
    const want = [...got.urgent.map((u: any) => u.northern_ireland), got.northern_ireland].filter(Boolean);
    expect(want).toHaveLength(kind === 'safeguarding' ? 3 : 2);
    const drawn = within(box).getAllByTestId('ni-steps');
    expect(drawn).toHaveLength(want.length);
    drawn.forEach((el, i) => {
      const b = want[i];
      expect(within(el).getByTestId('ni-heading').textContent).toBe("If you are in Northern Ireland: nidirect's steps, in nidirect's own words");
      expect(within(el).getByTestId('ni-not-for').textContent).toContain('not for England, Scotland or Wales');
      const first = within(el).getByTestId('ni-first');
      expect(first.textContent).toBe(b.first.text);
      expect(first.textContent).toContain('999');
      //  nothing a person in danger needs is inside a <details>: the 999 line, whom to call, the page's address
      const open = within(el).queryByTestId('ni-open') || within(el).getByTestId('ni-text');
      for (const shown of [first, open, within(el).getByTestId('ni-not-for'), within(el).getByTestId('ni-page'), within(el).getByTestId('ni-licence')]) {
        expect(shown.closest('details')).toBeNull();
      }
      expect(before(first, open)).toBe(true);
      expect(open.textContent).toMatch([/Phone First service/, /0808 808 8000/, kind === 'safeguarding' && got.concern_about === 'an adult'
        ? /028 9504 9999/ : /Gateway Services teams/][i]);
      //  what is folded is named on its own line, and closed; a block whose whole text is open folds nothing
      const whole = within(el).queryByTestId('ni-whole') as HTMLDetailsElement | null;
      expect(!!whole).toBe(b.open_text !== b.text);
      if (whole) {
        expect(whole.open).toBe(false);
        expect(whole.querySelector('summary')?.textContent).toBe(b.whole_said);
      }
      expect(within(el).getByTestId('ni-first-said').textContent).toBe(`(${b.first.said})`);
      const text = within(el).getByTestId('ni-text');
      expect(before(first, text)).toBe(true);
      //  the copied text whole and in its order: only the marks (stars, a list's dash, brackets, a table's bars) are gone
      const bare = (s: string) => s.replace(/\s+/g, '');
      expect(bare(text.textContent || '')).toBe(bare(b.text.split('\n').filter((l: string) => !/^\| --- /.test(l))
        .map((l: string) => (l.startsWith('|') ? l.split('|').join('') : l.replace(/^- /, '').replace(/^\*\*(.*)\*\*$/, '$1')))
        .join('\n').replace(/<(https:[^>]+)>/g, '$1')));
      expect([...text.querySelectorAll('a')].map(a => a.getAttribute('href'))).toEqual(
        [...b.text.matchAll(/<(https:[^>]+)>/g)].map((m: any) => m[1]));
      expect(within(el).getByTestId('ni-licence').textContent).toContain('Open Government Licence');
      expect(within(el).getByTestId('ni-page').textContent).toContain(b.page);
      expect(within(el).getByTestId('ni-page').textContent).toContain(b.modified);
    });
    if (got.concern_about === 'a child or young person') {
      const child = drawn[2];
      expect(within(child).getByTestId('ni-first').textContent).toBe(got.danger_first);
      expect(within(child).getByTestId('ni-first-said').textContent).toContain("this platform's own line, not nidirect's");
      expect(within(child).getByTestId('ni-text').textContent).not.toContain('999');
    }
    //  England's steps are said as England's, right above them, and the rest of the page holds no number of the blocks
    within(box).getAllByTestId('urgent-steps-for').forEach(p => expect(p.textContent).toMatch(/^For England,/));
    expect(within(box).getAllByTestId('urgent-steps-for')).toHaveLength(got.urgent.length);
    drawn.forEach(el => el.remove());
    expect(document.body.textContent).not.toMatch(/028 9\d|028 [37]\d|0808 808 8000|0800 1111|116 123/);
  });

  it('a copy that could not be read whole is said in its place, with the 999 line and the page\'s address', async () => {
    serve();
    const urgent = answers.handover.urgent.map((u: any) => (u.northern_ireland ? { ...u, northern_ireland: {
      ...u.northern_ireland, text: null, open_text: null, title: null, modified: null, licence: null, not_shown: 'g174 not shown' } } : u));
    vi.spyOn(axios, 'post').mockResolvedValue({ data: { ...answers.handover, urgent } } as never);
    mount();
    await ask('handover');
    const el = (await screen.findAllByTestId('ni-steps'))[0];
    expect(within(el).getByTestId('ni-not-shown').textContent).toBe('g174 not shown');
    expect(within(el).queryByTestId('ni-text')).toBeNull();
    expect(within(el).getByTestId('ni-first').textContent).toContain('999');
    expect(el.querySelector('a')?.getAttribute('href')).toContain('https://www.nidirect.gov.uk/articles/');
  });

  it('a block that carries nothing still says 999, the page\'s address and that the steps are not shown', async () => {
    serve();
    const urgent = answers.handover.urgent.map((u: any) => (u.northern_ireland
      ? { ...u, northern_ireland: { nation: 'Northern Ireland', heading: u.northern_ireland.heading, page: u.northern_ireland.page } } : u));
    vi.spyOn(axios, 'post').mockResolvedValue({ data: { ...answers.handover, urgent } } as never);
    mount();
    await ask('handover');
    for (const el of await screen.findAllByTestId('ni-steps')) {
      expect(within(el).getByTestId('ni-first').textContent).toBe(DANGER_LINE);
      expect(within(el).getByTestId('ni-not-shown').textContent).toBe(STEPS_NOT_SHOWN);
      expect(el.querySelector('a')?.getAttribute('href')).toContain('https://www.nidirect.gov.uk/articles/');
      expect(el.querySelector('details')).toBeNull();
    }
  });

  it.each(['handover', 'care-plan', 'risk', 'safeguarding'])('%s: with no answer at all the page still says to call 999', async kind => {
    serve();
    vi.spyOn(axios, 'post').mockRejectedValue(new Error('Network Error'));
    mount();
    const line = await screen.findByTestId('care-danger-always');
    expect(line.textContent).toBe(answers.handover.danger_first);
    await ask(kind);
    const failed = await screen.findByTestId('tool-error');
    expect(screen.queryByTestId('care-urgent')).toBeNull();
    expect(before(screen.getByTestId('care-danger-always'), failed)).toBe(true);
    expect(screen.getByTestId('care-danger-always').closest('details')).toBeNull();
  });

  it('an answer that carries no urgent routes is said with the 999 line in their place, first', async () => {
    serve();
    const { urgent: _u, ...without } = answers.handover;
    vi.spyOn(axios, 'post').mockResolvedValue({ data: without } as never);
    mount();
    await ask('handover');
    const box = await screen.findByTestId('care-urgent');
    await waitFor(() => expect(within(box).getByTestId('urgent-missing').textContent).toBe(URGENT_MISSING));
    //  W1760 review 1 - and the 999 line it carries is still drawn first
    expect(before(within(box).getByTestId('care-danger-first'), within(box).getByTestId('urgent-missing'))).toBe(true);
    expect(before(box, screen.getByTestId('tool-result-text'))).toBe(true);
  });
});
