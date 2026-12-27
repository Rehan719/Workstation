// G168 (FU-3445) - WHAT A COMPOSITION STILL NEEDS, BEFORE IT IS COMMITTED AND AFTER IT RAN. ResourceFabric.tsx rendered
// against its routes' kept answers (ResourceFabric.fixture.json, ResourceFabric.forms.fixture.json and
// ResourceFabric.held.fixture.json, captured from the routes), with one need added to the answer as unmet: the page names
// the resource and the basis, in the preview and under the run.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ResourceFabric } from '../pages/synthesis/ResourceFabric';
import fx from '../pages/synthesis/ResourceFabric.fixture.json';
import forms from '../pages/synthesis/ResourceFabric.forms.fixture.json';
import held from '../pages/synthesis/ResourceFabric.held.fixture.json';
import { type Table, ok, serve } from './__tests__/answers';

const reads = (f: any): Table => ({ 'GET /api/v1/resources/compositions': ok(f.compositions), 'GET /api/v1/resources': ok(f.resources),
  'GET /api/v1/resources/compositions/runs': ok({ runs: [], listing_is_incomplete: false }),
  'GET /api/v1/resources/cell/availability': ok(f.cell_availability), 'GET /api/v1/resources/specifications': ok(f.specifications) });
const mount = () => render(<MemoryRouter><ResourceFabric /></MemoryRouter>);
const UNMET = { unmet: [{ resource: 'g168_made_up', basis: 'made-up: its key is not set' }], basis: 'made-up basis' };

describe('G168 the Resource Fabric says what a composition needs and does not have', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('G168 the preview names each need this configuration does not meet', async () => {
    const sim: any = held.simulate;
    serve({ ...reads(fx), 'POST /api/v1/resources/compose/simulate': ok({ ...sim, needs_with_this_configuration: UNMET }) }, ok({}));
    mount();
    const name = (fx.resources.resources as any[])[0].name;
    fireEvent.click((await screen.findAllByText(name)).map(e => e.closest('button')).find(Boolean)!);
    fireEvent.click(screen.getByRole('button', { name: /Model before commit/ }));
    await waitFor(() => expect(screen.getByTestId('fabric-sim-needs-unmet').textContent).toBe(
      'needs unmet with this configuration: g168_made_up (made-up: its key is not set)'));
  });

  it('G168 a run made without what it needed says so beside its result', async () => {
    const comp = forms.compositions.compositions[0];
    serve({ ...reads(forms), [`POST /api/v1/resources/compositions/${comp.id}/run`]: ok({ ...forms.run, needs_at_run: UNMET }) }, ok({}));
    mount();
    fireEvent.click(await screen.findByTestId(`comp-run-${comp.id}`));
    fireEvent.click(screen.getByRole('button', { name: /Run pipeline/ }));
    await waitFor(() => expect(screen.getByTestId('fabric-run-needs-unmet').textContent).toBe(
      'run without what it needs: g168_made_up (made-up: its key is not set)'));
  });
});
