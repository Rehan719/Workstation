// W917 (FU-609, last part) — a saved composition's lifecycle, rendered: its state, its expiry, the runs the history
// keeps, the beat's record of an expiry, and why a state is not known.
//
// W915 derives the state on each read and refuses a run past a declared expiry; W916 records an expiry once, on the
// beat. Both are claims about what a person SEES on the Resource Fabric page, the kind FU-399 converts. This mounts
// the real page against the API's own answers, captured from the app's routes after three compositions were saved
// (one with an expiry, never run; one run, with no expiry; one run, then expired and recorded by a real beat), and
// reads each card in the DOM. The capture keeps each composition's fields the page reads: its QA record is left out
// and its model keeps only unset_params (scratchpad w917_capture.py, the round's own record of how it was taken).
//
// W1029 - and three actions read their answer before they use it. The simulation took a refusal's {detail} as the
// simulation and said nothing, and "save params to the design" and the retirement never read their answer, so a
// refusal was read as saved or retired. Each refusal here is the route's own (ResourceFabric.refusals.fixture.json).
//
// W1209 (FU-1842) - and the capacity chip a simulation draws. It said 'admits N · over capacity' in amber for a
// composition of five resources, which runs one stage at a time. Two simulate answers are served here, captured from
// the live route on a fresh store: five sequential resources, and a composition holding the org cascade with
// csuite_roles CSO,CFO,CTO. The cascade's grant is read from the capture, since it is the organism's at capture time.
//
// W1730 (FU-1826, FU-1828, FU-1829) - and a run's form rows, from ResourceFabric.forms.fixture.json (captured by the
// scratchpad's w1730_capture.py from the run route on a fresh store, on the floor): a composition of the Law research
// form asked an own-case question, the child-concern form, the fiqh research form the constitutional gate refuses and
// the science hypothesis form the floor composes. Under each form row the page draws the answer's tier and the floor's
// note in the server's words; an answer no call composed has its own count and chip, never the green "ran"; the gate's
// refusal wears the gate's badge, never "in-house".
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ResourceFabric.fixture.json';
import scope from '../EnergyScope.fixture.json';   // W1765
import refused from './ResourceFabric.refusals.fixture.json';
import forms from './ResourceFabric.forms.fixture.json';
import { ResourceFabric } from './ResourceFabric';

type Comp = (typeof captured.compositions.compositions)[number];

function byState(state: string): Comp {
  const c = captured.compositions.compositions.find(x => x.lifecycle.state === state);
  if (!c) throw new Error(`the fixture holds no ${state} composition`);
  return c;
}

type Answer = { status: number; body: unknown };
// answer the page's reads with the captured answers; `edit` changes the compositions answer for one case, `put`
// answers an update, and `more` a simulation or a retirement (W1029)
function serve(edit?: (comps: Comp[]) => void, put?: Answer, more?: { simulate?: Answer; retire?: Answer }) {
  const comps = JSON.parse(JSON.stringify(captured.compositions));
  if (edit) edit(comps.compositions);
  const calls: { url: string; init?: RequestInit }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push({ url, init });
    const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
    if (init?.method === 'PUT' && put) return reply(put.status, put.body);
    if (init?.method === 'DELETE' && more?.retire) return reply(more.retire.status, more.retire.body);
    if (url === '/api/v1/resources/compose/simulate' && more?.simulate) return reply(more.simulate.status, more.simulate.body);
    if (url === '/api/v1/resources/compositions') return reply(200, comps);
    if (url.startsWith('/api/v1/resources/compositions/runs')) return reply(200, { runs: [], listing_is_incomplete: false });
    if (url.startsWith('/api/v1/resources?')) return reply(200, captured.resources);
    //  the instrument panel on the same page reads these two on mount
    if (url === '/api/v1/resources/cell/availability') return reply(200, captured.cell_availability);
    if (url === '/api/v1/resources/specifications') return reply(200, captured.specifications);
    return reply(200, {});
  }));
  return { comps: comps.compositions as Comp[], calls };
}

function mount() {
  return render(
    <MemoryRouter>
      <ResourceFabric />
    </MemoryRouter>,
  );
}

