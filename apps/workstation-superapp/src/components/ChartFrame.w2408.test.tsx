// W2408 (merged round G12, D06; P11.16) - EACH CHART SAYS WHAT IT SHOWS AND HAS A TABLE. The three charts the pages draw
// from data are mounted as their pages draw them: the business-model simulation's projections (against the
// simulation route's answers W1019 captured, BusinessModelDashboard.fixture.json), the Reactor studio's chart of a
// series the person typed (against the studio route's answer W1026 captured, ReactorStudio.fixture.json), and the swarm
// hub's QMS scatter (against the hub's captured answers, SwarmIntelligence.fixture.json, its run list given one
// made-up run the quality gate assessed, since the capture's list is empty). Each says its title, units and source,
// is labelled Simulated, Entered by you or Measured as its data is, and its table holds the values it plots.
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import model from '../pages/synthesis/BusinessModelDashboard.fixture.json';
import studio from '../pages/synthesis/ReactorStudio.fixture.json';
import swarm from './organism/SwarmIntelligence.fixture.json';
import { BusinessModelDashboard } from '../pages/synthesis/BusinessModelDashboard';
import { ReactorStudio } from '../pages/synthesis/ReactorStudio';
import SwarmIntelligence from './organism/SwarmIntelligence';
import { CHART_CATEGORICAL, chartColour } from './ChartFrame';

const tableOf = (frame: HTMLElement) => {
  fireEvent.click(within(frame).getByTestId('chart-table-toggle'));
  const t = within(frame).getByTestId('chart-table');
  return Array.from(t.querySelectorAll('tbody tr')).map(r => Array.from(r.querySelectorAll('td')).map(d => d.textContent));
};

beforeEach(() => { vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} }); });
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe('the charts (W2408, P11.16)', () => {
  it('the projections: simulated, dashed, with their source, and the table holds each projected figure', () => {
    const { answer } = model.model;
    const data = JSON.parse(answer.content);
    render(<BusinessModelDashboard data={data} servedBy={answer.served_by} isExternal={answer.is_external} />);
    const frame = screen.getByTestId('projections-chart');
    expect(within(frame).getByTestId('chart-basis').textContent).toBe('Simulated');
    expect(within(frame).getByTestId('chart-title').textContent).toBe('Projected revenue, years 1, 3 and 5');
    expect(within(frame).getByTestId('chart-units').textContent).toContain('no currency is stated');
    expect(within(frame).getByTestId('chart-source').textContent).toContain('projected, not measured');
    expect(tableOf(frame)).toEqual([['Year 1', String(data.projections.year_1)], ['Year 3', String(data.projections.year_3)],
                                    ['Year 5', String(data.projections.year_5)]]);
    fireEvent.click(within(frame).getByTestId('chart-table-toggle'));
    expect(within(frame).queryByTestId('chart-table')).toBeNull();      // and back to the chart
  });

  it('the studio\'s chart: the series as the person entered it, said so, and its table holds each point', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: '', json: async () => studio.drawn.body })));
    render(<MemoryRouter><ReactorStudio /></MemoryRouter>);
    fireEvent.click(screen.getByRole('button', { name: /Render analytics/ }));
    const frame = await screen.findByTestId('studio-chart');
    const body = studio.drawn.body as { series: { label: string; value: number }[] };
    expect(within(frame).getByTestId('chart-basis').textContent).toBe('Entered by you');
    expect(within(frame).getByTestId('chart-source').textContent).toContain('nothing is measured or simulated here');
    expect(tableOf(frame).map(r => r.slice(0, 2))).toEqual(body.series.map(p => [p.label, String(p.value)]));
  });

  it('the swarm\'s QMS scatter: measured, and its table holds each plotted run\'s coverage and duration', async () => {
    const run = { run_id: 'w2408-made-up-run', task: 'W2408 made up: a delivery plan', status: 'completed',
                  duration_ms: 12000, quality: { qms_gate_passed: true, delivery_coverage: 0.75 } };
    vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
      if (url === '/api/v1/swarm/runs') return { status: 200, data: { runs: [run], total: 1 } } as never;
      if (url === '/api/v1/swarm/cascade/runs') return { status: 200, data: swarm.cascade_runs.body } as never;
      if (url === '/api/v1/vsb') return { status: 200, data: swarm.entities.body } as never;
      throw Object.assign(new Error('not served here'), { isAxiosError: true, response: { status: 404, data: {} } });
    });
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, json: async () => ({}) })));
    render(<SwarmIntelligence />);
    const frame = await screen.findByTestId('pareto-chart');
    await waitFor(() => expect(frame.querySelectorAll('circle')).toHaveLength(1));
    expect(within(frame).getByTestId('chart-basis').textContent).toBe('Measured');
    expect(frame.querySelector('circle')!.getAttribute('fill')).toBe(chartColour(3));
    await act(async () => { /* the page settles */ });
    expect(tableOf(frame)).toEqual([['1', '0.75', '12000']]);
  });

  it('draws with the token file\'s six categorical names, as CSS variables, never a hex', () => {
    expect(CHART_CATEGORICAL).toHaveLength(6);
    expect(chartColour(0)).toBe('rgb(var(--ws-blue-300))');
    expect(chartColour(6)).toBe(chartColour(0));
  });
});
