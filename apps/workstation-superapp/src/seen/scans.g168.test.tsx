// G168 (FU-2171) - WHAT ONLY A SOURCE SCAN HELD, DRAWN. Each sentence below was read by a spine test in a page's source
// and by no rendered test. Here the page is rendered against its routes' captured answers (the fixtures imported below;
// one part varied where the capture did not hold that case) and the sentence is read where a person reads it. The scans
// stay: scripts/page_guard_census.py (G168_HELD) names the render beside each.
// Capture (W1769): HeartbeatMonitor.fixture.json - its capture script is not kept; how it was captured: W911: GET
// /api/v1/heartbeat/status on an empty store, before any beat and after one real beat (POST /api/v1/heartbeat/beat),
// as the fixture's _about says; the script was not kept.
// Capture (W1769): OrganismDashboard.fixture.json - its capture script is not kept; how it was captured: W909: GET
// /api/v1/organism/status, GET /api/v1/organism/signals?n=30 and GET /api/v1/native-ai/homeostasis on an empty store
// with the work budget switched off (the fixture's _about); the script was not kept.
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { HearYourself } from '../components/HearYourself';
import { setTechnicalDetails } from '../components/TechnicalDetails';
import { VBSSystemsPanel } from '../components/VBSSystemsPanel';
import vbs from '../components/VBSSystemsPanel.fixture.json';
import { ApplicationStudio } from '../components/employment/ApplicationStudio';
import career from '../components/employment/ApplicationStudio.fixture.json';
import listen from '../components/HifzPractice.listen.fixture.json';
import { Articulation, CLOSED_SAID } from '../components/immersive/Articulation';
import { Scene, type SceneDescription } from '../components/immersive/Scene';
import SpatioTemporal from '../components/organism/SpatioTemporal';
import SwarmIntelligence from '../components/organism/SwarmIntelligence';
import { ReferencePlayer } from '../components/qep/ReferencePlayer';
import { markListening } from '../lib/listening';
import { CognitionIntegration } from '../pages/CognitionIntegration';
import solved from '../pages/CognitionIntegration.fixture.json';
import { Settings } from '../pages/Settings';
import settings from '../pages/Settings.fixture.json';
import { CreatorStudio } from '../pages/create/CreatorStudio';
import creator from '../pages/create/CreatorStudio.fixture.json';
import { NativeAI } from '../pages/developers/NativeAI';
import native from '../pages/developers/NativeAI.fixture.json';
import { BoardOfDirectors } from '../pages/enterprise/BoardOfDirectors';
import board from '../pages/enterprise/BoardOfDirectors.fixture.json';
import { BusinessPlan } from '../pages/enterprise/BusinessPlan';
import plans from '../pages/enterprise/BusinessPlan.fixture.json';
import trees from '../pages/enterprise/BusinessPlan.generated.fixture.json';
import { VSBCockpit } from '../pages/enterprise/VSBCockpit';
import chief from '../pages/enterprise/VSBCockpit.chief.fixture.json';
import fee from '../pages/enterprise/VSBCockpit.fee.fixture.json';
import org from '../pages/enterprise/VSBCockpit.org.fixture.json';
import { VSBSpawnStudio } from '../pages/enterprise/VSBSpawnStudio';
import spawn from '../pages/enterprise/VSBSpawnStudio.fixture.json';
import { ConstitutionalUI } from '../pages/governance/ConstitutionalUI';
import gaas from '../pages/governance/ConstitutionalUI.fixture.json';
import { HeartbeatMonitor } from '../pages/organism/HeartbeatMonitor';
import beat from '../pages/organism/HeartbeatMonitor.fixture.json';
import { OrganismDashboard } from '../pages/organism/OrganismDashboard';
import organism from '../pages/organism/OrganismDashboard.fixture.json';
import { BusinessModelDashboard } from '../pages/synthesis/BusinessModelDashboard';
import model from '../pages/synthesis/BusinessModelDashboard.fixture.json';
import { ResourceFabric } from '../pages/synthesis/ResourceFabric';
import forms from '../pages/synthesis/ResourceFabric.forms.fixture.json';
import immersive from './Immersive.g168.fixture.json';
import { type Answer, type Table, UNREAD, WHY, ok, serve } from './__tests__/answers';