describe('ResourceFabric, each saved composition\'s lifecycle, rendered', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('every card shows the state the API derived, with its basis on hover', async () => {
    const { comps } = serve();
    mount();
    for (const c of comps) {
      const card = await screen.findByTestId(`comp-lifecycle-${c.id}`);
      expect(within(card).getByTestId('comp-state').textContent).toBe(c.lifecycle.state);
      expect(card.getAttribute('title')).toBe(c.lifecycle.basis);
    }
    expect(new Set(comps.map(c => c.lifecycle.state))).toEqual(new Set(['provisioned', 'operating', 'expired']));
  });

  it('an expired composition says when it expired and who recorded it, and it cannot be run', async () => {
    serve();
    const c = byState('expired');
    expect(c.lifecycle.expiry_recorded).not.toBeNull();
    mount();
    const card = await screen.findByTestId(`comp-lifecycle-${c.id}`);
    expect(within(card).getByTestId('comp-expiry').textContent).toBe(`expired at ${c.lifecycle.expires_at}`);
    const rec = within(card).getByTestId('comp-expiry-recorded').textContent ?? '';
    expect(rec).toContain(c.lifecycle.expiry_recorded!.recorded_by);
    expect(rec).toContain(c.lifecycle.expiry_recorded!.recorded_at);
    expect((screen.getByTestId(`comp-run-${c.id}`) as HTMLButtonElement).disabled).toBe(true);
  });

  it('a runnable composition says when it expires and how many runs are kept, and it can be run', async () => {
    serve();
    const fresh = byState('provisioned');
    const used = byState('operating');
    mount();
    const a = await screen.findByTestId(`comp-lifecycle-${fresh.id}`);
    expect(within(a).getByTestId('comp-expiry').textContent).toBe(`expires at ${fresh.lifecycle.expires_at}`);
    expect(within(a).getByTestId('comp-runs-kept').textContent).toBe('0 runs kept');
    expect(within(a).queryByTestId('comp-expiry-recorded')).toBeNull();
    const b = screen.getByTestId(`comp-lifecycle-${used.id}`);
    expect(within(b).queryByTestId('comp-expiry')).toBeNull();
    expect(within(b).getByTestId('comp-runs-kept').textContent).toBe(`1 run kept, last ${used.lifecycle.last_run_at}`);
    for (const c of [fresh, used]) {
      expect((screen.getByTestId(`comp-run-${c.id}`) as HTMLButtonElement).disabled).toBe(false);
    }
  });

  it('a state the stores cannot settle says why, and claims no count', async () => {
    const why = 'the run history could not be read (the store is not valid JSON)';
    const used = byState('operating');
    serve(comps => {
      const c = comps.find(x => x.id === used.id)!;
      Object.assign(c.lifecycle, { state: 'not known', runs_kept: null, last_run_at: null, not_known_because: why });
    });
    mount();
    const card = await screen.findByTestId(`comp-lifecycle-${used.id}`);
    expect(within(card).getByTestId('comp-state').textContent).toBe('not known');
    expect(within(card).getByTestId('comp-not-known').textContent).toBe(why);
    expect(within(card).queryByTestId('comp-runs-kept')).toBeNull();
  });

  it('a refused renewal shows the API\'s own sentence, and the time typed is kept', async () => {
    const said = "expires_at '2020-01-01T00:00:00.000Z' has already passed, so the composition could never run. "
      + 'Give a later time, or leave expires_at out for a composition that does not expire. Nothing was saved.';
    const fresh = byState('provisioned');
    const { calls } = serve(undefined, { status: 422, body: { detail: said } });
    mount();
    const row = await screen.findByTestId(`comp-renew-${fresh.id}`);
    const input = within(row).getByLabelText(`New expiry for ${fresh.name}`) as HTMLInputElement;
    fireEvent.change(input, { target: { value: '2020-01-01T00:00' } });
    fireEvent.click(within(row).getByText('Renew'));
    expect(await screen.findByText(said)).toBeTruthy();
    expect(input.value).toBe('2020-01-01T00:00');
    const sent = calls.find(c => c.init?.method === 'PUT');
    expect(sent?.url).toBe(`/api/v1/resources/compositions/${fresh.id}`);
    expect(JSON.parse(String(sent?.init?.body)).expires_at).toBe(new Date('2020-01-01T00:00').toISOString());
  });

  it('a refused simulation says the API\'s own sentence, and shows no simulation', async () => {
    serve(undefined, undefined, { simulate: refused.simulate_refused });
    mount();
    const resource = captured.resources.resources[0];
    const card = (await screen.findAllByText(resource.name)).map(el => el.closest('button')).find(Boolean);
    expect(card).toBeTruthy();
    fireEvent.click(card!);
    fireEvent.click(screen.getByRole('button', { name: /Model before commit/ }));
    expect(await screen.findByText(refused.simulate_refused.body.detail)).toBeTruthy();
    expect(screen.queryByText(/commit-ready|gate could not assess/)).toBeNull();
  });

  it('the capacity chip says the stages run one at a time, and what the org cascade is granted, never over capacity', async () => {
    const resource = captured.resources.resources[0];
    const seq = captured.simulate_sequential;
    const casc = captured.simulate_cascade;
    expect(seq.model.pipeline.length).toBe(5);
    expect(seq.model.organism_capacity.stage_concurrency).toBe(1);
    expect(seq.model.organism_capacity.cascade).toBeNull();
    const granted = casc.model.organism_capacity.cascade.granted_parallel;
    const grant = granted === 1 ? 'one C-Suite pair at a time' : `up to ${granted} C-Suite pairs at once`;
    for (const [answer, cascade] of [[seq, false], [casc, true]] as const) {
      serve(undefined, undefined, { simulate: { status: 200, body: answer } });
      const view = mount();
      const card = (await screen.findAllByText(resource.name)).map(el => el.closest('button')).find(Boolean);
      fireEvent.click(card!);
      fireEvent.click(screen.getByRole('button', { name: /Model before commit/ }));
      const chip = await screen.findByTestId('fabric-capacity');
      await waitFor(() => expect(screen.getByTestId('fabric-capacity').textContent).toContain(
        `§8 capacity: ${answer.model.organism_capacity.projected_posture} · stages run one at a time`));
      const said = chip.textContent ?? '';
      expect(said).toContain(`§8 capacity: ${answer.model.organism_capacity.projected_posture} · stages run one at a time`);
      expect(said).not.toMatch(/over capacity|fits|admits/);
      expect(chip.className).toContain('text-violet-300');
      expect(chip.className).not.toMatch(/amber|-warn(?![\w-])/);     // review of G144: nor the semantic amber
      expect(chip.getAttribute('title')).toContain(answer.model.organism_capacity.stage_concurrency_basis);
      expect(chip.getAttribute('title')).not.toContain('homeostatically governed at execution time');
      if (cascade) {
        expect(within(chip).getByTestId('fabric-cascade-grant').textContent).toBe(` · the org cascade: ${grant}`);
        expect(chip.getAttribute('title')).toContain(casc.model.organism_capacity.cascade.basis);
      } else {
        expect(within(chip).queryByTestId('fabric-cascade-grant')).toBeNull();
      }
      // W1976 (F06) - the captured answers have the work budget switched off, and the page says what that means
      expect(answer.model.organism_capacity.organism.energy_acts).toBe(false);
      await waitFor(() => expect(screen.getByTestId('fabric-budget-off').textContent).toBe(
        'the work budget is switched off, so the energy figure in this capacity limits nothing'));
      view.unmount();
      vi.unstubAllGlobals();
    }
  });

  it('a refused save says the API\'s own sentence, and the designs are not read again as if it were saved', async () => {
    const live = byState('operating');
    const { calls } = serve(undefined, refused.save_refused);
    mount();
    fireEvent.click(await screen.findByTestId(`comp-run-${live.id}`));
    const [rid, params] = Object.entries(live.model.unset_params)[0];
    fireEvent.change(screen.getByPlaceholderText(params[0]), { target: { value: 'W1029 made up: a subject' } });
    const reads = calls.filter(c => c.url === '/api/v1/resources/compositions').length;
    fireEvent.click(screen.getByRole('button', { name: /Save params to the design/ }));
    expect(await screen.findByText(refused.save_refused.body.detail)).toBeTruthy();
    expect(calls.filter(c => c.url === '/api/v1/resources/compositions').length).toBe(reads);
    const sent = calls.find(c => c.init?.method === 'PUT');
    expect(JSON.parse(String(sent?.init?.body)).config).toEqual({ [rid]: { [params[0]]: 'W1029 made up: a subject' } });
  });

  it('a refused retirement says the API\'s own sentence, and the design stays chosen', async () => {
    const live = byState('operating');
    serve(undefined, undefined, { retire: refused.retire_refused });
    mount();
    const run = await screen.findByTestId(`comp-run-${live.id}`);
    fireEvent.click(run);
    fireEvent.click(run.parentElement!.querySelector('button[title="Retire this design"]') as HTMLButtonElement);
    //  W1797 (G14): the retirement is asked first, and held until the design's name is typed back
    const retire = screen.getByTestId('ask-choose-retire') as HTMLButtonElement;
    expect(retire.disabled).toBe(true);
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: live.name } });
    fireEvent.click(retire);
    expect(await screen.findByText(refused.retire_refused.body.detail)).toBeTruthy();
    expect(screen.getByText('Run on the native swarm (§6)')).toBeTruthy();
    expect(screen.getByTestId(`comp-run-${live.id}`)).toBeTruthy();
  });
});

