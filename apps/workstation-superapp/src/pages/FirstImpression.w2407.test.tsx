// W2407 first-impression pass (2026-12-05) - the ten faults the page audit found (S/page_audit_2026-12-05.md, B1-B10),
// each on its own page, rendered. The accounts are made up and every answer is stood in for here; the server's own
// answers these stand in for (the 403s, the 404s and their sentences, the 423 of a hold) are held equal to the
// server's by the spine's guard (test_w2407, its first-impression leg), which reads this file's literals.
//  B1 the home page asks the heartbeat's and the organism's status of an administrator only (and with sign-in off);
//  B2 a business plan that is not there (404) is an empty state, and a plan that could not be read (503) keeps its card;
//  B3 the economy opens an account that is not the administrator's on its own entity, or says it has none yet;
//     the capital tab asks the heartbeat of an administrator only;
//  B4 the Board tab asks nothing under /api/v1/board of any other account, and says whose the Board is;
//  B5 the sole-trader page says plainly that the pack is off (its 404), and asks nothing else of the pack;
//  B6 Settings asks the protected-entities record of the administrator only; a held learning goal says its hold;
//  B7 Horizon Companion asks the Owner's archive of the administrator only;
//  B8 the organism page refused (403) says it is the administrator's page, never that the backend may be starting;
//  B9 a children's circle not kept yet (404) is an empty state, not an alert;
//  B10 the Religion hub's tab strip wraps inside its card, and every tab takes a click.
// And the Owner's own check of the same day (D1-D4, E, F): D1 is B6; D2 an account in no circle is asked the circle once,
// never its teaching, total or events; D3 the author's page is asked only of an account that may author; D4 nothing is
// asked of the vitals route before sign-in, and nothing polls; E the first-run tour opens clear of the top bar and closes
// with Escape, focus given back (F, the build's CSS warning, is held by the spine's guard: it is no rendered thing).
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

//  the pages these two hubs open stand in as stubs: what is read is which the hub opens, and with what
vi.mock('./enterprise/VSBEconomy', () => ({
  VSBEconomy: ({ start = 'workstation-idbo', apex = true }: { start?: string; apex?: boolean }) =>
    <p>stub: economy of {start}{apex ? ' with the apex' : ''}</p>,
}));
vi.mock('./enterprise/BoardOfDirectors', () => ({ BoardOfDirectors: () => <p>stub: the board</p> }));
//  the tour's library stands in: what is read is what the tour asks of it (its steps, whether it runs, its overlay)
const joyride = vi.hoisted(() => ({ last: null as null | Record<string, unknown> }));
vi.mock('react-joyride', () => ({ default: (p: Record<string, unknown>) => { joyride.last = p; return <p>stub: tour {p.run ? 'running' : 'closed'}</p>; } }));

import { DashboardNew } from './DashboardNew';
import { BusinessPlan } from './enterprise/BusinessPlan';
import { EconomyCenter } from './enterprise/EconomyCenter';
import { CapitalDashboard } from './enterprise/CapitalDashboard';
import { LivingOrganisationHub } from './LivingOrganisationHub';
import { SoleTrader } from './SoleTrader';
import { Settings } from './Settings';
import LearningGoalSetting from '../components/qep/LearningGoalSetting';
import { HorizonCompanion } from './governance/HorizonCompanion';
import { OrganismDashboard } from './organism/OrganismDashboard';
import { CircleTotal } from './children/CircleTotal';
import { ReligionHub } from './domains/ReligionHub';
import { AdaptiveUIProvider } from '../components/AdaptiveUIProvider';
import { CirclePanel } from '../components/qep/CirclePanel';
import { CircleTeaching } from '../components/qep/CircleTeaching';
import { Competitions } from '../components/qep/Competitions';
import { LessonAuthoring } from '../components/qep/LessonAuthoring';
import { useWorkstationBiometrics, NOT_ASKED_SIGNED_OUT } from '../hooks/useWorkstationBiometrics';
import { FirstRunTour, NARROW_TOUR, TOUR_CARD, TOUR_SEEN } from '../components/FirstRunTour';