type Kept = Record<string, Answer>;
const asGets = (kept: unknown): Table => Object.fromEntries(Object.entries(kept as Kept).map(([k, v]) => [`GET ${k}`, v]));
const at = (path: string, page: React.ReactElement) => render(<MemoryRouter initialEntries={[path]}>{page}</MemoryRouter>);

beforeEach(() => { vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }); });
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); localStorage.clear(); act(() => { setTechnicalDetails(false); }); });

describe('G168 the enterprise pages, drawn', () => {
  it('G168 the board takes a topic, and the cockpit has the Board Pack beside its gates', async () => {
    serve({ 'GET /api/v1/board/status': ok(board.status), 'GET /api/v1/board/charter': ok(board.charter), 'GET /api/v1/board/chief/model': ok(board.model_role),
      'GET /api/v1/board/ratifications': ok(board.ratifications_empty) }, ok({}));
    const first = render(<BoardOfDirectors />);
    await waitFor(() => expect(screen.getByTestId('board-topic-form').textContent).toContain('What comes back is shown with its own status and with what served it.'));
    first.unmount();
    serve(asGets(chief.answers));
    at('/cockpit?tab=chief', <VSBCockpit />);
    await waitFor(() => expect(screen.getByTestId('cockpit-board-pack').textContent).toContain('Assemble Board Pack'));
  });

  it('G168 a plan with no action plan says no refresh wrote one', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    serve({ 'GET /api/v1/business-plan?scope=workstation': ok({ ...plans.plan_one, action_plan: '' }), 'GET /api/v1/organism/cadence?scope=workstation': ok(plans.cadence) });
    at('/plan', <BusinessPlan />);
    await waitFor(() => expect(screen.getByTestId('plan-action-plan-absent').textContent).toBe('No action plan is recorded for this scope: no action-plan refresh has been written to it.'));
  });

  it('G168 the chief\'s directive wears what served it', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    serve({ ...asGets(chief.answers), [`POST /api/v1/vsb/${chief.vsb_id}/chief/instruct`]: chief.instructed });
    at('/cockpit?tab=chief', <VSBCockpit />);
    fireEvent.change(await screen.findByPlaceholderText(/^Give the Chief an instruction/), { target: { value: chief.ask.instruction } });
    fireEvent.click(screen.getByRole('button', { name: /Issue instruction/ }));
    await waitFor(() => expect(screen.getByTestId('chief-directive-provenance').textContent).toMatch(/floor/i));
  });

  it('G168 a saved stage\'s model is said in the cascade editor, with where it is changed', async () => {
    const swarm = `/api/v1/resources/swarm/${org.cascade_id}`;
    const kept = org.answers as unknown as Kept;
    const b = kept[swarm].body as any;
    serve({ ...asGets(kept), [`GET ${swarm}`]: ok({ ...b, stages: [{ ...b.stages[0], model: 'made-up-model' }, ...b.stages.slice(1)] }) });
    at('/cockpit?tab=org', <VSBCockpit />);
    fireEvent.click(await screen.findByTestId('cascade-edit-open'));
    await waitFor(() => expect(screen.getByTestId('cascade-edit-stage-model').textContent).toContain('asks for made-up-model'));
    await waitFor(() => expect(screen.getByTestId('cascade-edit-stage-model-where').textContent).toBe('kept when you save; change it in the cascade designer on the Native AI page'));
  });

  it('G168 the standards are a catalogue, not a claim that any is operated or certified here', async () => {
    serve(asGets(chief.answers));
    at('/cockpit?tab=systems', <VSBCockpit />);
    await waitFor(() => expect(screen.getByTestId('standards-catalogue-basis').textContent).toContain('operated or certified for this entity'));
  });

  it('G168 evolution so far is counted, a filed proposal is not an applied change, and one that applied nothing says why', async () => {
    const V = chief.vsb_id;
    serve({ ...asGets(chief.answers),
      [`POST /api/v1/vsb/${V}/evolve`]: ok({ applied: false, generation: 0, evolution_cycles_run: 1, proposals: [{}], generation_basis: 'made-up: a generation counts an applied change' }),
      [`POST /api/v1/vsb/${V}/evolution/apply`]: ok({ applied: false, reason: 'made-up: none is approved' }) });
    at('/cockpit?tab=transform', <VSBCockpit />);
    await waitFor(() => expect(screen.getByTestId('cockpit-evolution-timeline').textContent).toContain('Cycles run'));
    fireEvent.click(screen.getByRole('button', { name: /^Evolve/ }));
    await waitFor(() => expect(screen.getByTestId('evolve-outcome').textContent).toBe('Still generation 0 — nothing applied yet · cycle 1 · 1 proposal(s) · repo: no repo yet'));
    await waitFor(() => expect(screen.getByTestId('evolve-generation-basis').textContent).toBe('made-up: a generation counts an applied change'));
    fireEvent.click(screen.getByTestId('cockpit-apply-evolution'));
    await waitFor(() => expect(screen.getByTestId('cockpit-apply-result').textContent).toContain('Nothing was applied — made-up: none is approved'));
  });

  it('G168 a board pack and a roster that could not be read each say so with the reason', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    const kept = chief.answers as unknown as Kept;
    serve({ ...asGets(kept), [`GET /api/v1/vsb/${chief.vsb_id}/board-pack`]: UNREAD, 'GET /api/v1/economy/living-vsbs': UNREAD });
    const first = at('/cockpit?tab=chief', <VSBCockpit />);
    await waitFor(() => expect(screen.getByTestId('cockpit-pack-message').textContent).toBe(`The latest board pack could not be read: ${WHY}`));
    first.unmount();
    at('/cockpit?tab=transform', <VSBCockpit />);
    await waitFor(() => expect(screen.getByTestId('cockpit-operating-unavailable').textContent).toContain('The living roster is not reporting (HTTP 503)'));
  });

  it('G168 a cycle says what it gives back as an amount and a count', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    serve({ ...asGets(fee.answers), 'POST /api/v1/economy/cycle': fee.cycle });
    at('/cockpit?tab=economy', <VSBCockpit />);
    fireEvent.change(await screen.findByLabelText('Revenue for this economic cycle in virtual WST'), { target: { value: '10000' } });
    fireEvent.click(screen.getByRole('button', { name: /Run economic cycle/ }));
    const g = (fee.cycle.body.cycle as any).giving_back;
    await waitFor(() => expect(screen.getByTestId('cockpit-giving-back').textContent).toContain(`Giving back: ${g.budget_wst.toLocaleString()} across ${g.grants.length} grant(s)`));
  });

  it('G168 an objective\'s decision tree wears what served its nodes', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    const V = chief.vsb_id;
    const plan = `/api/v1/business-plan?scope=${V}`;
    const p = (chief.answers as unknown as Kept)[plan].body as any;
    const o = plans.plan_one.objectives[0];
    serve({ ...asGets(chief.answers), [`GET ${plan}`]: ok({ ...p, objectives: [o] }), [`POST /api/v1/business-plan/objective/${o.id}/orchestrate`]: trees.orchestrated });
    at('/cockpit?tab=plan', <VSBCockpit />);
    fireEvent.click(await screen.findByRole('button', { name: /Chief: deliver via tree/ }));
    await waitFor(() => expect(screen.getByTestId('tree-provenance').textContent).toMatch(/floor/i));
  });

  it('G168 the spawn page says which engines its pipeline runs and which it does not call', async () => {
    serve({ 'GET /api/v1/vsb': spawn.list, 'GET /api/v1/deliverables/types': spawn.types } as Table);
    at('/spawn', <VSBSpawnStudio />);
    await waitFor(() => expect(screen.getByTestId('spawn-pipeline-basis').textContent).toContain('The six engines return fixed markers rather than reading your challenge'));
  });
});

