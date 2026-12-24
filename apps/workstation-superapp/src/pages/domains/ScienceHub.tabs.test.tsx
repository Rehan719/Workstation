// G15 (W2310 + W2311, P10.11 clause 5; FU-2667) - the Science Hub's tabs, rendered against the science routes' own
// answers: Discover (the enquiry), Review (review runs), Investigate (the four tools, and the computations' envelopes),
// Explore (the instruments' page), Manage and Verify. Each tab is read here, and the held state a non-review account
// meets: the hold's own sentence, and nothing else of the tab.
// Capture (W1769): ScienceHub.g15.fixture.json - its capture script is not kept; how it was captured: W2310 + W2311
// (merged round G15, P10.11): ScienceHub.g15.fixture.json holds the science routes' answers on a fresh made-up data
// root with sign-in off, the hazard screen reading the suite's test-only placeholder file and every search answered by
// a stand-in adapter (three made-up records; nothing left the machine): GET /api/v1/science/enquiry/modes, POST
// /api/v1/science/enquiry (quick, on the floor), agentic_core/science/enquiry.py run's own answer with a stand-in native
// drafter (one sentence shown, one withheld), POST /api/v1/science/verify, GET /api/v1/science/reviews (empty, then
// with one scoping review), GET /api/v1/science/reviews/{id} after it started and searched, GET
// /api/v1/science/instruments/explore and GET /api/v1/science/runs/envelopes, each answer dumped as the route gave it;
// "held" is the hold's own sentence (agentic_core/holds.py HELD_TEXT). Its capture script is not kept in the tree.
// Capture (W1769): ScienceGmp.g83.fixture.json - its capture script is not kept; how it was captured:
// integration_tests/test_g83_records.py::test_g83_p1025_ (G83, FU-2820) captures GET /api/v1/science/gmp/panel's
// answers with sign-in on by monkeypatch, made-up accounts and stores in the test's folder, its instants fixed, and
// compares the fixture with them on every run (G83_CAPTURE=1 writes it again).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import captured from './ScienceHub.fixture.json';
import g15 from './ScienceHub.g15.fixture.json';
import { ScienceHub } from './ScienceHub';
import gmp from '../../components/science/ScienceGmp.g83.fixture.json';   // G83 (FU-2820)

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const held: Reply = { status: 423, body: g15.held };

const MODES = '/api/v1/science/enquiry/modes';
const ENQUIRY = '/api/v1/science/enquiry';
const VERIFY = '/api/v1/science/verify';
const REVIEWS = '/api/v1/science/reviews';
const EXPLORE = '/api/v1/science/instruments/explore';
const ENVELOPES = '/api/v1/science/runs/envelopes';

function serve(over: Record<string, Reply> = {}) {
  const base: Record<string, Reply> = {
    '/api/v1/science/methodologies': ok(captured.methodologies), '/api/v1/native-ai/status': ok(captured.serving),
    [MODES]: ok(g15.modes), [ENQUIRY]: ok(g15.enquiry_floor), [VERIFY]: ok(g15.verify), [REVIEWS]: ok(g15.reviews_one),
    [`${REVIEWS}/${g15.reviews_one.reviews[0].id}`]: ok(g15.review_opened), [EXPLORE]: ok(g15.explore),
    [ENVELOPES]: ok(g15.envelopes),
  };
  const fn = vi.fn(async (url: string) => {
    const r = (url in over ? over[url] : base[url]) ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  });
  vi.stubGlobal('fetch', fn);
  return fn;
}

function mount(tab?: string) {
  render(
    <MemoryRouter initialEntries={[tab ? `/science?tab=${tab}` : '/science']}>
      <AdaptiveUIProvider>
        <ScienceHub />
      </AdaptiveUIProvider>
    </MemoryRouter>,
  );
}

const HELD_SENTENCE = `This tab is held: ${g15.held.detail}.`;

