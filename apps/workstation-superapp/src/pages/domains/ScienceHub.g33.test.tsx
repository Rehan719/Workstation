// G33 (W2322, W2323, W2325, W2326; P10.17, P10.22) - the Science Hub's Observatory (Manage) and the instrument's
// increments (Explore), rendered against the routes' own answers: as shipped the increments answer the not-cleared
// sentence and the panel draws that and nothing else (no value, case or result); a topic's run reports what it found;
// the held providers say they answer from the Owner's held copy with the licence recorded.
// Capture (W1769): ScienceHub.g33.fixture.json - its capture script is not kept; how it was captured: W2322 + W2323 +
// W2325 + W2326 (merged round G33, P10.17 and P10.22): ScienceHub.g33.fixture.json holds the science routes' answers on
// a fresh made-up data root with sign-in off, the hazard screen reading the suite's test-only placeholder file, two
// made-up held copies recorded by the Owner's command's own writer (owner_records.record, kind science-held-source) in
// the test's folders (nothing was fetched): GET /api/v1/science/instruments/navigator before the clearance (423),
// POST /api/v1/science/observatory/topics, two runs of it (a later held copy with one new record and one retraction),
// GET /api/v1/science/observatory/topics, GET /api/v1/science/providers/held, and, with the Owner's clearance and the
// source rows' reading stood in for by monkeypatch, GET /api/v1/science/instruments/navigator, GET
// /api/v1/science/instruments/patterns and POST /api/v1/science/instruments/patterns/heat-diffusion/run, each answer
// dumped as the route gave it (temporary paths replaced). Its capture script is not kept in the tree.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import captured from './ScienceHub.fixture.json';
import g33 from './ScienceHub.g33.fixture.json';
import { ScienceHub } from './ScienceHub';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const NAV = '/api/v1/science/instruments/navigator';
const PAT = '/api/v1/science/instruments/patterns';
const TOPICS = '/api/v1/science/observatory/topics';
const HELD = '/api/v1/science/providers/held';
const notCleared: Reply = { status: 423, body: g33.not_cleared };

function serve(over: Record<string, Reply> = {}) {
  const base: Record<string, Reply> = {
    '/api/v1/science/methodologies': ok(captured.methodologies), '/api/v1/native-ai/status': ok(captured.serving),
    [NAV]: notCleared, [PAT]: notCleared, [TOPICS]: ok(g33.topics), [HELD]: ok(g33.held_providers),
  };
  const fn = vi.fn(async (url: string, init?: RequestInit) => {
    const key = init && init.method === 'POST' ? `POST ${url}` : url;
    const r = (key in over ? over[key] : url in over ? over[url] : base[url])
      ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  });
  vi.stubGlobal('fetch', fn);
  return fn;
}

