// G168 (FU-3445, FU-2171) - THE ENTERPRISE PAGES: what was held, refused, not read or left undone, said where a founder
// decides. Every page is rendered against its routes' captured answers (the fixtures imported below) with one part of
// one answer changed; a captured answer is never edited on disk. Virtual WST and made-up words throughout.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { BoardOfDirectors } from '../pages/enterprise/BoardOfDirectors';
import board from '../pages/enterprise/BoardOfDirectors.fixture.json';
import { BusinessPlan } from '../pages/enterprise/BusinessPlan';
import plans from '../pages/enterprise/BusinessPlan.fixture.json';
import { ChangeControlAgency } from '../pages/enterprise/ChangeControlAgency';
import cca from '../pages/enterprise/ChangeControlAgency.records.fixture.json';
import { TransferPanel } from '../pages/enterprise/EconomyOperations';
import moves from '../pages/enterprise/EconomyOperations.transfers.fixture.json';
import { ServiceContracts } from '../pages/enterprise/ServiceContracts';
import work from '../pages/enterprise/ServiceContracts.lifecycle.fixture.json';
import { VSBCockpit } from '../pages/enterprise/VSBCockpit';
import chat from '../pages/enterprise/VSBCockpit.chat.fixture.json';
import chief from '../pages/enterprise/VSBCockpit.chief.fixture.json';
import { VSBEconomy } from '../pages/enterprise/VSBEconomy';
import fee from '../pages/enterprise/VSBEconomy.fee.fixture.json';
import econ from '../pages/enterprise/VSBEconomy.fixture.json';
import { VSBSpawnStudio } from '../pages/enterprise/VSBSpawnStudio';
import spawn from '../pages/enterprise/VSBSpawnStudio.fixture.json';
import { GenesisJourney } from '../pages/synthesis/GenesisJourney';
import genesis from '../pages/synthesis/GenesisJourney.fixture.json';
import { UNREAD, WHY, no, ok, serve } from './__tests__/answers';

type Answer = { status: number; body: any };
type Kept = { vsb_id: string; answers: Record<string, Answer> };
const press = (id: string) => fireEvent.click(screen.getByTestId(id));

