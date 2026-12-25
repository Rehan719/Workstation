// G113 (P18.7) - the Organisation tab, rendered: Workstation's own organisation is offered to an administrator only (the
// Cockpit's guard, lib/roles.ts seesAdminPages), a person who is not one is offered their own entities alone, a seat
// chosen in the tree opens its role's page and its back button returns to the tree, and the coverage view is one
// button away. The session is stood in for at lib/useIdentity; every read answers from the captured fixture.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OrganisationHierarchy.fixture.json';

const who = vi.hoisted(() => ({ identity: null as null | { mode: string; role?: string } }));
vi.mock('../../lib/useIdentity', () => ({ useIdentity: () => who.identity }));

import { OrganisationHierarchy } from './OrganisationHierarchy';

function serve() {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    const body = url === '/api/v1/vsb' ? { entities: [{ vsb_id: 'vsb-made-up', name: 'A made-up bakery' }] }
      : url.endsWith('/tree') ? captured.tree
        : url.includes('/roles/') ? captured.role_platform
          : url === '/api/v1/org/coverage' ? captured.coverage : {};
    return { ok: true, status: 200, statusText: '', json: async () => body };
  }));
  return asked;
}

describe('OrganisationHierarchy, rendered: whose organisation, and the guard', () => {
  afterEach(() => { vi.unstubAllGlobals(); who.identity = null; });

  it("offers Workstation's own to an administrator, opens a role and returns to the tree", async () => {
    who.identity = { mode: 'authenticated', role: 'admin' };
    const asked = serve();
    render(<OrganisationHierarchy />);
    await waitFor(() => expect(screen.getByTestId('organisation-tree')).toBeTruthy());
    expect(asked).toContain('/api/v1/org/platform/tree');
    const scope = screen.getByLabelText(/Whose organisation/) as HTMLSelectElement;
    expect(Array.from(scope.options).map(o => o.value)).toEqual(['platform', 'vsb-made-up']);
    fireEvent.click(screen.getByTestId('tree-seat-cascade_cfo'));
    await waitFor(() => expect(screen.getByTestId('role-detail')).toBeTruthy());
    await waitFor(() => expect(screen.getByRole('heading', { name: captured.role_platform.title })).toBeTruthy());
    fireEvent.click(screen.getByTestId('role-back'));
    await waitFor(() => expect(screen.getByTestId('organisation-tree')).toBeTruthy());
    fireEvent.click(screen.getByTestId('org-view-coverage'));
    await waitFor(() => expect(screen.getByTestId('coverage-matrix')).toBeTruthy());
  });

  it('offers a person who is not an administrator their own entities alone', async () => {
    who.identity = { mode: 'authenticated', role: 'user' };
    const asked = serve();
    render(<OrganisationHierarchy />);
    await waitFor(() => expect(screen.getByTestId('organisation-tree')).toBeTruthy());
    const scope = screen.getByLabelText(/Whose organisation/) as HTMLSelectElement;
    expect(Array.from(scope.options).map(o => o.value)).toEqual(['vsb-made-up']);
    expect(asked).toContain('/api/v1/org/vsb-made-up/tree');
    expect(asked).not.toContain('/api/v1/org/platform/tree');
  });
});
