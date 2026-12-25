// G136c (P18.20; FU-3141) - an entity's physical assets and their records, rendered against the assets route's answer
// (G132's keys): the answer's own sentences, each asset with its dated records, a figure only as the server says it
// (virtual WST or "not stated"), none needed; a refusal is said in the server's words; the panel writes nothing. No
// violation of G105's rules.
import axe from 'axe-core';
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { EntityAssetsPanel } from './EntityAssetsPanel';

const SAID = ['An entity needs no physical asset: made-up.', 'Any figure is virtual WST: made-up.', 'Safety and insurance are noted: made-up.'];
const ANSWER = { vsb_id: 'vsb-made-up', listed: 1, needed: false, real_money: false, said: SAID, assets: [
  { asset_id: 'eas-made01', what: 'a made-up oven', kind: 'equipment', held: 'owned', state: 'in use', entered_by: 'owner',
    entered_at: '2026-12-25T00:00:00Z', records: [
      { record_id: 'ear-made01', kind: 'acquisition', on: '2026-12-01', note: null, amount_wst: 120, currency: 'WST (virtual)',
        virtual: true, entered_by: 'owner', entered_at: '2026-12-25T00:00:00Z' },
      { record_id: 'ear-made02', kind: 'maintenance', on: '2026-12-10', note: 'made-up clean', amount_wst: 'not stated', currency: null,
        virtual: true, entered_by: 'owner', entered_at: '2026-12-25T00:00:00Z' }] }] };

function serve(status: number, body: unknown) {
  const asked: { url: string; method: string }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    asked.push({ url, method: init?.method ?? 'GET' });
    return { ok: status < 400, status, statusText: '', json: async () => body };
  }));
  return asked;
}

async function violations(where: Element): Promise<string[]> {
  const r = await axe.run(where, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
    rules: { 'color-contrast': { enabled: false } }, resultTypes: ['violations'] });
  return r.violations.flatMap(v => v.nodes.map(n => `${v.id} (${v.impact}): ${n.target.join(' ')}`));
}

describe("EntityAssetsPanel, rendered against the assets route's answer", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it("lists each asset and its records with the answer's sentences, and writes nothing", async () => {
    const asked = serve(200, ANSWER);
    const { container } = render(<EntityAssetsPanel vsbId="vsb-made-up" />);
    await waitFor(() => expect(screen.getByTestId('entity-assets-listed').textContent).toBe('Listed: 1'));
    expect(screen.getByTestId('entity-assets-said').textContent).toBe(SAID.join(''));
    const recs = screen.getByTestId('entity-asset-records-eas-made01').textContent!;
    expect(recs).toContain('acquisition on 2026-12-01 — 120 WST (virtual)');
    expect(recs).toContain('maintenance on 2026-12-10: made-up clean — not stated');
    expect(asked).toEqual([{ url: '/api/v1/assets/entities/vsb-made-up', method: 'GET' }]);
    expect(await violations(container)).toEqual([]);
  });

  it('draws none listed as the server says it', async () => {
    serve(200, { ...ANSWER, listed: 0, assets: [] });
    render(<EntityAssetsPanel vsbId="vsb-made-up" />);
    await waitFor(() => expect(screen.getByTestId('entity-assets-listed').textContent).toBe('Listed: 0'));
    expect(screen.getByTestId('entity-assets-said').textContent).toContain('needs no physical asset');
  });

  it("says a refusal in the server's words and draws nothing", async () => {
    serve(404, { detail: 'No entity was found by that id.' });
    render(<EntityAssetsPanel vsbId="vsb-made-up" />);
    await waitFor(() => expect(screen.getByTestId('entity-assets-unread').textContent).toContain('No entity was found'));
    expect(screen.queryByTestId('entity-assets-listed')).toBeNull();
  });
});