describe('ResourceFabric, a run\'s domain-form rows (W1730), rendered', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  type Row = (typeof forms.run.real_resource_runs)[number];
  const rows = forms.run.real_resource_runs as Row[];
  const row = (id: string) => rows.find(r => r.resource === id)!;

  async function ran() {
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
      if (init?.method === 'POST' && url.endsWith('/run')) return reply(200, forms.run);
      if (url === '/api/v1/resources/compositions') return reply(200, forms.compositions);
      if (url.startsWith('/api/v1/resources/compositions/runs')) return reply(200, { runs: [], listing_is_incomplete: false });
      if (url.startsWith('/api/v1/resources?')) return reply(200, forms.resources);
      if (url === '/api/v1/resources/cell/availability') return reply(200, forms.cell_availability);
      if (url === '/api/v1/resources/specifications') return reply(200, forms.specifications);
      return reply(200, {});
    }));
    mount();
    const comp = forms.compositions.compositions[0];
    fireEvent.click(await screen.findByTestId(`comp-run-${comp.id}`));
    fireEvent.click(screen.getByRole('button', { name: /Run pipeline/ }));
    await waitFor(() => expect(screen.getByTestId('real-runs-heading').textContent).toContain('composed resource'));
  }

  it('an answer no call composed has its own chip and count, never the green "ran"', async () => {
    await ran();
    for (const id of ['form_law_research', 'form_care_safeguarding']) {
      expect(row(id).outcome).toBe('not_composed');
      await waitFor(() => expect(screen.getByTestId(`run-kind-${id}`).textContent).toBe('not composed · no call served it'));
      expect(screen.getByTestId(`run-kind-${id}`).className).not.toMatch(/emerald|-(?:ok|accent)(?![\w-])/);   // review of G144
    }
    const heading = screen.getByTestId('real-runs-heading').textContent ?? '';
    expect(heading).toContain('2 answered by a form\'s own route (nothing composed)');
    expect(heading).toContain('1 ran an engine');
    expect(screen.getByTestId(`run-kind-${row('form_sci_hypothesis').resource}`).textContent).toBe('ran');
  });

  it('under each form row the answer\'s tier and the floor\'s note are drawn in the server\'s words', async () => {
    await ran();
    for (const r of rows) {
      const review = r.review as { label: string; basis?: string };
      await waitFor(() => expect(screen.getByTestId(`run-review-${r.resource}`).textContent).toContain(review.label));
      if (review.basis) expect(screen.getByTestId(`run-review-${r.resource}`).textContent).toContain(review.basis);
      expect(screen.getByTestId(`run-left-out-${r.resource}`).textContent).toBe(r.provenance_left_out);
    }
    const sci = row('form_sci_hypothesis');
    expect(sci.floor_note).toBeTruthy();
    expect(screen.getByTestId(`run-floor-note-${sci.resource}`).textContent).toBe(sci.floor_note);
    expect(screen.queryByTestId(`run-floor-note-${row('form_law_research').resource}`)).toBeNull();
  });

  it('a refusal by the constitutional gate wears the gate\'s badge, never "in-house"', async () => {
    await ran();
    expect(row('form_rel_fiqh_research').served_by).toBe('constitutional_policy_gate');
    await waitFor(() => expect(screen.getAllByText("refused by the platform's constitutional gate").length).toBeGreaterThan(0));
    expect(screen.queryByText(/in-house · constitutional_policy_gate/)).toBeNull();
  });
});

