// G168 (FU-3445) - WHAT THE RELIGION HUB HOLDS BACK, READ WHERE IT IS SAID: the interfaith comparison that is not on the
// page, a screened product's sections that were withheld, and an answer waiting for a named scholar. ReligionHub.tsx and
// its forms rendered with a made-up answer in the halal route's shape; no Qur'anic or other Arabic text is in it.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../components/AdaptiveUIProvider';
import { ReligionHub } from '../pages/domains/ReligionHub';
import captured from '../pages/domains/ReligionHub.fixture.json';
import { ok, serve } from './__tests__/answers';

const mount = (tab: string) => render(
  <MemoryRouter initialEntries={[`/religion?tab=${tab}`]}><AdaptiveUIProvider><ReligionHub /></AdaptiveUIProvider></MemoryRouter>);

describe('G168 what the Religion hub withholds is said on the page', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('G168 the interfaith comparison is said to be absent, and why', async () => {
    serve({ 'GET /api/v1/religion/schools': ok(captured.schools) });
    mount('wisdom');
    await waitFor(() => expect(screen.getByTestId('religion-interfaith-absent').textContent).toContain('until a named scholar approves that exact text'));
  });

  it('G168 a halal screen says which sections were withheld, and that a named scholar has not approved them', async () => {
    serve({ 'GET /api/v1/religion/schools': ok(captured.schools), 'POST /api/v1/religion/halal-review': ok({ assessment: 'made-up answer',
      review_note: 'made-up: no named scholar has approved this text', sections_withheld: ['Halal Status Assessment', 'Critical Issues'],
      ingredient_screen: { flagged: [], declared: 1, unmatched: ['made-up sugar'], basis: 'made-up basis' } }) });
    mount('halal');
    fireEvent.change(await screen.findByLabelText('Product name'), { target: { value: 'Made-up sweets' } });
    fireEvent.change(screen.getByLabelText('Product description'), { target: { value: 'made-up' } });
    fireEvent.change(screen.getByLabelText('Ingredients (one per line)'), { target: { value: 'made-up sugar' } });
    fireEvent.click(screen.getByRole('button', { name: /Screen ingredients/ }));
    await waitFor(() => expect(screen.getByTestId('halal-withheld').textContent).toContain('Withheld until a named scholar approves'));
    const held = screen.getByTestId('halal-withheld').textContent;
    expect(held).toContain('Withheld until a named scholar approves');
    expect(held).toContain('Halal Status Assessment · Critical Issues');
    await waitFor(() => expect(screen.getByTestId('scholar-review-note').textContent).toBe(
      'Scholar review — withheld: made-up: no named scholar has approved this text'));
  });
});