describe('G168 the AI and organism pages, drawn', () => {
  const answers = native.answers as unknown as Kept;

  it('G168 the composite is said to be part simulated, and a saved cascade from the platform says it is a template', async () => {
    const saved = answers['/api/v1/resources/swarm'].body as any;
    serve({ ...asGets(answers), 'GET /api/v1/resources/swarm': ok({ ...saved, cascades: [{ id: 'made-up', name: 'Made-up cascade', stages: [{ role: 'r', instruction: 'i' }], template: 'platform-default', template_basis: 'made-up: the platform\'s own template' }] }) });
    act(() => { setTechnicalDetails(true); });
    at('/native-ai', <NativeAI />);
    await waitFor(() => expect(screen.getByTestId('homeo-composite-chip').textContent).toMatch(/^composite \(part simulated\): \d+%$/));
    expect((await screen.findAllByTestId('stage-model'))[0].getAttribute('aria-label')).toBe('Model for stage 1');
    await waitFor(() => expect(screen.getByTestId('cascade-template').textContent).toBe('platform default — not composed for this solution'));
  });

  it('G168 an ensemble counts what produced output and names what served it', async () => {
    serve({ ...asGets(answers), 'POST /api/v1/native-ai/ensemble': ok({ members: [{ model: 'a', served_by: 'native', output: 'made-up' }, { model: 'b', error: 'made-up failure' }], synthesis: null }) });
    act(() => { setTechnicalDetails(true); });
    at('/native-ai', <NativeAI />);
    await screen.findByTestId('homeo-composite-chip');
    const all = await screen.findByRole('button', { name: /Ensemble \(all owned models\)/ });
    fireEvent.change(screen.getByPlaceholderText('Prompt for the native AI…'), { target: { value: 'made-up prompt' } });
    fireEvent.click(all);
    await waitFor(() => expect((screen.getByTestId('ensemble-label').textContent ?? '').replace(/\s+/g, ' ')).toBe('Ensemble · 1 of 2 members produced output, served by 1 resource (native) · 1 failed · no consensus synthesised (it needs two different resources to have served)'));
  });

  it('G168 a floor-served tree says its branches were not assessable, and what the signal figure is made of', async () => {
    const tree = { ...(trees.orchestrated.body as any).tree, signal_response: { supra_threshold: true, activation: 0.8, k50: 0.5, hill: 2, basis: 'made-up basis' } };
    serve({ ...asGets(answers), 'POST /api/v1/native-ai/tree': ok({ levels: [], ...tree }) });
    act(() => { setTechnicalDetails(true); });
    at('/native-ai', <NativeAI />);
    await screen.findByTestId('homeo-composite-chip');
    fireEvent.change(screen.getByPlaceholderText('Goal for the swarm to plan + execute as a workflow tree…'), { target: { value: 'made-up goal' } });
    fireEvent.click(screen.getByRole('button', { name: /Plan \+ run workflow tree/ }));
    await waitFor(() => expect(screen.getByTestId('tree-validation-basis').textContent).toBe(tree.validation.integrated_basis));
    expect(tree.validation.integrated).toBeNull();
    await waitFor(() => expect(screen.getByTestId('signal-response-figure').textContent).toContain('Hill response 80% · K50 0.5'));
  });

  it('G168 the interceptor\'s figures say what they cover', async () => {
    serve({ 'GET /api/v1/gaas/ueg/verify': ok(gaas.verify), 'GET /api/v154/constitution/articles': ok(gaas.articles), 'GET /api/v1/gaas/status': ok(gaas.status),
      'GET /api/v1/gaas/ueg/events': ok(gaas.events) });
    at('/constitution', <ConstitutionalUI />);
    await waitFor(() => expect(screen.getByTestId('gaas-breaker-scope').textContent).toContain((gaas.status as any).circuit_breaker_scope));
  });

  it('G168 the signal feed says it is a page of the trail', async () => {
    const one = { signal_type: 'made_up', source: 'made-up', target: 'made-up', intensity: 0.5, age_seconds: 1, payload: 'made-up' };
    serve({ 'GET /api/v1/organism/status': ok(organism.status), 'GET /api/v1/native-ai/homeostasis': ok(organism.homeostasis),
      'GET /api/v1/organism/signals': ok({ ...organism.signals, count: 30, signals: Array.from({ length: 30 }, () => one) }) });
    at('/organism', <OrganismDashboard />);
    await waitFor(() => expect(screen.getByTestId('signal-feed-scope').textContent).toMatch(/^latest 25 of 30 fetched.*not the whole trail/));
  });

  it('G168 the beat names the entity it last operated and the one it could not', async () => {
    serve({}, ok({ ...beat.after, last_vsb_operated: 'vsb-made-up', last_vsb_failed: { vsb_id: 'vsb-made-up-two', error: 'made-up error', cycle_ran: false } }));
    at('/heartbeat', <HeartbeatMonitor />);
    await waitFor(() => expect(screen.getByTestId('heartbeat-vsb-visits').textContent).toContain('Last cycle ran for'));
    const card = screen.getByTestId('heartbeat-vsb-visits').textContent;
    expect(card).toContain('Last cycle ran for: vsb-made-up');
    expect(card).toContain('vsb-made-up-two — made-up error (no cycle posted)');
  });

  it('G168 the run list is said to be loading before it has answered, never empty', async () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => undefined)));
    const axios = (await import('axios')).default;
    axios.defaults.adapter = () => new Promise(() => undefined);
    render(<SwarmIntelligence />);
    await waitFor(() => expect(screen.getByTestId('emergence-loading').textContent).toContain('READING: loading the run list'));
    expect(screen.queryByTestId('swarm-runs-empty')).toBeNull();
  });

  it('G168 the panel no site feeds says it reports nothing', async () => {
    render(<SpatioTemporal />);
    await waitFor(() => expect(screen.getByTestId('spatio-basis').textContent).toContain('No distributed sync exists and no second site is connected'));
  });

  it('G168 a rate that counts typed figures says so, and the economics say why no verdict is given', async () => {
    serve({ 'GET /api/v1/vbs/systems': ok(vbs.systems), 'GET /api/v1/vbs/qms/document-control': ok(vbs.document_control), 'GET /api/v1/vbs/backbone/health': ok(vbs.backbone),
      'GET /api/v1/vbs/qms/defects': ok({ ...vbs.defects_open, summary: { ...vbs.defects_open.summary, attested_reverifications: 2, defects_closed_on_attestation: 1 } }),
      'POST /api/v1/vbs/bms/economics': ok({ cost_per_insight: 0.001, status: 'not_assessed', status_basis: 'made-up: no measured cost', roi: null, roi_basis: 'made-up', simulated: ['made-up'] }) });
    render(<VBSSystemsPanel />);
    await waitFor(() => expect(screen.getByText(/re-verified on typed figures/).textContent).toBe('2 re-verified on typed figures (in the rate) · 1 closed that way'));
    fireEvent.click(screen.getByRole('button', { name: 'Economics' }));
    await waitFor(() => expect(screen.getByTestId('vbs-bms-basis').textContent).toBe('made-up: no measured cost'));
  });
});