// axios pages: each GET answered by the captured answers, `over` laid on top; each POST only from `posts`
function axiosServe(kept: Kept, over: Record<string, (b: any) => any> = {}, refused: Record<string, Answer> = {}, posts: Record<string, Answer> = {}) {
  const refuse = (a: Answer) => Object.assign(new Error(`Request failed with status code ${a.status}`), { isAxiosError: true, response: { status: a.status, data: a.body } });
  const answer = (a: Answer | undefined, url: string, any?: unknown) => {
    const r = a ?? { status: 404, body: { detail: `not served here: ${url}` } };
    if (r.status >= 400 && !any) throw refuse(r);
    return { status: r.status, data: r.body };
  };
  vi.spyOn(axios, 'get').mockImplementation(async (url: string, config?: any) => {
    const key = config?.params ? `${url}?${new URLSearchParams(config.params).toString()}` : url;
    const a = refused[key] ?? kept.answers[key];
    return answer(a && over[key] ? { ...a, body: over[key](a.body) } : a, key, config?.validateStatus);
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string, _b?: unknown, config?: any) => answer(posts[url], url, config?.validateStatus));
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served here: ${url}` }) })));
}
const cockpit = (tab: string) => render(<MemoryRouter initialEntries={[`/cockpit?tab=${tab}`]}><VSBCockpit /></MemoryRouter>);
const K = chief as unknown as Kept;
const V = K.vsb_id;

describe('G168 the cockpit says what was not read, not added, not scored or not in the figures', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); localStorage.clear(); });

  it('G168 the organisation tab says no company is formed', async () => {
    axiosServe(K, { [`/api/v1/vsb/${V}`]: d => ({ ...d, no_company_formed: 'made-up: a template, no company is formed' }) });
    cockpit('org');
    await waitFor(() => expect(screen.getByTestId('cockpit-no-company-formed').textContent).toContain('made-up: a template, no company is formed'));
  });

  it('G168 the chief tab says a work budget not read and why an objective was not added', async () => {
    axiosServe(K, {}, { [`/api/v1/vsb/${V}/work-budget`]: { status: 503, body: { detail: 'made-up: the budget file is torn' } } },
      { [`/api/v1/vsb/${V}/chief/instruct`]: { status: 200, body: { ...(chief.instructed.body as any), objectives_not_added_reason: 'made-up: the plan could not be read, so nothing was added' } } });
    cockpit('chief');
    await waitFor(() => expect(screen.getByTestId('cockpit-entity-budget-error').textContent).toContain('made-up: the budget file is torn'));
    fireEvent.change(await screen.findByPlaceholderText(/^Give the Chief an instruction/), { target: { value: chief.ask.instruction } });
    fireEvent.click(screen.getByRole('button', { name: /Issue instruction/ }));
    await waitFor(() => expect(screen.getByTestId('objectives-not-added').textContent).toBe('made-up: the plan could not be read, so nothing was added'));
  });

  it('G168 a plan that could not be read is not drawn as an empty tab', async () => {
    axiosServe(K, {}, { [`/api/v1/business-plan?scope=${V}`]: { status: 503, body: { detail: 'made-up: the plan file is torn' } } });
    cockpit('plan');
    const card = await screen.findByTestId('cockpit-plan-unreadable');
    expect(card.textContent).toContain('made-up: the plan file is torn');
    expect(card.textContent).toContain('Nothing was overwritten.');
  });

  it('G168 the economy tab says how far the pots are from the book of record, and that the reserve fund is less than its tile', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    axiosServe(K, { [`/api/v1/economy/ledger/${V}`]: l => ({ ...l, balances: { ...l.balances, reserves: 2020 }, reserve_fund_wst: 2019,
      revenue_reconciliation: { ...l.revenue_reconciliation, difference_wst: 5000, pots_revenue_before_double_entry_wst: 5000 } }) });
    cockpit('economy');
    await waitFor(() => expect(screen.getByTestId('ledger-reconciliation-gap').textContent).toContain('The pots hold 5,000 more: 5,000 recorded before double-entry began'));
    await waitFor(() => expect(screen.getByTestId('ledger-reserve-split').textContent).toContain('The reserve fund holds 2,019 WST now'));
  });

  it('G168 the deliverables tab says no website was made, and a website that would not open says why', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    const list = (has: boolean) => (b: any) => ({ ...b, entities: b.entities.map((v: any) => ({ ...v, has_website: has })) });
    axiosServe(K, { '/api/v1/vsb': list(false) });
    const first = cockpit('deliverables');
    await waitFor(() => expect(screen.getByTestId('cockpit-website-none').textContent).toBe('No website has been made for this enterprise yet.'));
    first.unmount();
    vi.restoreAllMocks();
    axiosServe(K, { '/api/v1/vsb': list(true) });
    cockpit('deliverables');
    fireEvent.click(await screen.findByTestId('cockpit-website-open'));
    await waitFor(() => expect(screen.getByTestId('cockpit-website-error').textContent).toContain('website/page/index'));
  });

  it('G168 the transformation tab says a ledger count not read, a review pending, a pillar not re-scored and a component not recognised', async () => {
    axiosServe(K, { '/api/v1/economy/living-vsbs': b => ({ ...b, living_vsbs: b.living_vsbs.map((r: any) => ({ ...r, ledger_cycles: null, ledger_cycles_unavailable: 'made-up: the ledger is torn' })) }),
      [`/api/v1/vsb/${V}`]: d => ({ ...d, evolution_pending_cca: 'cca-g168' }) }, {}, {
      [`/api/v1/vsb/${V}/evolution/apply`]: { status: 200, body: { applied: true, cca_id: 'cca-g168', mutations_applied: 1, generation: 1, generation_advanced: true,
        living_pillar_rescore: { rescored: false, refused: 'made-up: no model scored it' } } },
      '/api/v1/bto/configure': { status: 200, body: { entity_name: 'made-up', component_count: 0, components: {}, resource_count: 0, unknown_components: ['made-up part'] } } });
    cockpit('transform');
    await waitFor(() => expect(screen.getByTestId('cockpit-ledger-unavailable').textContent).toBe('The ledger count is NOT zero — it could not be read: made-up: the ledger is torn'));
    await waitFor(() => expect(screen.getByTestId('cockpit-evolution-pending').textContent).toContain('change record cca-g168 is awaiting your decision'));
    press('cockpit-apply-evolution');
    await waitFor(() => expect(screen.getByTestId('cockpit-apply-pillar').textContent).toContain('not re-scored (made-up: no model scored it)'));
    const parts = (K.answers['/api/v1/bto/components'].body as any).components;
    fireEvent.click(screen.getByRole('button', { name: parts[0].label || parts[0].id }));
    fireEvent.click(screen.getByRole('button', { name: /Configure build/ }));
    await waitFor(() => expect(screen.getByTestId('cockpit-bto-unknown').textContent).toBe('Not recognised, and in neither count: made-up part'));
  });

  it('G168 an attached image that was not read says so beside the reply', async () => {
    const C = chat as unknown as Kept;
    axiosServe(C, {}, {}, { '/api/v1/avatar/chat': { status: 200, body: { ...(chat.answered.body as any), image_understood: false, image_status: 'blocked_by_policy' } } });
    const { container } = cockpit('chat');
    const box = await screen.findByPlaceholderText('Ask about this enterprise…');
    const file = new File([new Uint8Array([1, 2, 3])], 'made-up.png', { type: 'image/png' });
    fireEvent.change(container.querySelector('input[type="file"]')!, { target: { files: [file] } });
    await screen.findByText(/made-up\.png/);
    fireEvent.change(box, { target: { value: 'made-up question' } });
    fireEvent.click(screen.getByRole('button', { name: /^Send$/ }));
    await waitFor(() => expect(screen.getByTestId('cockpit-image-not-read').textContent).toBe('image not sent, not read'));
  });
});

describe('G168 a hold says whose decision it waits for, or that none is waiting', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  const governed = { ...moves.held.body.governance } as any;
  it.each([['decided_concurrently', { decided_concurrently: true }, /ran\. (Run|Transfer)/], ['rejected', { status: 'rejected_by_change_control', rejected_by: 'health_threshold_rule' }, /organism-health threshold rule/],
    //  one part of the captured answer is varied here, with a made-up value
    ['follows', { follows_rejection: 'cca-before' }, /it follows the rejection of cca-before/]])('G168 a cycle and a transfer held: %s', async (_n, part, said) => {
    const g = { ...governed, ...part };
    const e = fee.entity as any;
    const get = Object.fromEntries(Object.entries(e.opening).map(([k, v]) => [`GET ${k}`, v]));
    const [A] = moves.entities.map(x => x.vsb_id);
    serve({ ...get, 'POST /api/v1/economy/cycle': ok({ cycle: null, governance: g }) } as any);
    const page = render(<MemoryRouter initialEntries={[`/economy?vsb=${e.vsb_id}`]}><VSBEconomy /></MemoryRouter>);
    fireEvent.click(await screen.findByRole('button', { name: /Run Metabolic Cycle/ }));
    const cycle = await screen.findByText(said);
    const where = [screen.queryByTestId('hold-decided-concurrently'), screen.queryByTestId('hold-rejected'), screen.queryByTestId('hold-follows-rejection')];
    expect(where.filter(Boolean)).toEqual([cycle.closest('[data-testid]')]);
    expect(cycle.textContent).toContain(g.cca_id);
    page.unmount();
    serve({ [`GET /api/v1/economy/transfers/open?from_vsb=${A}`]: moves.open_after, 'POST /api/v1/economy/transfer': ok({ transfer: null, governance: g }) } as any);
    render(<TransferPanel fromVsb={A} entities={moves.entities} />);
    fireEvent.change(screen.getByLabelText('transfer receiver'), { target: { value: moves.held.request.to_vsb } });
    fireEvent.change(screen.getByLabelText('transfer amount'), { target: { value: '2000' } });
    const go = screen.getByRole('button', { name: /^Transfer/ }) as HTMLButtonElement;
    await waitFor(() => expect(go.disabled).toBe(false));
    fireEvent.click(go);
    const moved = await screen.findByText(said);
    const there = [screen.queryByTestId('transfer-decided-concurrently'), screen.queryByTestId('transfer-rejected'), screen.queryByTestId('transfer-follows-rejection')];
    expect(there.filter(Boolean)).toEqual([moved.closest('[data-testid]')]);
  });

  it('G168 a stranded transfer that could not be completed says why, and a contract not paid says its state', async () => {
    const [A] = moves.entities.map(x => x.vsb_id);
    const id = (moves.open.body as any).open[0].transfer_id;
    serve({ [`GET /api/v1/economy/transfers/open?from_vsb=${A}`]: moves.open, [`POST /api/v1/economy/transfers/${id}/complete`]: no('made-up: it was completed already') } as any);
    const first = render(<TransferPanel fromVsb={A} entities={moves.entities} />);
    fireEvent.click((await screen.findAllByTestId('transfer-complete'))[0]);
    await waitFor(() => expect(screen.getByTestId('transfer-complete-error').textContent).toContain('made-up: it was completed already'));
    first.unmount();
    const b = (work.contracts as any).body;
    serve({ 'GET /api/v1/economy/contracts': ok({ ...b, contracts: [{ ...b.contracts[0], status: 'delivered', settlement: { outcome: 'blocked' } }] }) });
    render(<ServiceContracts entities={work.entities as any} />);
    await waitFor(() => expect(screen.getByTestId('contract-settlement-outcome').textContent).toBe('refused by the gate'));
  });

  it('G168 the economy page says a form not used, a payee that differs from the registry and a priority not funded', async () => {
    const answers = econ.answers as unknown as Record<string, Answer>;
    const e = fee.entity as any;
    const cy = e.cycle.body.cycle;
    const get: any = Object.fromEntries(Object.entries({ ...answers, ...e.opening } as Record<string, Answer>).map(([k, v]) => {
      if (k.startsWith('/api/v1/economy/waterfall')) return [`GET ${k}`, ok({ ...v.body, claim_ignored: true, form_note: 'made-up: the living registry fixes the form' })];
      if (k.startsWith('/api/v1/economy/owner-payments')) return [`GET ${k}`, ok({ ...v.body, owner_matches_registry: false, owner_registry_basis: 'made-up: the registry names another owner' })];
      return [`GET ${k}`, v];
    }));
    serve({ ...get, 'POST /api/v1/economy/cycle': ok({ ...e.cycle.body, cycle: { ...cy, giving_back: { ...cy.giving_back, priorities_unfunded: [{ cause: 'made-up cause', why: 'made-up: not eligible' }] } } }) });
    render(<MemoryRouter initialEntries={[`/economy?vsb=${e.vsb_id}`]}><VSBEconomy /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('form-claim-ignored').textContent).toContain('made-up: the living registry fixes the form'));
    await waitFor(() => expect(screen.getByTestId('owner-payout-registry-differs').textContent).toBe('made-up: the registry names another owner'));
    fireEvent.click(await screen.findByRole('button', { name: /Run Metabolic Cycle/ }));
    await waitFor(() => expect(screen.getByTestId('charity-priorities-unfunded').textContent).toContain('made-up cause (made-up: not eligible)'));
  });
});

describe('G168 the board, the plan, change control and establishment say what is left to decide', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); localStorage.clear(); });

  it('G168 the ratification queue is counted beside its title', async () => {
    serve({ 'GET /api/v1/board/status': ok(board.status), 'GET /api/v1/board/charter': ok(board.charter), 'GET /api/v1/board/chief/model': ok(board.model_role),
      'GET /api/v1/board/ratifications': ok(board.pending) }, ok({}));
    render(<BoardOfDirectors />);
    await waitFor(() => expect(screen.getByTestId('board-ratification-count').textContent).toBe('1'));
    expect(screen.getByTestId('board-ratifications').textContent).toContain('Pending Board ratification');
  });

  it('G168 a plan with none written says so, and one with a held proposal and an unplaced objective says both', async () => {
    const P = 'GET /api/v1/business-plan?scope=workstation';
    const cadence = { 'GET /api/v1/organism/cadence?scope=workstation': ok(plans.cadence) };
    serve({ ...cadence, [P]: no('made-up: no plan here', 404) });
    const first = render(<MemoryRouter><BusinessPlan /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('plan-none-said').textContent).toContain('Nothing is lost: there is no plan to show'));
    first.unmount();
    const one = plans.plan_one as any;
    serve({ ...cadence, [P]: ok({ ...one, roadmap: { ...one.roadmap, unscheduled_count: 2, unparsed_timelines: ['soon'] },
      refreshes: [{ plan_field: 'strategy', applied: false, at: '2026-12-01T00:00:00Z', content: 'made-up revision', served_by: 'made-up floor', withheld_reason: 'made-up: your own words were kept' }] }) });
    render(<MemoryRouter><BusinessPlan /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('cadence-proposal').textContent).toContain('proposed a revision on 2026-12-01 (made-up floor); made-up: your own words were kept.'));
    await waitFor(() => expect(screen.getByTestId('roadmap-unscheduled').textContent).toBe('· 2 unscheduled'));
  });

  it('G168 a change record says what the gate withheld and what then decided it, and how an approved economy hold is released', async () => {
    const q = cca.queue.body as any;
    const row = { ...q.changes[0], status: 'approved', change_type: 'economy_material', releasable: true,
      decision_account: { method_gate: 'made-up: the method gate withheld approval', review: 'made-up: the Owner approved it' } };
    axiosServe({ vsb_id: '', answers: { '/api/v1/cca': { status: 200, body: { ...q, changes: [row] } } } });
    render(<ChangeControlAgency />);
    if (!screen.queryByTestId('cca-economy-release-note')) fireEvent.click(await screen.findByText(row.title));
    await waitFor(() => expect(screen.getByTestId('cca-economy-release-note').textContent).toBe('approved — run the cycle or transfer it was filed for to release it'));
    await waitFor(() => expect(screen.getByTestId('cca-decision-account').textContent).toBe('made-up: the method gate withheld approval. Then: made-up: the Owner approved it.'));
  });

  it('G168 the spawn studio says no company is formed', async () => {
    const id = spawn.vsb_id;
    axiosServe({ vsb_id: id, answers: { '/api/v1/vsb': spawn.list, [`/api/v1/vsb/${id}`]: spawn.detail, '/api/v1/deliverables/types': spawn.types,
      [`/api/v1/deliverables?vsb_id=${id}`]: spawn.deliverables } as any }, { [`/api/v1/vsb/${id}`]: d => ({ ...d, no_company_formed: 'made-up: no company is formed' }) });
    render(<MemoryRouter><VSBSpawnStudio /></MemoryRouter>);
    fireEvent.click(await screen.findByText((spawn.detail.body as any).name));
    await waitFor(() => expect(screen.getByTestId('spawn-no-company-formed').textContent).toBe('made-up: no company is formed'));
  });

  it('G168 an entity established with its body pending names the sections, offers them, and says when its status has no basis', async () => {
    serve({ 'POST /api/v1/genesis/journey': ok(genesis.journey), 'GET /api/v1/economy/entity-types': ok(genesis.entity_types), 'GET /api/v1/genesis/price': ok(genesis.price),
      'POST /api/v1/genesis/establish': ok({ ...genesis.establish, status_basis: undefined }), 'POST /api/v1/genesis/establish/stream': UNREAD }, ok({}));
    render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
    fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: genesis.request.problem } });
    fireEvent.click(screen.getByRole('button', { name: genesis.request.domain }));
    fireEvent.click(screen.getByRole('checkbox', { name: 'Establish a VSB on completion' }));
    await waitFor(() => expect(screen.getByTestId('genesis-no-company-formed-first').textContent).toBe(genesis.entity_types.no_company_formed));
    fireEvent.click(screen.getByRole('checkbox', { name: 'Establish a VSB on completion' }));
    fireEvent.click(screen.getByText('Launch Genesis Journey'));
    await screen.findByTestId('rail-state-1');
    fireEvent.change(screen.getByLabelText('Name for the enterprise'), { target: { value: 'G168 Made Up Shelf' } });
    fireEvent.click(screen.getByRole('checkbox', { name: /no AI model wrote any of this/ }));
    fireEvent.click(screen.getByText('Establish VSB IDBO Entity'));
    await waitFor(() => expect(screen.getByTestId('genesis-vsb-status').textContent).toContain(genesis.establish.vsb_id));
    await waitFor(() => expect(screen.getByTestId('genesis-vsb-pending').textContent).toContain('Pending the owned model: concept · design · commercialisation · operations'));
    await waitFor(() => expect(screen.getByTestId('genesis-vsb-status-basis-absent').textContent).toBe('The response did not say what this status was derived from.'));
    expect(await screen.findByTestId('genesis-pending-sections')).toBeTruthy();
    expect(screen.getByTestId('genesis-vsb-write-sections').textContent).toContain('Write these sections in the Cockpit');
  }, 15000);
});
