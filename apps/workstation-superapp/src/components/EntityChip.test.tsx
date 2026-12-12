// W2411 (merged round G14; P11.20) - the entity's identity chip, rendered against made-up answers of
// GET /api/v1/vsb/{id}/design (the route's own shape). (1) The chip shows the entity's name, mark and accent; (2) with
// an accent equal to the danger colour, a danger state drawn beside it keeps the system token and its word, so the two
// are told apart by word and token; (3) a change of entity reads the chip again, and a late answer for the entity
// before is set aside, so no earlier entity's accent remains.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { EntityChip } from './EntityChip';

//  the dark theme's danger value as docs/DESIGN_TOKENS.json gives it (vital, dark), read here as the route would
const DANGER_DARK = 'rgb(255, 82, 82)';
const design = (id: string, name: string, accent: string) => ({
  vsb_id: id, name, mark: name[0],
  accent: { light: { accent, own: true, why: 'w2411 made up' }, dark: { accent, own: true, why: 'w2411 made up' } },
});
const ok = (b: unknown) => ({ ok: true, status: 200, statusText: '', json: async () => b });

describe('EntityChip, rendered', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('shows the entity\'s name, mark and accent on the chip, and the accent only there', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ok(design('vsb-a000000001', 'Alder Made-up', DANGER_DARK))));
    render(<div><EntityChip vsbId="vsb-a000000001" /><p data-testid="a-danger-state" className="text-danger">Refused</p></div>);
    const chip = await screen.findByTestId('entity-chip');
    expect(screen.getByTestId('entity-chip-name').textContent).toBe('Alder Made-up');
    expect(screen.getByTestId('entity-chip-mark').textContent).toBe('A');
    expect(chip.getAttribute('data-accent')).toBe(DANGER_DARK);
    expect(chip.getAttribute('style')).toContain('--entity-accent');
    expect(chip.className).not.toMatch(/text-danger|text-warn|text-simulated/);
  });

  it('with an accent equal to the danger colour, the danger state keeps its own token and word', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ok(design('vsb-a000000001', 'Alder Made-up', DANGER_DARK))));
    render(<div><EntityChip vsbId="vsb-a000000001" /><p data-testid="a-danger-state" className="text-danger">Refused</p></div>);
    const chip = await screen.findByTestId('entity-chip');
    const state = screen.getByTestId('a-danger-state');
    expect(state.className).toBe('text-danger');
    expect(state.getAttribute('style')).toBeNull();
    expect(state.textContent).toBe('Refused');
    expect(chip.textContent).not.toContain('Refused');
    expect(chip.contains(state)).toBe(false);
  });

  it('a change of entity reads the chip again, and a late answer for the entity before is set aside', async () => {
    let releaseFirst: (v: unknown) => void = () => {};
    const first = new Promise(r => { releaseFirst = r; });
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (url.includes('vsb-a000000001')) { await first; return ok(design('vsb-a000000001', 'Alder Made-up', DANGER_DARK)); }
      return ok(design('vsb-b000000002', 'Birch Made-up', 'rgb(29, 78, 216)'));
    }));
    const view = render(<EntityChip vsbId="vsb-a000000001" />);
    view.rerender(<EntityChip vsbId="vsb-b000000002" />);
    await waitFor(() => expect(screen.getByTestId('entity-chip-name').textContent).toBe('Birch Made-up'));
    releaseFirst(undefined);
    await new Promise(r => setTimeout(r, 20));
    expect(screen.getByTestId('entity-chip-name').textContent).toBe('Birch Made-up');
    expect(screen.getByTestId('entity-chip').getAttribute('data-accent')).toBe('rgb(29, 78, 216)');
    expect(screen.getAllByTestId('entity-chip')).toHaveLength(1);
  });
});