describe('G168 the synthesis, studio and settings pages, drawn', () => {
  it('G168 a composed run says a stand-in is not what was composed, whose roster ran, how many systems operated and that a narrative ran no engine', async () => {
    const comp = forms.compositions.compositions[0];
    const rows = (forms.run as any).real_resource_runs;
    serve({ 'GET /api/v1/resources/compositions': ok(forms.compositions), 'GET /api/v1/resources': ok(forms.resources), 'GET /api/v1/resources/compositions/runs': ok({ runs: [], listing_is_incomplete: false }),
      'GET /api/v1/resources/cell/availability': ok(forms.cell_availability), 'GET /api/v1/resources/specifications': ok(forms.specifications),
      [`POST /api/v1/resources/compositions/${comp.id}/run`]: ok({ ...forms.run, stand_ins_basis: 'made-up basis',
        real_resource_runs: [{ ...rows[0], resource: 'made_up', alternative_for: 'made_up_two' }, { ...rows[0], resource: 'made_up_three', outcome: 'narrated', outcome_phrase: 'made-up' }],
        org_cascade: { csuite_engaged: ['made-up officer'], csuite_designed_by: 'the platform\'s default roster', management_systems_catalogue: ['a', 'b', 'c'], management_systems_operated: ['a'] } }) }, ok({}));
    at('/fabric', <ResourceFabric />);
    fireEvent.click(await screen.findByTestId(`comp-run-${comp.id}`));
    fireEvent.click(screen.getByRole('button', { name: /Run pipeline/ }));
    await waitFor(() => expect(screen.getByTestId('real-runs-stand-ins').textContent).toBe('1 of the rows below is a stand-in, not a resource you composed. made-up basis'));
    await waitFor(() => expect(screen.getByTestId('org-csuite-designed-by').textContent).toContain('C-Suite engaged (the platform\'s default roster): made-up officer'));
    await waitFor(() => expect(screen.getByTestId('org-mgmt-catalogue').textContent).toBe('1 of 3 operated'));
    await waitFor(() => expect(screen.getByTestId('run-kind-made_up_three').textContent).toBe('narrative · no engine ran'));
  });

  it('G168 a business model with no market summary, no assumption and no scenario says each was not returned', async () => {
    render(<BusinessModelDashboard data={model.floor.answer as never} />);
    await waitFor(() => expect(screen.getByTestId('no-market-strategy').textContent).toBe('The model returned no market summary, so none is shown.'));
    //  joined with G162: the page draws no simulated figure now, and says what a person must fill in or that none was listed
    await waitFor(() => expect(screen.getByTestId('no-assumptions').textContent).toBe('None were listed, so none are shown.'));
    await waitFor(() => expect(screen.getByTestId('no-scenarios').textContent).toBe('None were described, so none are shown.'));
  });

  it('G168 a cascade says what its engine list is and what its stages did', async () => {
    serve({ 'GET /api/v1/cognition/wiring': ok(solved.wiring), 'GET /api/v1/cognition/knowledge': ok(solved.knowledge), 'GET /api/v1/intelligence/cognitive-engines': ok(solved.engines),
      'GET /api/v1/heartbeat/status': ok(solved.heartbeat), 'POST /api/v1/intelligence/solve': ok(solved.solved) }, ok({}));
    at('/cognition', <CognitionIntegration />);
    fireEvent.change(await screen.findByPlaceholderText('Describe a problem to analyse through the cognitive engines…'), { target: { value: 'made-up problem' } });
    fireEvent.click(screen.getByRole('button', { name: /Run cascade/ }));
    await waitFor(() => expect(screen.getByTestId('solve-engines-basis').textContent).toBe((solved.solved as any).engines_used_basis));
    await waitFor(() => expect(screen.getByTestId('solve-run-summary').textContent).toBe((solved.solved as any).run_summary));
  });

  it('G168 the canvas says its components are labels and that a blueprint is written again, never run', async () => {
    serve({ 'POST /api/v290/ceo/generate-blueprint': ok(creator.blueprint.body) });
    render(<CreatorStudio />);
    await waitFor(() => expect((screen.getByTestId('palette-caption').textContent).replace(/\s+/g, ' ')).toContain('labels for planning only; none is executable and the canvas is never run'));
    expect((await screen.findByTestId('regenerate-blueprint')).getAttribute('title')).toContain('It does not execute the graph');
  });

  it('G168 settings say what a preference changes and which surfaces recall a conversation', async () => {
    serve({ 'GET /api/v1/user/profile': ok(settings.profile_empty), 'GET /api/v1/avatar/ratifications': ok(settings.ratifications_empty), 'GET /api/v1/avatar/balance-objectives': ok(settings.goals),
      'GET /api/v1/economy/protected-entities': ok(settings.protected_unnamed), 'GET /api/v1/auth/me': ok({ auth_enabled: false }) });
    at('/settings', <Settings />);
    await waitFor(() => expect(screen.getByTestId('prefs-effect-basis').textContent).toContain('nothing yet changes with them'));
    await waitFor(() => expect(screen.getByTestId('recall-disclosure').textContent).toContain('does not draw on earlier conversations'));
  });

  it('G168 a classified file says how much of it was read', async () => {
    serve({ 'GET /api/v1/ingest/list': ok(career.uploads), 'POST /api/v1/career/uploads/auto': ok({ filename: 'made-up.txt', classification: { category: 'cv_history', confidence: null, reasoning: 'made-up' },
      read_basis: 'made-up: the first 100 of 900 characters were read' }) }, ok({}));
    const { container } = render(<ApplicationStudio title="Career" />);
    await screen.findByText(career.uploads[0].filename);
    const pick = [...container.querySelectorAll('input[type="file"]')].filter(i => (i as HTMLInputElement).multiple).pop()!;
    fireEvent.change(pick, { target: { files: [new File(['made up'], 'made-up.txt', { type: 'text/plain' })] } });
    await waitFor(() => expect(screen.getByTestId('classify-read-basis').textContent).toBe('made-up: the first 100 of 900 characters were read'));
  });
});

