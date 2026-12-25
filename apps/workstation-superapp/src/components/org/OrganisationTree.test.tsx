// G113 (P18.7; FU-3213) - the organisation tree, rendered against the route's own answer (OrganisationHierarchy.fixture.json,
// captured from agentic_core/org/hierarchy.py's tree("platform") on a fresh store): the levels in their order, each a
// named region, each seat a button that opens its role, a seat nothing engages shown charter only, the IVVA agency in a
// region of its own beside the Board with no control that could direct it, a refusal said in the server's words, and
// no violation of G105's rules.
import axe from 'axe-core';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OrganisationHierarchy.fixture.json';
import { OrganisationTree, type TreeNode } from './OrganisationTree';

function serve(status: number, body: unknown) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    return { ok: status < 400, status, statusText: '', json: async () => body };
  }));
  return asked;
}

async function violations(where: Element): Promise<string[]> {
  const r = await axe.run(where, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
    rules: { 'color-contrast': { enabled: false } }, resultTypes: ['violations'] });
  return r.violations.flatMap(v => v.nodes.map(n => `${v.id} (${v.impact}): ${n.target.join(' ')}`));
}

describe('OrganisationTree, rendered against the tree route', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws Owner to the BTO in order, each level named, each seat a button that opens its role', async () => {
    const asked = serve(200, captured.tree);
    const opened: string[] = [];
    render(<OrganisationTree scope="platform" onOpen={s => opened.push(s)} />);
    await waitFor(() => expect(screen.getByTestId('organisation-tree')).toBeTruthy());
    expect(asked).toEqual(['/api/v1/org/platform/tree']);
    const headings = screen.getAllByRole('heading', { level: 5 }).map(h => h.textContent);
    expect(headings.slice(0, 7)).toEqual(captured.tree.levels.map(l => l.label));
    expect(screen.getByRole('region', { name: 'Board' })).toBeTruthy();
    expect(screen.getByTestId('tree-owner').textContent).toContain('the Owner, a person');
    const cfo = screen.getByTestId('tree-seat-cascade_cfo');
    expect(cfo.tagName).toBe('BUTTON');
    fireEvent.click(cfo);
    expect(opened).toEqual(['cascade_cfo']);
    expect(screen.getByTestId('org-tree-counts').textContent).toContain(`${captured.tree.counts['charter only']} charter only`);
  });

  it('shows a seat nothing engages as charter only, never active, with why', async () => {
    serve(200, captured.tree);
    render(<OrganisationTree scope="platform" onOpen={() => undefined} />);
    const nodes: TreeNode[] = captured.tree.levels.flatMap(l => l.nodes as TreeNode[]);
    const node = nodes.find(n => n.shown === 'charter only')!;
    const btn = await waitFor(() => screen.getByTestId(`tree-seat-${node.seat_id}`));
    //  the chip and the measured line beside it both say it; the state it is held in is said nowhere as its chip
    expect(within(btn).getAllByText('charter only', { selector: 'span' })).toHaveLength(2);
    expect(within(btn).queryByText(node.state!, { selector: 'span' })).toBeNull();
    expect(btn.textContent).toContain('nothing in the code engages this seat');
    expect(btn.getAttribute('aria-label')).toBe(`${node.title}: charter only. Open its role's page`);
  });

  it('draws IVVA beside the Board, on its own line, read only, with nothing that directs it', async () => {
    serve(200, captured.tree);
    render(<OrganisationTree scope="platform" onOpen={() => undefined} />);
    const ivva = await waitFor(() => screen.getByTestId('tree-ivva'));
    expect(ivva.tagName).toBe('ASIDE');
    expect(ivva.textContent).toContain('beside the Board');
    expect(ivva.textContent).toContain('to the owner and the board, never through the AI CEO');
    expect(screen.getByTestId('tree-ivva-runs').textContent).toBe(captured.tree.beside_the_board.runs);
    const inside = Array.from(ivva.querySelectorAll('button')).map(b => b.getAttribute('data-testid'));
    expect(inside).toHaveLength(captured.tree.beside_the_board.seats.length + 1);
    expect(inside.every(t => t!.startsWith('tree-seat-ivva'))).toBe(true);
    for (const lv of captured.tree.levels) {
      expect(screen.getByTestId(`tree-level-${lv.level}`).textContent).not.toContain('IVVA');
    }
  });

  it("draws IVVA's runs, findings and readiness reports as the server read them, with no control (G136c)", async () => {
    const ivva_runs = { read_from: 'GET /api/v1/ivva/status (G119)', switch_on: false, open_requests: 1, rows_filed: ['FU-9001'],
      runs: [{ check: 'made_up_check', state: 'done', finished_at: '2026-12-25T00:00:00Z', said: 'made-up: nothing found' }],
      readiness_reports: [{ read_from: 'GET /api/v1/ivva/readiness (G122)', counts: { holds: 3 } }],
      read_only: true, directs: false, said: captured.tree.beside_the_board.runs };
    serve(200, { ...captured.tree, beside_the_board: { ...captured.tree.beside_the_board, ivva_runs } });
    render(<OrganisationTree scope="platform" onOpen={() => undefined} />);
    const list = await waitFor(() => screen.getByTestId('tree-ivva-run-list'));
    expect(list.textContent).toContain('Read from GET /api/v1/ivva/status (G119); its switch is off; 1 open request');
    expect(list.textContent).toContain('made_up_check: done, 2026-12-25T00:00:00Z — made-up: nothing found');
    expect(list.textContent).toContain('Findings filed as rows: FU-9001');
    expect(list.textContent).toContain('Readiness report (GET /api/v1/ivva/readiness (G122)): holds: 3');
    expect(list.querySelectorAll('button, input, select, textarea, a')).toHaveLength(0);
  });

  it('says a refusal in the server\'s own words and draws no tree', async () => {
    serve(404, { detail: 'No entity was found by that id.' });
    render(<OrganisationTree scope="vsb-not-mine" onOpen={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('org-tree-unread').textContent).toContain('No entity was found by that id.'));
    expect(screen.queryByTestId('organisation-tree')).toBeNull();
  });

  it('shows no violation of the rule engine', async () => {
    serve(200, captured.tree);
    const { container } = render(<OrganisationTree scope="platform" onOpen={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('organisation-tree')).toBeTruthy());
    expect(await violations(container)).toEqual([]);
  });
});
