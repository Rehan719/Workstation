// G113 (P18.7; FU-3215) - the coverage view, rendered against the coverage route's own answer (OrganisationHierarchy.fixture.json:
// six rows and the IVVA row of the generated matrix, its total the whole matrix's): every row in one captioned table,
// each filter a labelled select that narrows the rows, the count said as rows of the whole, a refusal said in the
// server's words, and no violation of G105's rules.
import axe from 'axe-core';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OrganisationHierarchy.fixture.json';
import { CoverageMatrix } from './CoverageMatrix';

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

const rows = () => screen.getByTestId('coverage-table').querySelectorAll('tbody tr').length;

describe('CoverageMatrix, rendered against the coverage route', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws every row, and each filter narrows them', async () => {
    const asked = serve(200, captured.coverage);
    render(<CoverageMatrix />);
    const all = captured.coverage.functions.length;
    await waitFor(() => expect(rows()).toBe(all));
    expect(asked).toEqual(['/api/v1/org/coverage']);
    expect(screen.getByTestId('coverage-count').textContent).toBe(`${all} of ${captured.coverage.total} functions`);
    expect(screen.getByTestId('coverage-table').querySelector('caption')).not.toBeNull();
    fireEvent.change(screen.getByLabelText('Tier'), { target: { value: 'ivva' } });
    await waitFor(() => expect(rows()).toBe(1));
    expect(screen.getByTestId('coverage-row-55').textContent).toContain('Independent verification and validation');
    fireEvent.change(screen.getByLabelText('Tier'), { target: { value: '' } });
    fireEvent.change(screen.getByLabelText('Now'), { target: { value: 'SEAT+RUN' } });
    const want = captured.coverage.functions.filter(f => f.now === 'SEAT+RUN').length;
    await waitFor(() => expect(rows()).toBe(want));
    fireEvent.change(screen.getByLabelText('State'), { target: { value: 'latent' } });
    const both = captured.coverage.functions.filter(f => f.now === 'SEAT+RUN' && f.state === 'latent').length;
    await waitFor(() => expect(rows()).toBe(both));
  });

  it("says a refusal in the server's words and draws no table", async () => {
    serve(503, { detail: 'The coverage matrix could not be read (OSError)' });
    render(<CoverageMatrix />);
    await waitFor(() => expect(screen.getByTestId('coverage-unread').textContent).toContain('could not be read'));
    expect(screen.queryByTestId('coverage-table')).toBeNull();
  });

  it('shows no violation of the rule engine', async () => {
    serve(200, captured.coverage);
    const { container } = render(<CoverageMatrix />);
    await waitFor(() => expect(screen.getByTestId('coverage-table')).toBeTruthy());
    expect(await violations(container)).toEqual([]);
  });
});