type Answer = { status: number; body: unknown };
const ME = '/api/v1/auth/me';
//  the session's answers (GET /api/v1/auth/me): an account that is not an administrator, and sign-in off
const USER: Answer = { status: 200, body: { username: 'w2407-made-up-user', role: 'user' } };
const OFF: Answer = { status: 200, body: { auth_enabled: false } };
//  the server's own sentences these stand in for (held equal to the server's by test_w2407's first-impression leg)
const ADMIN_ONLY = 'Admin access required.';
const NO_PLAN = 'No plan for workstation.';
const NO_CIRCLE = "You keep no children's circle yet, so there is no total to show.";
const PACK_OFF = "The sole-trader pack is off on this machine: it runs on the Owner's own install, with sign-in off on a machine that is not a production deployment, or with sign-in on where the machine's own setting SOLE_TRADER_PACK_ENABLED turns it on, and then for the administrator alone, so nothing of it is served here. Prepared, checked, not advice: the Owner is responsible for every figure entered with HMRC, and nothing is filed by the platform.";
const NO_QEP_CIRCLE = 'You are in no circle on this platform, so there is nothing to show.';
const GOAL_HELD = "Held: the four tracks, the lesson player, the next-lesson suggestion and the record of completion are built and held from the public. What opens them: the Owner's dated release of this hold, once each track's texts are rows of the register of sources whose permits name teaching it and a scholar is rostered for it. They are open only to the Owner's review accounts until then, and this account is not one of them. Nothing was read or written.";

//  fetch answers each url from `answers` (a path, or a path with its query), the session from `me`; every url asked is kept
function serveFetch(me: Answer, answers: Record<string, Answer> = {}) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    const a = url === ME ? me : answers[url] ?? answers[url.split('?')[0]]
      ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body };
  }));
  return asked;
}
//  axios.get answers the same way, by url; every url asked is kept
function serveAxios(answers: Record<string, Answer> = {}) {
  const asked: string[] = [];
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    asked.push(url);
    const a = answers[url] ?? answers[url.split('?')[0]] ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    if (a.status >= 400) {
      throw Object.assign(new Error(`Request failed with status code ${a.status}`),
                          { isAxiosError: true, response: { status: a.status, data: a.body } });
    }
    return { status: a.status, data: a.body } as never;
  });
  return asked;
}
//  for pages that read axios with validateStatus (every status answered, none thrown)
function serveAxiosAnswering(answers: Record<string, Answer> = {}) {
  const asked: string[] = [];
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    asked.push(url);
    const a = answers[url] ?? answers[url.split('?')[0]] ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { status: a.status, data: a.body } as never;
  });
  return asked;
}
//  the Quran studio's three circle panels, in QEPStudio's order (the circle's one read tells the other two)
const CircleTrio: React.FC = () => (<>
  <CirclePanel signedIn onPractise={() => undefined} />
  <CircleTeaching signedIn />
  <Competitions signedIn />
</>);
const Vitals: React.FC<{ asking: boolean }> = ({ asking }) => {
  const b = useWorkstationBiometrics(20, asking);
  return <p>vitals: {b.unread ?? 'read'}</p>;
};
const settle = () => act(async () => { await new Promise(r => setTimeout(r, 30)); });
const at = (path: string, el: React.ReactElement) => render(<MemoryRouter initialEntries={[path]}>{el}</MemoryRouter>);

