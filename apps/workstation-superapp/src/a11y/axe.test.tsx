// G105 (FU-2241; P11.7's MQ32) - AUTOMATED ACCESSIBILITY CHECKS IN THE RENDERED TEST SUITE. Findings, never
// compliance: axe's rules catch some barriers, never all, and a clean run here says only that these rules found nothing
// on these renders.
//
// axe-core (MPL-2.0) is used here on the Owner's word of 23 Dec 2026,
// "yes approve axe-core for tests and allow the parse5 fix",
// recorded as the Owner's in docs/LICENCE_ADMISSIONS.json: for TESTS ONLY (a root devDependency pinned
// exactly; imported by test files alone, never by a page, so it never enters the built bundle: the census's licence
// check, scripts/capability_census.py licence_admission_problems, refuses it anywhere it would ship).
//
// The rules are the appearance step's (scripts/a11y_axe.mjs AXE_TAGS: WCAG 2.0 and 2.1, A and AA); colour contrast is
// off, as there and because jsdom draws nothing (the step measures it in a real browser). The leg is red on a planted
// unlabelled control and clean on its labelled twin; then the shared parts every page uses (the decision card, the
// confirmation with its typed-back act, the appearance switch open on its menu) are rendered and must show no
// violation.
import axe from 'axe-core';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { AppearanceToggle } from '../components/AppearanceToggle';
import { AskPerson } from '../components/AskPerson';
import { DecisionCard } from '../components/DecisionCard';
import { ThemeProvider } from '../theme/ThemeContext';

const AXE_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'];

async function violations(where: Element): Promise<string[]> {
  const r = await axe.run(where, {
    runOnly: { type: 'tag', values: AXE_TAGS },
    rules: { 'color-contrast': { enabled: false } },
    resultTypes: ['violations'],
  });
  return r.violations.flatMap((v) => v.nodes.map((n) => `${v.id} (${v.impact}): ${n.target.join(' ')}`));
}

const OPTIONS = [
  { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'nothing to undo' },
  { id: 'delete', label: 'Delete it', differs: 'the record is removed', undo: 'it cannot be undone' },
];

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = vi.fn(() => ({ matches: false, media: '', addEventListener: () => undefined,
    removeEventListener: () => undefined })) as unknown as typeof window.matchMedia;
});
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); localStorage.clear(); });

describe('G105: the rule engine in the rendered suite', () => {
  it('names a planted unlabelled control, and nothing on its labelled twin', async () => {
    const { container } = render(
      <main>
        <input id="planted-unlabelled" type="text" />
        <label htmlFor="labelled-twin">Your name</label>
        <input id="labelled-twin" type="text" />
      </main>,
    );
    expect(await violations(container)).toEqual(['label (critical): #planted-unlabelled']);
  });

  it('the decision card shows no violation', async () => {
    const { container } = render(
      <DecisionCard question="Decide the gate?" options={OPTIONS} onChoose={() => {}} onNotNow={() => {}} />,
    );
    expect(await violations(container)).toEqual([]);
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('decision-card').textContent).toContain('Each is said below with what it does and what undoing it costs.'));
  });

  it('the confirmation, with its typed-back act, shows no violation', async () => {
    const { container } = render(
      <AskPerson question="Delete the record?" kind="confirmation" options={OPTIONS}
        typeBack={{ optionId: 'delete', text: 'delete', label: 'Type delete to confirm' }} onChoose={() => {}} />,
    );
    expect(await violations(container)).toEqual([]);
  });

  it('the appearance switch, open on its menu, shows no violation', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: 'OK',
      json: async () => ({ hold: 'H00', open: true, said: 'open' }) }) as unknown as Response));
    const { container } = render(<ThemeProvider><AppearanceToggle /></ThemeProvider>);
    const button = await waitFor(() => screen.getByTestId('appearance-toggle'));
    fireEvent.click(button);
    await waitFor(() => expect(screen.getAllByRole('menuitemradio').length).toBe(3));
    expect(await violations(container)).toEqual([]);
  });
});