describe('G168 the religious pages\' own controls, drawn from the held and the open answers', () => {
  const I = 'GET /api/v1/qep/immersive';
  const X = 'GET /api/v1/qep/memorisation/extras';
  const R = '/api/v1/qep/recitation';
  const recitation: Table = { [`GET ${R}/reciters`]: listen.reciters, //  the capture blanks the publisher's timings on purpose, so one made-up timing stands in for them
    [`GET ${R}/audio/1`]: ok({ ...listen.audio_1_1_matched.body, verses: [{ verse_key: '1:1', from_ms: 0, to_ms: 1000, words: [] }] }) };

  it('G168 the loop is drawn shut with the source\'s sentence while its terms do not permit one', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    serve({ ...recitation, [X]: immersive.open.extras });
    render(<ReferencePlayer verseRef="1:1" />);
    fireEvent.click(await screen.findByText('Listen to a reference recitation'));
    const loop = await screen.findByTestId('listen-loop') as HTMLFieldSetElement;
    expect(loop.disabled).toBe(true);
    expect(immersive.open.extras.body.loop.permitted).toBe(false);
    expect(within(loop).getByTestId('listen-loop-said').textContent).toBe(immersive.open.extras.body.loop.said);
  });

  it('G168 the articulation view says a letter no scholar approved is withheld, and closes while a take is held', async () => {
    serve({ [I]: immersive.open.immersive, [`${I}/articulation`]: immersive.open.articulation });
    const page = render(<Articulation />);
    fireEvent.click((await screen.findAllByTestId('articulation-letter'))[0]);
    await waitFor(() => expect(screen.getByTestId('articulation').textContent).toContain(immersive.open.articulation.body.letters[0].withheld));
    act(() => markListening('g168-scan', true));
    await waitFor(() => expect(screen.getByTestId('articulation-closed').textContent).toBe(CLOSED_SAID));
    act(() => markListening('g168-scan', false));
    page.unmount();
  });

  it('G168 a scene draws its flat view where there is no 3D, and offers 3D only as a choice', async () => {
    const scene: SceneDescription = { id: 'g168', title: 'A made-up scene', summary: 'One object.', viewBox: '0 0 200 160',
      objects: [{ id: 'a', label: 'Made-up point', kind: 'point', flat: { x: 20, y: 20 }, at: [0, 0, 0] }], stops: ['a'], label: null };
    const flat = render(<Scene scene={scene} />);
    await waitFor(() => expect(screen.getByTestId('scene-no-webgl').textContent).toContain('the flat view and the text equivalent show the scene'));
    flat.unmount();
    vi.stubGlobal('WebGLRenderingContext', function WebGLRenderingContext() { /* made-up */ });
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation((() => ({})) as never);
    render(<Scene scene={scene} />);
    await waitFor(() => expect(screen.getByTestId('scene-show-3d').textContent).toBe('Show the 3D view'));
    expect(screen.getByTestId('scene-flat')).toBeTruthy();
    await waitFor(() => expect(screen.getByTestId('scene-item').textContent).toBe('1. Made-up point'));
  });

  it('G168 a take can be discarded, and is gone', async () => {
    Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => ({ getTracks: () => [{ stop() {} }] }) } });
    vi.stubGlobal('MediaRecorder', class { state = 'inactive'; mimeType = 'audio/webm'; ondataavailable: any = null; onstop: any = null;
      start() { this.state = 'recording'; } stop() { this.state = 'inactive'; this.ondataavailable?.({ data: new Blob(['made-up']) }); this.onstop?.(); } });
    vi.stubGlobal('AudioContext', class { createAnalyser() { return { fftSize: 1024, getFloatTimeDomainData: (a: Float32Array) => a.fill(0.5) }; }
      createMediaStreamSource() { return { connect() {} }; } close() { return Promise.resolve(); } });
    URL.createObjectURL = vi.fn(() => 'blob:g168');
    URL.revokeObjectURL = vi.fn();
    render(<HearYourself said="made-up: nothing is sent" words={['made', 'up']} />);
    fireEvent.click(await screen.findByTestId('hear-yourself-start'));
    fireEvent.click(await screen.findByTestId('hear-yourself-stop'));
    fireEvent.click(await screen.findByTestId('hear-yourself-discard'));
    expect(screen.queryByTestId('hear-yourself-replay')).toBeNull();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:g168');
  });
});