describe('the first impression: the page audit\'s ten faults, each fixed (W2407)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('B1: the home page asks the heartbeat and the organism of an administrator only, and shows another account no red banner', async () => {
    const asked = serveAxios({ '/api/v1/projects/': { status: 200, body: [] },
      '/api/v1/heartbeat/status': { status: 403, body: { detail: ADMIN_ONLY } },
      '/api/v1/organism/status': { status: 403, body: { detail: ADMIN_ONLY } } });
    const fetched = serveFetch(USER);
    at('/', <DashboardNew />);
    await waitFor(() => expect(screen.getByTestId('autonomy-levers').textContent).toBe(
      "Self-running is a set of heartbeat levers, which only an administrator's account reads and sets."));
    await settle();
    expect(fetched).toContain(ME);
    expect(asked.filter(u => u.startsWith('/api/v1/heartbeat') || u.startsWith('/api/v1/organism'))).toEqual([]);
    expect(screen.getByTestId('home-vitals-line').textContent).toBe("the organism's health is the administrator's to read");
    expect(document.body.textContent).not.toContain("Could not read the organism's health");
    expect(document.body.textContent).not.toContain(ADMIN_ONLY);
  });

  it('B1: with sign-in off the home page still reads the heartbeat and the organism', async () => {
    const asked = serveAxios({ '/api/v1/projects/': { status: 200, body: [] },
      '/api/v1/heartbeat/status': { status: 200, body: { auto_economy: false, running: false } },
      '/api/v1/organism/status': { status: 200, body: { composite_health: 0.9, mode: 'NOMINAL' } } });
    serveFetch(OFF);
    at('/', <DashboardNew />);
    await waitFor(() => expect(asked).toContain('/api/v1/heartbeat/status'));
    await waitFor(() => expect(asked).toContain('/api/v1/organism/status'));
  });

  it('B2: a plan that is not there (404) is the empty state, never a file to fix; a plan that could not be read keeps its card', async () => {
    serveFetch(OFF, { '/api/v1/business-plan': { status: 404, body: { detail: NO_PLAN } } });
    const first = at('/business-plan', <BusinessPlan />);
    await waitFor(() => expect(screen.getByTestId('plan-none').textContent).toContain('No plan has been written here yet'));
    expect(screen.getByTestId('plan-none-genesis').getAttribute('href')).toBe('/genesis');
    expect(screen.queryByTestId('plan-unreadable')).toBeNull();
    expect(document.body.textContent).not.toContain('Fix or restore the file');
    first.unmount();
    vi.unstubAllGlobals();
    serveFetch(OFF, { '/api/v1/business-plan': { status: 503, body: { detail: 'w2407 made up: the plan file could not be read whole; nothing was written' } } });
    at('/business-plan', <BusinessPlan />);
    await waitFor(() => expect(screen.getByTestId('plan-unreadable').textContent).toContain('Fix or restore the file'));
    expect(screen.queryByTestId('plan-none')).toBeNull();
  });

  it('B3: the economy opens another account on its own entity, or says it has none yet; never the apex', async () => {
    const asked = serveFetch(USER, { '/api/v1/economy/living-vsbs': { status: 200, body: { living_vsbs: [] } } });
    const first = at('/economy', <EconomyCenter />);
    await waitFor(() => expect(screen.getByTestId('economy-no-entity').textContent).toContain('No entity yet'));
    expect(screen.getByTestId('economy-no-entity-genesis').getAttribute('href')).toBe('/genesis');
    expect(screen.queryByText(/stub: economy of/)).toBeNull();
    expect(asked.filter(u => u.includes('workstation-idbo'))).toEqual([]);
    first.unmount();
    vi.unstubAllGlobals();
    serveFetch(USER, { '/api/v1/economy/living-vsbs': { status: 200, body: { living_vsbs: [{ vsb_id: 'vsb-w2407-made-up', name: 'Made up' }] } } });
    const second = at('/economy', <EconomyCenter />);
    await waitFor(() => expect(screen.getByText(/stub: economy of/).textContent).toBe('stub: economy of vsb-w2407-made-up'));
    second.unmount();
    vi.unstubAllGlobals();
    const offAsked = serveFetch(OFF);
    at('/economy', <EconomyCenter />);
    await waitFor(() => expect(screen.getByText(/stub: economy of/).textContent).toBe('stub: economy of workstation-idbo with the apex'));
    expect(offAsked.filter(u => u.startsWith('/api/v1/economy/living-vsbs'))).toEqual([]);
  });

  it('B3: the capital tab asks the heartbeat of an administrator only', async () => {
    serveAxios({});
    const asked = serveFetch(USER);
    render(<CapitalDashboard />);
    await waitFor(() => expect(screen.getByTestId('capital-autonomy-lever').textContent).toContain("the administrator's lever"));
    await settle();
    expect(asked.filter(u => u.startsWith('/api/v1/heartbeat'))).toEqual([]);
  });

  it('B4: the Board tab asks nothing of the Board for another account, and says whose it is', async () => {
    const asked = serveFetch(USER);
    const first = at('/ceo?tab=board', <LivingOrganisationHub />);
    await waitFor(() => expect(screen.getByTestId('board-administrators').textContent).toContain("The Board is the administrator's"));
    expect(screen.queryByText('stub: the board')).toBeNull();
    expect(asked.filter(u => u.startsWith('/api/v1/board'))).toEqual([]);
    first.unmount();
    vi.unstubAllGlobals();
    serveFetch(OFF);
    at('/ceo?tab=board', <LivingOrganisationHub />);
    await screen.findByText('stub: the board');
  });

  it('B5: a pack that is off is said plainly, in the route\'s own sentence, and nothing else of the pack is asked', async () => {
    const asked = serveFetch(USER, { '/api/v1/sole-trader/ledger': { status: 404, body: { detail: PACK_OFF } } });
    render(<SoleTrader />);
    await waitFor(() => expect(screen.getByTestId('sole-trader-off').textContent).toBe(PACK_OFF));
    await settle();
    expect(screen.queryByTestId('sole-trader-read-failed')).toBeNull();
    expect(asked.filter(u => u.startsWith('/api/v1/sole-trader/'))).toEqual(['/api/v1/sole-trader/ledger']);
  });

  it('B6: Settings asks the protected-entities record of the administrator only', async () => {
    const asked = serveFetch(USER);
    at('/settings', <Settings />);
    await waitFor(() => expect(asked).toContain(ME));
    await settle();
    expect(asked.filter(u => u.startsWith('/api/v1/economy/protected-entities'))).toEqual([]);
    expect(screen.queryByTestId('protected-entities-panel')).toBeNull();
  });

  it('B6: a learning goal held for the account says its hold, in the route\'s sentence', async () => {
    serveFetch(USER, { '/api/v1/qep/learning-goals': { status: 423, body: { detail: GOAL_HELD } } });
    render(<LearningGoalSetting prefs={{} as never} update={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('learning-goal-held').textContent).toBe(`Your learning goal: ${GOAL_HELD}`));
    expect(screen.queryByTestId('learning-goal-setting')).toBeNull();
  });

  it('B7: Horizon Companion asks the Owner\'s archive of the administrator only, and says whose it is', async () => {
    const asked = serveAxiosAnswering({ '/api/v1/horizon/records?limit=25': { status: 200, body: { records: [] } },
      '/api/v1/horizon/consumption?limit=100': { status: 200, body: { records: [] } } });
    serveFetch(USER);
    render(<HorizonCompanion />);
    await waitFor(() => expect(screen.getByTestId('horizon-archive-not-served').textContent?.trim()).toBe(
      "The Owner's archive is the administrator's: only an administrator's account reads its index or searches it, so it is not asked for here."));
    await settle();
    expect(asked.filter(u => u.startsWith('/api/v1/horizon/archive'))).toEqual([]);
  });

  it('B8: the organism page refused says it is the administrator\'s page, never that the backend may be starting', async () => {
    const asked = serveAxiosAnswering({ '/api/v1/organism/status': { status: 403, body: { detail: ADMIN_ONLY } },
      '/api/v1/organism/signals?n=30': { status: 403, body: { detail: ADMIN_ONLY } } });
    render(<OrganismDashboard />);
    await waitFor(() => expect(screen.getByTestId('organism-administrators').textContent).toContain(
      `The organism's status is the administrator's pageOnly an administrator's account reads it, so nothing of it is shown here (the server answered: ${ADMIN_ONLY}).`));
    expect(document.body.textContent).not.toContain('backend may be starting up');
    expect(asked.filter(u => u === '/api/v1/organism/status')).toHaveLength(1);
  });

  it('B9: a children\'s circle not kept yet is said plainly as an empty state, not as an alert', async () => {
    serveFetch(USER, { '/api/v1/qep/children/circle/total': { status: 404, body: { detail: NO_CIRCLE } } });
    at('/children/circle-total', <CircleTotal />);
    await waitFor(() => expect(screen.getByTestId('children-tool-empty-said').textContent).toBe(NO_CIRCLE));
    expect(screen.queryByRole('alert')).toBeNull();
    expect(document.body.textContent).not.toContain('Failed (HTTP 404)');
  });

  it('B10: the Religion hub\'s tab strip wraps inside its card, and every tab takes a click', async () => {
    vi.spyOn(axios, 'get').mockImplementation(async () => ({ status: 200, data: { schools: [] } }) as never);
    vi.spyOn(axios, 'post').mockImplementation(() => new Promise(() => undefined) as never);
    serveFetch(OFF);
    render(<MemoryRouter initialEntries={['/religion']}><AdaptiveUIProvider><ReligionHub /></AdaptiveUIProvider></MemoryRouter>);
    const strip = await screen.findByTestId('religion-scholarly-tabs');
    for (const c of ['flex', 'flex-wrap', 'min-w-0', 'max-w-full']) expect(strip.className.split(' ')).toContain(c);
    expect(screen.getByTestId('religion-scholarly-head').className.split(' ')).toContain('flex-wrap');
    const names = ['Wisdom', 'Dialogue', 'Passages', 'Halal Review', 'Hadith', 'QEP Flagship'];
    expect(Array.from(strip.querySelectorAll('button')).map(b => b.textContent)).toEqual(names);
    for (const name of names) {
      const tab = Array.from(strip.querySelectorAll('button')).find(b => b.textContent === name)!;
      fireEvent.click(tab);
      //  CHANGED ON PURPOSE (G144): the page draws the semantic name, so the test reads it
      await waitFor(() => expect([name, tab.className.includes('text-accent')]).toEqual([name, true]));
    }
  });

  it('D2: an account in no circle is asked the circle once, never its teaching, total or events', async () => {
    const asked = serveFetch(USER, { '/api/v1/qep/circle': { status: 404, body: { detail: NO_QEP_CIRCLE } },
      '/api/v1/qep/challenge': { status: 423, body: { detail: 'w2407 made up: the challenge is held here' } } });
    render(<CircleTrio />);
    await waitFor(() => expect(asked).toContain('/api/v1/qep/challenge'));
    await settle();
    expect(asked.filter(u => u.startsWith('/api/v1/qep/circle'))).toEqual(['/api/v1/qep/circle']);
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('D3: the author\'s page is asked only of an account that may author, never of a review account', async () => {
    const asked = serveFetch({ status: 200, body: { username: 'w2407-made-up-review', role: 'user', review_account: { kind: 'owner-review' } } },
      { '/api/v1/qep/authored-lessons': { status: 200, body: { lessons: [], said: 'none', basis: 'w2407 made up' } } });
    const first = render(<LessonAuthoring signedIn />);
    await waitFor(() => expect(asked).toContain('/api/v1/qep/authored-lessons'));
    await settle();
    expect(asked.filter(u => u.startsWith('/api/v1/qep/authoring'))).toEqual([]);
    first.unmount();
    vi.unstubAllGlobals();
    const plain = serveFetch(USER, { '/api/v1/qep/authored-lessons': { status: 200, body: { lessons: [], said: 'none', basis: 'w2407 made up' } } });
    render(<LessonAuthoring signedIn />);
    await waitFor(() => expect(plain).toContain('/api/v1/qep/authoring'));
  });

  it('D4: nothing is asked of the vitals route before sign-in, and nothing polls', async () => {
    const asked = serveAxiosAnswering({ '/api/v1/biometrics/status': { status: 401, body: { detail: 'Not authenticated' } } });
    const first = render(<Vitals asking={false} />);
    await screen.findByText(`vitals: ${NOT_ASKED_SIGNED_OUT}`);
    await act(async () => { await new Promise(r => setTimeout(r, 120)); });
    expect(asked).toEqual([]);
    first.unmount();
    render(<Vitals asking />);
    await waitFor(() => expect(asked.length).toBeGreaterThan(1));   // signed in (or sign-in off): asked, and polled
  });

  it('E: the first-run tour opens clear of the top bar, closes with Escape, and gives focus back', async () => {
    const before = document.createElement('button');
    before.textContent = 'w2407 made-up focused control';
    document.body.appendChild(before);
    before.focus();
    render(<FirstRunTour steps={[{ target: 'body', placement: 'center', content: 'w2407 made-up welcome' }]} />);
    await screen.findByText('stub: tour running');
    expect(joyride.last!.disableOverlay).toBe(true);
    expect(joyride.last!.disableCloseOnEsc).toBe(true);
    (document.activeElement as HTMLElement | null)?.blur();
    fireEvent.keyDown(window, { key: 'Escape' });
    await screen.findByText('stub: tour closed');
    expect(localStorage.getItem(TOUR_SEEN)).toBe('1');
    expect(document.activeElement).toBe(before);
    before.remove();
  });

  it('E (review 1): on a narrow window every step is a centred card no taller than leaves the top bar clear', async () => {
    const steps = [{ target: 'body', placement: 'center' as const, content: 'w2407 made-up welcome' },
      { target: '.w2407-made-up-button', placement: 'bottom' as const, content: 'w2407 made-up anchored step' }];
    const had = window.matchMedia;
    const asked: string[] = [];
    let narrow = true;
    window.matchMedia = ((q: string) => { asked.push(q); return { matches: narrow, media: q } as MediaQueryList; }) as typeof window.matchMedia;
    try {
      const first = render(<FirstRunTour steps={steps} />);
      await screen.findByText('stub: tour running');
      expect(asked).toContain(NARROW_TOUR);
      expect((joyride.last!.steps as { placement: string }[]).map(s => s.placement)).toEqual(['center', 'center']);
      expect((joyride.last!.styles as { tooltip: unknown }).tooltip).toEqual(TOUR_CARD);
      expect(TOUR_CARD.maxHeight).toBe('calc(100vh - 192px)');
      first.unmount();
      narrow = false;                                  // a wide window: each step placed as written
      render(<FirstRunTour steps={steps} />);
      await screen.findByText('stub: tour running');
      expect((joyride.last!.steps as { placement: string }[]).map(s => s.placement)).toEqual(['center', 'bottom']);
    } finally { window.matchMedia = had; }
  });
});
