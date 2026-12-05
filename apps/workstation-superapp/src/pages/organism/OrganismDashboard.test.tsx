// W909 (FU-399 part 2) — the Metabolic card, rendered: the work budget left, its basis, and whether anything
// reads it.
//
// W902 (FU-1112, S18.1) replaced the card's simulated ATP ratio ("ATP ratio · simulated — cannot fall") with the
// figure the ruling says is DERIVED from the work budget. Every guard of that card in the Python suite reads the
// page's source, so none can say what a person looking at the card sees: a figure with its basis is a claim about
// what is RENDERED, the kind FU-399 converts. This mounts the real page against the API's own answers, captured
// from the app's routes (OrganismDashboard.fixture.json), and reads the card in the DOM.
// Capture (W1769): OrganismDashboard.fixture.json - its capture script is not kept; how it was captured: W909: GET
// /api/v1/organism/status, GET /api/v1/organism/signals?n=30 and GET /api/v1/native-ai/homeostasis on an empty store
// with the work budget switched off (the fixture's _about); the script was not kept.
import { render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import captured from './OrganismDashboard.fixture.json';
import scope from '../EnergyScope.fixture.json';   // W1765
import { OrganismDashboard } from './OrganismDashboard';

type Metabolic = { energy_ratio: number | null; energy_acts: boolean; energy_basis: string };

// answer the page's three reads with the captured answers, the work budget's figure replaced where a case says so
function serve(metabolic?: Partial<Metabolic>) {
  const status = JSON.parse(JSON.stringify(captured.status));
  if (metabolic) Object.assign(status.systems.metabolic, metabolic);
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    if (url.startsWith('/api/v1/organism/status')) return { status: 200, data: status } as never;
    if (url.startsWith('/api/v1/organism/signals')) return { status: 200, data: captured.signals } as never;
    if (url.startsWith('/api/v1/native-ai/homeostasis')) return { status: 200, data: captured.homeostasis } as never;
    return { status: 404, data: null } as never;
  });
  return status.systems.metabolic as Metabolic;
}

async function metabolicCard() {
  render(
    <MemoryRouter>
      <OrganismDashboard />
    </MemoryRouter>,
  );
  const figure = await screen.findByTestId('organism-work-budget-left');
  const card = figure.closest('.rounded-xl') as HTMLElement;
  expect(within(card).getByText('Metabolic')).toBeTruthy();       // the card the figure sits in, and no other
  return { figure, card };
}