describe('the Science Hub\'s tabs, rendered against the science routes\' own answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('offers the six tabs, the four tools under Investigate, and the computations\' rerun label', async () => {
    serve();
    mount();
    const tabs = screen.getAllByRole('tab').map(t => t.textContent);
    expect(tabs).toEqual(['Discover', 'Review', 'Investigate', 'Explore', 'Manage', 'Verify']);
    expect(screen.getByRole('tab', { name: 'Investigate' }).getAttribute('aria-selected')).toBe('true');
    for (const tool of ['Research', 'Hypotheses', 'Experiment Design', 'Literature']) {
      expect(screen.getByRole('button', { name: tool })).toBeTruthy();
    }
    await waitFor(() => expect(screen.getByTestId('science-rerun-label').textContent).toBe(
      `A rerun is labelled: ${g15.envelopes.rerun_said}.`));
    expect(g15.envelopes.rerun_said).toBe('rerun on this platform; not an independent replication');
    expect(screen.getAllByTestId('science-envelope')).toHaveLength(Object.keys(g15.envelopes.envelopes.profiles).length);
    fireEvent.click(screen.getByRole('button', { name: 'Experiment Design' }));
    await screen.findByLabelText('Hypothesis to test');
    expect(document.body.textContent).not.toContain('rigorous');
    expect(document.body.textContent).toContain('No study is run or checked here');   // FU-2246
  });

  it('Discover draws the modes\' declared limits, the stages, the verified list first and no synthesis on the floor', async () => {
    serve();
    mount('discover');
    const table = await screen.findByTestId('science-modes-table');
    for (const [k, m] of Object.entries(g15.modes.modes)) expect(table.textContent).toContain(`${k}${(m as any).said}`);
    for (const k of Object.keys(g15.modes.routed)) expect(table.textContent).toContain(k);
    fireEvent.change(screen.getByLabelText('Your question'), { target: { value: 'a made-up g15 question' } });
    fireEvent.click(screen.getByRole('button', { name: 'Ask' }));
    const stages = await screen.findByTestId('science-stages');
    expect(Array.from(stages.querySelectorAll('li')).map(li => li.textContent?.split(':')[0]))
      .toEqual(['screen', 'plan', 'search', 'dedup', 'read', 'verify', 'draft']);
    const verified = screen.getByTestId('science-verified');
    expect(verified.querySelectorAll(':scope > li').length).toBe(g15.enquiry_floor.answer.verified.length);
    expect(verified.textContent).toContain(g15.enquiry_floor.answer.verified[0].words[0]);
    expect(!!(verified.compareDocumentPosition(screen.getByTestId('science-synthesis'))
      & Node.DOCUMENT_POSITION_FOLLOWING)).toBe(true);
    expect(screen.getByTestId('science-synthesis').textContent).toContain('no synthesis');
    expect(g15.enquiry_floor.answer.verified.every((r: any) => r.levels.every((l: any) => l.level !== 'E'))).toBe(true);
  });

  it('Discover lists a withheld sentence with why, beside the sentences that cite a held span', async () => {
    serve({ [ENQUIRY]: ok(g15.enquiry_drafted) });
    mount('discover');
    fireEvent.change(await screen.findByLabelText('Your question'), { target: { value: 'a made-up g15 question' } });
    fireEvent.click(screen.getByRole('button', { name: 'Ask' }));
    const withheld = await screen.findByTestId('science-withheld');
    const w = g15.enquiry_drafted.answer.synthesis.withheld[0];
    expect(withheld.textContent).toBe(`Withheld: ${w.sentence} (${w.why})`);
    expect(screen.getByTestId('science-synthesis').textContent)
      .toContain(g15.enquiry_drafted.answer.synthesis.sentences[0].sentence);
  });

  it('Verify draws each reference\'s levels in words and the text with the unresolved reference withheld', async () => {
    serve();
    mount('verify');
    fireEvent.change(await screen.findByLabelText('A reference list or a text'), { target: { value: 'See 10.5555/x' } });
    fireEvent.click(screen.getByRole('button', { name: 'Check the references' }));
    const refs = await screen.findAllByTestId('science-verify-ref');
    expect(refs).toHaveLength(g15.verify.references.length);
    expect(screen.getByTestId('science-verify-text').textContent).toBe(g15.verify.text.text);
    expect(g15.verify.text.text).toContain('[reference withheld: it did not resolve at a provider]');
  });

  it('Review lists the runs with their labels, the appraisal forms that do not open, and the counts from the records', async () => {
    serve();
    mount('review');
    const forms = await screen.findByTestId('science-appraisal-forms');
    for (const f of g15.reviews_one.appraisal_forms) expect(forms.textContent).toContain(`${f.name}: ${f.said}`);
    expect(screen.getByTestId('science-review-label').textContent).toBe('scoping review');
    fireEvent.click(screen.getByRole('button', { name: g15.reviews_one.reviews[0].title }));
    const flow = await screen.findByTestId('science-review-flow');
    expect(flow.textContent).toContain(String(g15.review_opened.flow.identification.records_identified));
    expect(flow.textContent).toContain("counts from this run's records");
  });

  it('Explore shows the instrument\'s not-cleared sentence and its rejected and refused rows, and no figure', async () => {
    serve();
    mount('explore');
    const status = await screen.findByTestId('science-instrument-status');
    expect(status.textContent).toBe('design recorded; not cleared; nothing built');
    const rows = screen.getAllByTestId('science-instrument-row').map(r => r.textContent);
    expect(rows).toEqual(g15.explore.instruments[0].rejected_and_refused.map((r: any) => `${r.claim_status}: ${r.wording}`));
    expect(document.body.textContent).not.toMatch(/\d+\s*%\s*match/i);
    expect(screen.getByTestId('science-atlas').textContent).toBe(g15.explore.atlas);
  });

  //  CHANGED ON PURPOSE (G25, W2314): the library is built; Manage says it is the person's own and draws its panel
  it('Manage says the library is the person\'s own and draws its panel', async () => {
    serve();
    mount('manage');
    expect(screen.getByTestId('science-manage').textContent).toContain('private to you');
    expect(await screen.findByTestId('science-refused-library')).toBeTruthy();
  });

  it.each([['discover', MODES], ['verify', MODES], ['review', REVIEWS]])(
    'a non-review account meets %s held: the hold\'s own sentence and nothing else of the tab', async (tab, url) => {
      serve({ [url]: held });
      mount(tab);
      const p = await screen.findByTestId(`science-held-${tab}`);
      expect(p.textContent).toBe(HELD_SENTENCE);
      expect(screen.queryByTestId(`science-${tab}`)).toBeNull();
      expect(screen.queryByRole('button', { name: /Ask|Check the references|Make the review run/ })).toBeNull();
    });
  //  G83 (FU-2820, P10.25) - the GMP panel is on the Manage tab: the administrator's answer from the panel's own route
  //  (ScienceGmp.g83.fixture.json, captured by test_g83_p1025_); another account's 404 draws nothing (ScienceGmp.g83.test.tsx)
  it('the Manage tab carries the GMP panel, drawn from its route', async () => {
    serve({ '/api/v1/science/gmp/panel': ok(gmp.administrator) });
    mount('manage');
    await waitFor(() => expect(screen.getByTestId('science-gmp').textContent).toContain(gmp.administrator.said));
    expect(screen.getAllByTestId('science-gmp-record')).toHaveLength(gmp.administrator.records.length);
  });
});
