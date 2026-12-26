// G136c (P18.5; FU-3129) - the Cockpit's one control for the owner's make act (G111), rendered: the state is drawn from
// the view route's own rows (G111's sentences, live or revoked); nothing is asked of the server until the entity's id
// is typed back; the one write is the existing make route with the kind and the id typed back; a refusal (an issued
// key, a machine) is said in the server's words; a kind already made offers no second make. No violation of G105's rules.
import axe from 'axe-core';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ServiceIdentityPanel } from './ServiceIdentityPanel';

interface Asked { url: string; method: string; body: any }
const BASIS = 'Read now from the one users store (G111): made-up basis.';
const VID = 'vsb-made-up';

function serve(rows: unknown[], write: { status: number; body: unknown }) {
  const asked: Asked[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    asked.push({ url, method, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const r = method === 'GET' ? { status: 200, body: { service_identities: rows, basis: { service_identities: BASIS } } } : write;
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return asked;
}

async function violations(where: Element): Promise<string[]> {
  const r = await axe.run(where, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
    rules: { 'color-contrast': { enabled: false } }, resultTypes: ['violations'] });
  return r.violations.flatMap(v => v.nodes.map(n => `${v.id} (${v.impact}): ${n.target.join(' ')}`));
}

describe("ServiceIdentityPanel, the owner's make act", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws the state in the server\'s words and asks nothing until the id is typed back, then makes it', async () => {
    const asked = serve([{ said: 'service identity: loop', kind: 'loop_principal', revoked: false }],
      { status: 200, body: { said: 'Made: service identity: entity. No password, no sign-in, never a person.' } });
    render(<ServiceIdentityPanel vsbId={VID} />);
    await waitFor(() => expect(screen.getByTestId('service-identity-entity').textContent).toContain('none made'));
    expect(screen.getByTestId('service-identity-state').textContent).not.toContain('loop');
    expect(screen.getByTestId('service-identity-basis').textContent).toBe(BASIS);
    const make = screen.getByTestId('service-identity-make') as HTMLButtonElement;
    fireEvent.change(screen.getByLabelText(/Type the entity's id/), { target: { value: 'vsb-made-u' } });
    expect(make.disabled).toBe(true);
    fireEvent.click(make);
    expect(asked.filter(a => a.method !== 'GET')).toEqual([]);
    fireEvent.change(screen.getByLabelText(/Type the entity's id/), { target: { value: VID } });
    fireEvent.click(make);
    await waitFor(() => expect(screen.getByTestId('service-identity-said').textContent).toContain('never a person'));
    const writes = asked.filter(a => a.method !== 'GET');
    expect(writes).toEqual([{ url: `/api/v1/org/${VID}/service-identity`, method: 'POST', body: { kind: 'entity', typed: VID } }]);
  });

  it("says the server's refusal of an issued key in its own words", async () => {
    serve([], { status: 403, body: { detail: "refused: this is a person's act, made by a signed-in person at their own session" } });
    render(<ServiceIdentityPanel vsbId={VID} />);
    await screen.findByTestId('service-identity-state');
    fireEvent.click(screen.getByLabelText(/its ivva identity/));
    fireEvent.change(screen.getByLabelText(/Type the entity's id/), { target: { value: VID } });
    fireEvent.click(screen.getByTestId('service-identity-make'));
    await waitFor(() => expect(screen.getByTestId('service-identity-refused').textContent).toContain("a person's act"));
  });

  it('draws a made identity live or revoked, and offers no second make of a live one', async () => {
    serve([{ said: 'service identity: entity', kind: 'entity_service', revoked: false },
      { said: 'service identity: ivva', kind: 'ivva_service', revoked: true }], { status: 200, body: {} });
    const { container } = render(<ServiceIdentityPanel vsbId={VID} />);
    await waitFor(() => expect(screen.getByTestId('service-identity-entity').textContent).toBe('service identity: entity (live)'));
    expect(screen.getByTestId('service-identity-ivva').textContent).toBe('service identity: ivva (revoked)');
    fireEvent.change(screen.getByLabelText(/Type the entity's id/), { target: { value: VID } });
    expect((screen.getByTestId('service-identity-make') as HTMLButtonElement).disabled).toBe(true);
    expect(container.textContent).not.toMatch(/revoke it|Revoke/);
    expect(await violations(container)).toEqual([]);
  });
});
