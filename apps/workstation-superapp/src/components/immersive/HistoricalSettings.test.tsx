// W1919 (P6.9 clause 2; merged round G53) - the historical settings and the virtual mosque, rendered against made-up
// answers in the server's shape: held, only the server's sentence; open, an approved setting through the scene module
// with its flat view, its text equivalent and its narrative read in order, each paragraph with its source; a withheld
// setting says why, and a review account sees the draft banded with what keeps it from a learner and no narrative.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { HistoricalSettings } from './HistoricalSettings';

const FORM = {
  setting_id: 'made-up-setting', kind: 'historical', version: 1, title: 'A made-up setting', summary: 'Made-up summary.',
  layout: [{ id: 'p', label: 'made-up place', kind: 'room', flat: { x: 10, y: 10, w: 40, h: 40 }, at: [0, 0, 0] }],
  stops: ['p'],
  narrative: [{ text: 'A made-up paragraph one.', source: 'made-up-row', at: 'page 1' },
    { text: 'A made-up paragraph two.', source: 'made-up-row', at: 'page 2' }],
};

function serve(hold: object, settings: object | null) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const body = url === '/api/v1/qep/immersive' ? hold : url === '/api/v1/qep/immersive/settings' && settings ? settings : { detail: 'not here' };
    return new Response(JSON.stringify(body), { status: body && 'detail' in (body as object) ? 404 : 200 });
  }));
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('HistoricalSettings: through the scene module, sourced and scholar-approved or withheld (W1919)', () => {
  it('draws only the held sentence while held', async () => {
    serve({ hold: 'H16', open: false, said: 'made-up held sentence' }, null);
    render(<HistoricalSettings />);
    fireEvent.click(screen.getByTestId('settings-open'));
    await waitFor(() => expect(screen.getByTestId('settings-held').textContent).toBe('made-up held sentence'));
    expect(screen.queryByTestId('scene')).toBeNull();
  });

  it('draws an approved setting with its flat view, text equivalent and narrative, each paragraph with its source', async () => {
    serve({ hold: 'H16', open: true, settings_open: true, said: 'made-up band' },
      { settings: [{ setting_id: 'made-up-setting', kind: 'historical', version: 1, setting: FORM, approved: 'made-up approval' }],
        said: 'made-up said', review_view: false, layout: { placeholder: true, said: 'made-up placeholder label', row: 'r' } });
    render(<HistoricalSettings />);
    fireEvent.click(screen.getByTestId('settings-open'));
    await waitFor(() => expect(screen.getByTestId('setting-approved')).toBeTruthy());
    expect(screen.getByTestId('scene-flat')).toBeTruthy();
    expect(screen.getAllByTestId('scene-item').map(b => b.textContent)).toEqual(['1. made-up place']);
    const paras = screen.getAllByTestId('scene-narrative-paragraph').map(p => p.textContent);
    expect(paras).toEqual(['A made-up paragraph one.Source: made-up-row, page 1', 'A made-up paragraph two.Source: made-up-row, page 2']);
    expect(screen.getByTestId('scene-placeholder-label').textContent).toBe('made-up placeholder label');
  });

  it('says why a setting is withheld, and shows a review account the banded draft with no narrative', async () => {
    const draft = { ...FORM, narrative: [], band: 'draft, not approved by a scholar', drafted_by: 'made-up drafter', problems: ['made-up problem'] };
    serve({ hold: 'H16', open: true, settings_open: true, said: 'made-up band' },
      { settings: [{ setting_id: 'made-up-setting', kind: 'historical', version: 1, setting: null, withheld: 'made-up withheld',
        withheld_because: ['made-up problem'], draft }], said: 'made-up said', review_view: true,
        layout: { placeholder: true, said: 'made-up placeholder label', row: 'r' } });
    render(<HistoricalSettings />);
    fireEvent.click(screen.getByTestId('settings-open'));
    await waitFor(() => expect(screen.getByTestId('setting-withheld-said').textContent).toBe('made-up withheld'));
    expect(screen.getByTestId('setting-draft-band').textContent).toBe('draft, not approved by a scholar');
    expect(screen.getByTestId('setting-draft-problems').textContent).toBe('made-up problem');
    expect(screen.queryByTestId('scene-narrative')).toBeNull();
    expect(screen.getByTestId('scene-narrative-withheld').textContent).toBe('made-up problem');
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('setting-withheld').textContent).toContain('draft, not approved by a scholar'));
  });
});
