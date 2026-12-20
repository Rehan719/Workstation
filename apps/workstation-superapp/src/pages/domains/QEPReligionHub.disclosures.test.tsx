// W1770 (merged round M39; FU-399 part 113, P3.30) - the Quran platform's three disclosures that ledger v13's tier-3
// findings left held only by source scans (test_p3b_r4's D1 and D3): the /qep header's stage and its link to the
// roadmap, the Recitation tab that says recitation is not scored, and the roadmap's finance card. Each is now read where
// a person sees it, on the rendered page; the scans stay.
//
// The hub is mounted against its route's own answers (QEPReligionHub.fixture.json, captured by w1079_capture.py: the
// verse a placeholder, and the route's own 503); its other cards are stand-ins that say what they are, as in
// QEPReligionHub.test.tsx. The roadmap (components/QEPFlagshipFeatures.tsx, rendered on the Religion hub's QEP tab) is
// mounted with the app's own route table as captured (QEPFlagshipFeatures.fixture.json, captured by w1761_capture.py:
// the mounted contribution routes): the card says a contribution "is recorded by its route" exactly when both routes
// are mounted, and its chip reads "built · held" by the card's own kind (G56: QEP's own books sends to them, held, H18).
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './QEPReligionHub.fixture.json';
import routes from '../../components/QEPFlagshipFeatures.fixture.json';

vi.mock('../../components/QEPStudio', () => ({ QEPStudio: () => <p>studio stand-in</p> }));
vi.mock('../../components/qep/QEPIntelligence', () => ({ default: () => <p>intelligence stand-in</p> }));
vi.mock('../../components/QepDonorStatement', () => ({ default: () => <p>donor statement stand-in</p> }));
//  G56 (W1921) - QEP's own books and its governance, each a stand-in here (QepBooks.test.tsx renders them)
vi.mock('../../components/QepBooks', () => ({ default: () => <p>qep books stand-in</p> }));
vi.mock('../../components/QepGovernance', () => ({ default: () => <p>qep governance stand-in</p> }));
vi.mock('../../components/qep/ScholarReviewPanel', () => ({ default: () => <p>scholar review stand-in</p> }));

import { QEPReligionHub } from './QEPReligionHub';
import { QEPFlagshipFeatures } from '../../components/QEPFlagshipFeatures';

type Answer = { status: number; body: any };

function serve(a: Answer) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = url === '/api/v1/qep/ayah/2/1' ? a : { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body } as unknown as Response;
  }));
}

const mount = (at = '/qep') => render(<MemoryRouter initialEntries={[at]}><QEPReligionHub /></MemoryRouter>);

describe('the Quran platform\'s disclosures, rendered (P3.30: the header, the Recitation tab, the roadmap)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('the header says the platform is in development and links to the roadmap on the Religion hub\'s QEP tab', async () => {
    serve(captured.verse);
    mount();
    await waitFor(() => expect(screen.getByTestId('qep-hub-stage').textContent).toContain('in development'));
    const link = screen.getByTestId('qep-roadmap-link');
    expect(screen.getByTestId('qep-hub-stage').contains(link)).toBe(true);
    expect(link.getAttribute('href')).toBe('/religion?tab=qep');
    expect(link.textContent).toBe('the roadmap on the Religion hub (its QEP tab)');
    expect(screen.getByTestId('qep-hub-stage').textContent).toContain("states each one's state");
  });

  it('the first tab is named Recitation (not scored), and its panel says nothing is scored, under the verse the route returned', async () => {
    serve(captured.verse);
    mount();
    const tab = screen.getByRole('button', { name: /Recitation \(not scored\)/ });
    expect(tab.textContent).toBe('Recitation (not scored)');
    fireEvent.click(tab);
    const v = captured.verse.body;
    await waitFor(() => expect(screen.getByText(v.text_arabic)).toBeTruthy());
    expect(screen.getByText('Recitation assessment unavailable')).toBeTruthy();
    expect(screen.getByText(/Recitation is not scored here, by ruling \(A\.9\.1\)\./)).toBeTruthy();
    expect(screen.getByText(`The text above was retrieved from ${v.source} at ${v.ref}: it is not stored in this page and is never generated.`, { exact: false })).toBeTruthy();
    expect(screen.queryByText(/score:/i)).toBeNull();
  });

  it('with its source unreachable, the Recitation tab still says nothing is scored, and the route\'s reason', async () => {
    serve(captured.unavailable);
    mount('/qep?tab=coach');
    await waitFor(() => expect(screen.getByText(
      `No verse is shown: the sourced text could not be retrieved — Failed (HTTP 503): ${captured.unavailable.body.detail}`)).toBeTruthy());
    expect(screen.getByText(/Recitation is not scored here, by ruling \(A\.9\.1\)\./)).toBeTruthy();
  });

  it('the roadmap\'s finance card says what the route table holds: recorded by its route, QEP\'s own books sends one (held), no real rails', () => {
    render(<MemoryRouter><QEPFlagshipFeatures /></MemoryRouter>);
    const card = screen.getByText('Islamic Finance').closest('div.p-6, [class*="p-6"]') as HTMLElement;
    expect(card).toBeTruthy();
    const mounted = routes.contribution_routes.length === 2;
    expect(mounted).toBe(true);    // the state this capture is in
    expect(within(card).getByText(/is recorded by its route/)).toBeTruthy();
    expect(within(card).getByText(/shown in QEP's own books on this page, held from the public/)).toBeTruthy();
    expect(within(card).getByText(/no real payment rails are enabled/)).toBeTruthy();
    expect(within(card).getByTestId('qep-feature-chip').textContent).toBe('built · held');
    //  the card's panel says the same, on a click
    fireEvent.click(card);
    expect(screen.getByText("Built and held — QEP's own books, on this page")).toBeTruthy();
    //  and the coach is not offered, by ruling: its chip is never "planned"
    const coach = screen.getByText('AI Tajwīd Coach').closest('[class*="p-6"]') as HTMLElement;
    expect(within(coach).getByTestId('qep-feature-chip').textContent).toBe('not offered');
    expect(within(coach).getByText(/recitation is never scored \(Appendix A\.9\.1\)/)).toBeTruthy();
  });
  //  W1976 (F06, part 4; strengthened in review) - test_w630_'s claim, read on the roadmap as drawn: a ratified refusal's
  //  chip says "not offered", never "planned" (both refused cards: the Tajwid coach, A.9.1, and certifications, A.12.2),
  //  and the live module's says "live". The roadmap reads no answer: each chip is drawn from the card's own kind.
  it('the roadmap\'s chips say what is built: each ratified refusal not offered, never planned, and the live module live', async () => {
    render(<MemoryRouter><QEPFlagshipFeatures /></MemoryRouter>);
    const chip = (name: string) => within(screen.getByText(name).closest('[class*="p-6"]') as HTMLElement)
      .getByTestId('qep-feature-chip').textContent;
    await waitFor(() => expect(chip('AI Tajwīd Coach')).toBe('not offered'));
    expect(chip('Certifications')).toBe('not offered');
    expect(chip('Memorization Suite')).toBe('live');
    expect(chip('Islamic Finance')).toBe('built · held');
    const all = screen.getAllByTestId('qep-feature-chip').map(c => c.textContent);
    expect(all.filter(t => t === 'not offered')).toHaveLength(2);
    expect(all).toContain('planned');      // the other cards, so "never planned" above is not vacuous
  });
});
