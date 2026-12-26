// W1019 (FU-399 part 47) — the business model dashboard, rendered against the simulation route's own answers.
//
// The synthesis studio draws a simulation with this dashboard: the simulation the result's content carries, parsed,
// beside the result's own provenance. Until now it was read only as source text. This mounts the real dashboard
// against POST /api/v1/synthesis/generate's answers (BusinessModelDashboard.fixture.json, captured on a fresh store):
// the floor's, which says no simulation came back, and two replies made up for the capture and run through the
// route, one whole and one with figures nobody asked for (G155, FU-8800: made again when the prompt stopped asking for
// revenue). Each is drawn as the studio draws it: the content parsed, and the result's served_by and is_external handed in beside it.
//
// Rendering found three defects, fixed in this round:
// - the badge read served_by from the simulation, which never carries it, so it said "provenance not recorded"
//   over every simulation, the floor's included;
// - a "Market Size" card read a field the route never asks the model for, so it said "—" every time;
// - a "Download Strategy PDF" button downloaded nothing; it showed a toast promising a later release.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { describe, expect, it } from 'vitest';

import captured from './BusinessModelDashboard.fixture.json';
import { BusinessModelDashboard } from './BusinessModelDashboard';

type Answer = { content: string; served_by: string | null; is_external: boolean };

// as the studio draws a simulation: the result's content parsed, the result's own provenance beside it
function draw(answer: Answer) {
  return render(
    <BusinessModelDashboard data={JSON.parse(answer.content)} servedBy={answer.served_by} isExternal={answer.is_external} />,
  );
}

describe('BusinessModelDashboard, a simulation drawn as the route answered it', () => {
  it('the floor: says no simulation came back, shows no figure, and wears the floor badge', () => {
    const { answer, simulation } = captured.floor;
    draw(answer);
    expect(screen.getByTestId('model-provenance').textContent).toBe('structured floor — not model analysis');
    expect(screen.getByRole('status').textContent).toBe(simulation.detail);
    expect(screen.getByTestId('no-market-strategy').textContent).toBe('The model returned no market summary, so none is shown.');
    expect(screen.getByTestId('no-assumptions')).toBeTruthy();
    expect(screen.getByTestId('no-scenarios')).toBeTruthy();
    // nothing the route never asks for, and nothing offered that does not do what it says
    expect(screen.queryByText('Market Size')).toBeNull();
    expect(screen.queryByRole('button')).toBeNull();
  });

  it('a whole reply: the summary, what a person must fill in with what they stated, and the scenarios in words', () => {
    const { answer, simulation } = captured.model;
    draw(answer);
    expect(screen.getByTestId('model-provenance').textContent).toBe(`in-house · ${answer.served_by}`);
    expect(screen.queryByRole('status')).toBeNull();                 // nothing is missing, so nothing is noted
    expect(screen.getByText(simulation.market_summary)).toBeTruthy();
    const cells = Array.from(screen.getByTestId('assumptions').querySelectorAll('tbody tr'))
      .map(r => Array.from(r.querySelectorAll('td')).map(d => d.textContent));
    expect(cells).toEqual(simulation.assumptions.map(a => [a.assumption, a.why_it_matters, a.stated]));
    expect(cells.some(r => r[2] === 'not stated')).toBe(true);
    for (const s of simulation.scenarios) expect(screen.getByTestId('scenarios').textContent).toContain(s.what_changes);
  });

  it('a reply with figures nobody asked for: the route dropped them, the page says so and shows none', () => {
    const { answer, simulation } = captured.partial;
    const { container } = draw(answer);
    expect(screen.getByRole('status').textContent).toBe(`${simulation.figures_note} ${simulation.assumptions_note}`);
    expect(screen.getByText(simulation.market_summary)).toBeTruthy();
    expect(container.textContent).not.toMatch(/projected|ROI|market share|180000/i);
  });

  it('a simulation saved before G155: its summary is shown and its invented figures are not', () => {
    const old = { market_summary: 'made up: two vans', projections: { year_1: 180000 }, roi_analysis: 'pays back in year two',
      sim_results: { ese_adoption: { early_adopter: { market_share: 0.04 } } } };
    const { container } = render(<BusinessModelDashboard data={old} servedBy="native" />);
    expect(screen.getByText('made up: two vans')).toBeTruthy();
    expect(container.textContent).not.toMatch(/180000|pays back|4%/);
    expect(container.querySelector('.recharts-responsive-container')).toBeNull();
  });

  it('reads the badge from the result alone: a simulation that names its own server is not believed', () => {
    const floor = captured.floor.answer;
    const claims = { ...JSON.parse(captured.model.answer.content), served_by: 'W1019 made up: a name in the reply', is_external: true };
    const { rerender } = render(
      <BusinessModelDashboard data={claims} servedBy={floor.served_by} isExternal={floor.is_external} />,
    );
    expect(screen.getByTestId('model-provenance').textContent).toBe('structured floor — not model analysis');
    rerender(<BusinessModelDashboard data={claims} />);              // a result that records nothing
    expect(screen.getByTestId('model-provenance').textContent).toBe('provenance not recorded');
  });
  //  W1976 (F06, part 4) - the badge read once the dashboard has settled: what served the simulation, on the captured
  //  whole reply (nothing edited)
  it('names what served the simulation once the dashboard has settled', async () => {
    const { answer } = captured.model;
    draw(answer);
    await waitFor(() => expect(screen.getByTestId('model-provenance').textContent).toBe(`in-house · ${answer.served_by}`));
  });
});