// W1765 (S18.1, the Owner's ruling of 2026-11-22) - whose figure the energy is, in the server's words: the scope
// sentence as the route answered it on a fresh store with the work budget off (EnergyScope.fixture.json, captured by
// scripts/round_tools/captures/w1765_capture.py)
describe('the fabric\'s capacity chip says whose figure the work budget left is (W1765)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  //  a simulation's organism block is the homeostasis snapshot's; its scope fields are the homeostasis route's own
  it('the scope sentence is drawn on the capacity chip', async () => {
    const resource = captured.resources.resources[0];
    const answer = JSON.parse(JSON.stringify(captured.simulate_sequential));
    Object.assign(answer.model.organism_capacity.organism, { energy_scope: scope.homeostasis.organism.energy_scope,
                                                             energy_scope_said: scope.homeostasis.organism.energy_scope_said });
    serve(undefined, undefined, { simulate: { status: 200, body: answer } });
    const view = mount();
    const card = (await screen.findAllByText(resource.name)).map(el => el.closest('button')).find(Boolean);
    fireEvent.click(card!);
    fireEvent.click(screen.getByRole('button', { name: /Model before commit/ }));
    const chip = await screen.findByTestId('fabric-capacity');
    expect(within(chip).getByTestId('fabric-energy-scope').textContent).toBe(
      ` · work budget left: ${scope.homeostasis.organism.energy_scope_said}`);
    expect(chip.getAttribute('title')).not.toContain("the platform's work budget left");
    view.unmount();
  });
});