describe('OrganismDashboard, the Metabolic card, rendered', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('shows the work budget left with its basis, and says nothing reads it while the budget is switched off', async () => {
    const m = serve();                                                // as the app answers on an empty store
    expect(m.energy_acts).toBe(false);
    const { figure, card } = await metabolicCard();
    expect(figure.textContent).toBe(`${Math.round((m.energy_ratio as number) * 100)}%`);
    const basis = within(card).getByText(/work budget left ·/);
    expect(basis.getAttribute('title')).toBe(m.energy_basis);        // the basis is on the figure's own line
    expect(basis.textContent).toContain('read by nothing while the budget is switched off');
    // the simulated ratio W902 retired is not what the card prints
    expect(card.textContent).not.toMatch(/ATP ratio/);
    expect(card.textContent).not.toMatch(/simulated/);
    // W1976 (F06) - the figure as it stands once the page settles, and the cognition sentence reading the flag where
    // the captured homeostasis answer puts it (under `organism`, false): the simulation cannot fall
    expect(captured.homeostasis.organism.atp_can_fall).toBe(false);
    await waitFor(() => expect(screen.getByTestId('organism-work-budget-left').textContent).toBe(
      `${Math.round((m.energy_ratio as number) * 100)}%`));
    await waitFor(() => expect(screen.getByText(/ATP here is a SIMULATION that cannot fall/)).toBeTruthy());
    expect(screen.queryByText(/Each run expends simulated ATP/)).toBeNull();
  });

  it('with the budget switched on and nine-tenths spent, shows 10% and says the energy thresholds read it', async () => {
    serve({
      energy_ratio: 0.1,
      energy_acts: true,
      energy_basis: '1 - 3240.0s spent / 3600s stated capacity this window (the capacity is a stated assumption)',
    });
    const { figure, card } = await metabolicCard();
    expect(figure.textContent).toBe('10%');
    const basis = within(card).getByText(/work budget left ·/);
    expect(basis.textContent).toContain('the energy thresholds read it');
    expect(basis.getAttribute('title')).toContain('3240.0s spent');
  });

  it('shows a dash, not a number, when the budget cannot be read', async () => {
    serve({ energy_ratio: null });
    const { figure } = await metabolicCard();
    expect(figure.textContent).toBe('—');
  });

  // W1108 (FU-399 part 97) - the rest of what this status draws, read: the headline and the blend beside it, the
  // mode's basis, the immune reading, the genomes stored, the work budget, its fraction and the carrying capacity, and
  // the stored switches' wiring - each in the status's own words, with nothing measured said as nothing measured
  it('the headline, the blend, the mode, the immune reading, the genomes, the work budget and the wiring are the status\'s own words', async () => {
    serve();
    const s = captured.status;
    await metabolicCard();
    expect(s.composite_health_measured_only).toBeNull();
    await waitFor(() => expect(screen.getByTestId('composite-health-headline').firstElementChild?.textContent).toBe('not measured'));
    const headline = screen.getByTestId('composite-health-headline');
    expect(headline.lastElementChild?.textContent).toBe('blended');
    expect(headline.lastElementChild?.getAttribute('title')).toBe(s.composite_health_basis);
    const terms = Object.entries(s.composite_health_terms);
    expect(terms.every(([, t]) => t.measured === false)).toBe(true);
    const blend = screen.getByTestId('composite-health-basis');
    expect(blend.textContent).toBe(
      `The blended composite is ${Math.round(s.composite_health * 100)}%, of which `
      + `${Math.round(terms.reduce((a, [, t]) => a + t.weight, 0) * 100)}% is not measured`
      + ` (${terms.map(([k]) => k.replace(/_/g, ' ')).join(', ')}).`);
    expect(blend.getAttribute('title')).toBe(terms.map(([k, t]) => `${k}: ${t.basis}`).join(' | '));
    expect(screen.getByTestId('mode-basis').textContent).toBe(s.mode_basis);
    const im = s.systems.immune;
    expect(im.observations_in_window).toBe(0);
    expect(screen.getByTestId('dash-immune-reading').textContent).toBe('nothing observed');
    expect(screen.getByTestId('dash-immune-reading').getAttribute('title')).toBe(im.observed_basis);
    expect(screen.getByTestId('genome-count').textContent).toBe(String(s.systems.genome.total_genomes));
    const wb = s.systems.work_budget;
    expect(screen.getByTestId('organism-work-budget').firstElementChild?.textContent).toBe(
      `Work budget: ${wb.seconds_spent}s of ${wb.capacity_seconds}s this window — ${wb.gate_basis}. ${wb.spend_basis}`);
    expect(screen.getByTestId('organism-work-budget-fraction').textContent).toBe(wb.fraction_basis);
    expect(wb.carrying_capacity.entities).toBeNull();
    expect(screen.getByTestId('organism-carrying-capacity').textContent).toBe(
      `Carrying capacity: unmeasured — ${wb.carrying_capacity.basis}`);
    expect(screen.getByTestId('reconfig-wiring-basis').textContent).toBe(s.systems.reconfiguration.wiring_basis);
  });
});

// W1765 (S18.1, the Owner's ruling of 2026-11-22) - whose figure the energy is, in the server's words: the scope
// sentence as the route answered it on a fresh store with the work budget off (EnergyScope.fixture.json, captured by
// scripts/round_tools/captures/w1765_capture.py)
describe('the Organism page says whose figure the work budget left is (W1765)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('the organism status\'s scope sentence is drawn on the metabolic card, as the route said it', async () => {
    serve(scope.organism_status_metabolic as never);
    render(<MemoryRouter><OrganismDashboard /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('organism-energy-scope').textContent).toBe(scope.organism_status_metabolic.energy_scope_said));
  });
});