function mount(tab: string) {
  render(
    <MemoryRouter initialEntries={[`/science?tab=${tab}`]}>
      <AdaptiveUIProvider>
        <ScienceHub />
      </AdaptiveUIProvider>
    </MemoryRouter>,
  );
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('ScienceHub G33: the Observatory and the instrument increments', () => {
  it('before the Owner\'s clearance the increments draw only the not-cleared sentence: no value, case or result', async () => {
    serve();
    mount('explore');
    const nav = await screen.findByTestId('science-held-navigator');
    expect(nav.textContent).toBe(`This tab is held: ${g33.not_cleared.detail}.`);
    await waitFor(() => expect(screen.getByTestId('science-held-patterns').textContent).toBe(`This tab is held: ${g33.not_cleared.detail}.`));
    expect(screen.queryByTestId('scale-row')).toBeNull();
    expect(screen.queryByTestId('scale-mark')).toBeNull();
    expect(screen.queryByTestId('pattern-case')).toBeNull();
    expect(document.body.textContent).not.toMatch(/unified|match\s*%|quantum hardware|\d+\s*%\s*match/i);
  });

  it('once cleared, each scale is its own mark on its dimension\'s log axis with its source row and licence', async () => {
    serve({ [NAV]: ok(g33.navigator_cleared_and_rows_read), [PAT]: ok(g33.patterns_cleared) });
    mount('explore');
    const rows = await screen.findAllByTestId('scale-row');
    const n = Object.values(g33.navigator_cleared_and_rows_read.groups).reduce((a: number, g: any) => a + g.length, 0);
    expect(rows).toHaveLength(n);
    expect(screen.getAllByTestId('scale-mark')).toHaveLength(n);
    for (const dim of Object.keys(g33.navigator_cleared_and_rows_read.groups)) {
      const svg = screen.getByTestId(`scale-axis-${dim}`);
      expect(svg.querySelectorAll('line')).toHaveLength(1);        // the axis only: nothing joins one scale to another
      expect(svg.querySelectorAll('polyline, path')).toHaveLength(0);
    }
    for (const r of rows) expect(r.textContent).toMatch(/source [a-z0-9-]+, licence /);
    expect(document.body.textContent).toContain(g33.navigator_cleared_and_rows_read.no_continuity);
    expect(screen.getAllByTestId('pattern-case')).toHaveLength(g33.patterns_cleared.cases.length);
  });

  it('G174 review 2: a source\'s notice is drawn once on each dimension it gives a value to, as the server words it', async () => {
    const nav = JSON.parse(JSON.stringify(g33.navigator_cleared_and_rows_read));
    for (const rows of Object.values(nav.groups) as any[]) for (const r of rows) {
      if (r.source.row === 'bipm-si-brochure-9') r.source.notice = 'a made-up notice (test)';
    }
    serve({ [NAV]: ok(nav), [PAT]: ok(g33.patterns_cleared) });
    mount('explore');
    const got = await screen.findAllByTestId('scale-notice');
    expect(got.map(n => n.textContent)).toEqual(Object.keys(nav.groups).map(() => 'a made-up notice (test)'));
  });

  it('a classical case runs at its two step sizes and shows its errors, tolerance and convergence as said', async () => {
    serve({ [NAV]: ok(g33.navigator_cleared_and_rows_read), [PAT]: ok(g33.patterns_cleared),
            [`POST ${PAT}/heat-diffusion/run`]: ok(g33.case_run) });
    mount('explore');
    const cases = await screen.findAllByTestId('pattern-case');
    const heat = cases.find(c => c.textContent?.includes('1D heat diffusion'))!;
    fireEvent.click(heat.querySelector('button')!);
    const res = await screen.findByTestId('pattern-result');
    expect(res.textContent).toContain(g33.case_run.outcome);
    expect(res.textContent).toContain(g33.case_run.convergence.said);
    for (const s of g33.case_run.steps) expect(res.textContent).toContain(`${s.label}: ${s.outcome}`);
  });

  it('Manage shows the Observatory\'s topics, the last run\'s new record and retraction, and the held providers', async () => {
    serve();
    mount('manage');
    expect(screen.getByTestId('science-manage').textContent).toContain('private to you');   // CHANGED ON PURPOSE (G25)
    const topic = await screen.findByTestId('observatory-topic');
    expect(topic.textContent).toContain(g33.topics.topics[0].title);
    const last = g33.topics.topics[0].runs[g33.topics.topics[0].runs.length - 1];
    expect(screen.getAllByTestId('observatory-new').map(x => x.textContent)).toEqual(
      last.new.map((n: any) => `new: ${n.title} (${n.provider})`));
    expect(screen.getByTestId('observatory-status').textContent).toContain('none_known to retracted');
    expect(screen.getByTestId('observatory-schedule').textContent).toContain(g33.topics.scheduled_said);
    const prov = await screen.findAllByTestId('held-provider');
    expect(prov.map(p => p.textContent).join(' ')).toContain('licence as recorded: made-up licence words');
  });

  it('a plain account meets the Observatory held: the hold\'s own sentence and no topic', async () => {
    serve({ [TOPICS]: { status: 423, body: g33.held }, [HELD]: { status: 423, body: g33.held } });
    mount('manage');
    const p = await screen.findByTestId('science-held-observatory');
    expect(p.textContent).toBe(`This tab is held: ${g33.held.detail}.`);
    expect(screen.queryByTestId('observatory-topic')).toBeNull();
    await waitFor(() => expect(screen.getByTestId('science-held-held')).toBeTruthy());
  });
});
