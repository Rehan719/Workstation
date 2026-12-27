// W1672 - the sidebar with a reviewer signed in. A reviewer is not shown an administrator's page in any group or among
// the pinned, and is shown every other page; an administrator, and the one person with sign-in off, are shown every
// page; while the session is being read none of the administrator's pages is shown. The feedback box sends the words
// and the page it is on, and says kept, or the route's reason. Mounted against what the routes answered on a fresh
// store with sign-in on (Sidebar.reviewer.fixture.json, captured by w1672_capture.py: the session of a made-up
// reviewer, of a made-up administrator, with sign-in off, and the feedback route's answers to that reviewer).
// Capture (W1769): Sidebar.reviewer.fixture.json - captured again by g168_capture.py; how it was first captured: W1673 -
// capture the rendered tests' fixtures from the routes' own answers, on a fresh store, in this process only. Its
// script (w1673_capture.py) is not kept in the tree: it names the tester sandbox's variable, which only the sandbox's
// own two files may name.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Sidebar.reviewer.fixture.json';
import { Sidebar } from './Sidebar';
import { ADMIN_PAGES } from '../../lib/roles';
import { togglePinned } from '../../lib/userPrefs';

type Answer = { status: number; body: unknown };
const ME = '/api/v1/auth/me';
const FEEDBACK = '/api/v200/contribute/feedback';
//  W2407 (2026-12-05), CHANGED ON PURPOSE: the Owner's sections (lib/navRegistry.ts); Administration is drawn only for an
//  account its role admits, so a section not drawn is not opened
const GROUPS = ['Home', 'Work and organisation', 'Learning', 'Law and care', 'Money', 'Science and tools',
  'Settings and governance', 'Administration'];
//  the administrator's pages by the names the sidebar gives them, one for each id in ADMIN_PAGES
const ADMIN_NAMES: Record<string, string> = {
  accounts: 'Accounts', admin: 'Entity Control', organism: 'Organism', 'sovereign-evolution': 'Sovereign Evolution',
  'sole-trader': 'Sole trader',   // W1692 - the Owner's sole-trader pack, an administrator's page
  safeguarding: 'Safeguarding',   // G162 - the safeguarding lead's page
  'feedback-inbox': 'Feedback inbox',   // W1674 - the feedback inbox, an administrator's page
};
//  W2407 (2026-12-05), CHANGED ON PURPOSE (W2407 first-impression): the page audit's main navigation; Economy, Native AI,
//  Change Control and Support are in the palette, Contribute is not built yet (planned)
const PRODUCT = ['Dashboard', 'My Work', 'Law', 'Care', 'Genesis Journey', 'Projects', 'Business Plan', 'Marketplace',
  'Science', 'Resource Fabric', 'Governance Hub', 'Settings'];

const answer = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });

//  the session route answers `me` (or waits for `held`); the feedback route answers `fed` and keeps what it was sent
function serve(me: Answer | Promise<Answer>, fed: Answer = captured.feedback_kept) {
  const sent: unknown[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url === ME) return answer(await me);
    if (url === FEEDBACK && init?.method === 'POST') {
      sent.push(JSON.parse(String(init.body)));
      return answer(fed);
    }
    return { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) };
  }));
  return sent;
}

const mount = () => render(
  <MemoryRouter initialEntries={['/law']}><Sidebar activeTab="law" setActiveTab={() => undefined} /></MemoryRouter>);
const openEveryGroup = () => {
  const drawn = GROUPS.filter(g => screen.queryByRole('button', { name: g }));
  expect(drawn.length).toBeGreaterThanOrEqual(7);
  drawn.forEach(g => fireEvent.click(screen.getByRole('button', { name: g })));
};
//  W2407 - Entity Control's address (/admin) shows no page (a redirect home): it is in no section for anyone, and an
//  administrator finds it in the palette under "Held or not built yet". CHANGED ON PURPOSE (2026-12-05, W2407
//  first-impression): the administrator's health pages (Organism, Sovereign Evolution) are in the palette, and the
//  sole-trader pack is in the sidebar with sign-in off only (with sign-in on it answers only where its setting is on)
const NOT_BUILT = ['Entity Control', 'Organism', 'Sovereign Evolution'];
const SIGNED_IN_OFF_ONLY = ['Sole trader'];
const shown = (name: string) => screen.queryAllByRole('button', { name }).length;

describe('Sidebar, with a reviewer signed in (W1672)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('shows a reviewer no administrator\'s page, pinned or in a group, and every other page', async () => {
    togglePinned('organism');
    togglePinned('law');
    serve(captured.me_reviewer);
    mount();
    await waitFor(() => expect(screen.getByRole('button', { name: 'Sign out' })).toBeInTheDocument());
    expect(screen.getByText(captured.me_reviewer.body.username)).toBeInTheDocument();
    openEveryGroup();
    expect(Object.keys(ADMIN_NAMES).sort()).toEqual([...ADMIN_PAGES].sort());
    for (const name of Object.values(ADMIN_NAMES)) expect(shown(name)).toBe(0);
    for (const name of PRODUCT) expect(shown(name)).toBeGreaterThan(0);
    //  the pinned Law is shown twice (pinned and in its group); the pinned Organism not at all
    expect(shown('Law')).toBe(2);
    //  W2407 - a held page (my week, H07) is in no section for an account that is not a review account
    expect(shown('My week')).toBe(0);
  });

  it('shows an administrator every page, the administrator\'s among them', async () => {
    serve(captured.me_admin);
    mount();
    await waitFor(() => expect(screen.getByRole('button', { name: 'Sign out' })).toBeInTheDocument());
    openEveryGroup();
    for (const name of [...Object.values(ADMIN_NAMES), ...PRODUCT]) {
      expect([name, shown(name)]).toEqual([name, NOT_BUILT.includes(name) || SIGNED_IN_OFF_ONLY.includes(name)
        || name === 'Safeguarding' ? 0 : 1]);   // G162: to the lead, or while no lead is known; the server says which
    }
  });

  it('shows every page with sign-in off, where the one person is the Owner', async () => {
    serve(captured.me_off);
    mount();
    await waitFor(() => expect(screen.getByText('Single-user · auth off')).toBeInTheDocument());
    openEveryGroup();
    for (const name of Object.values(ADMIN_NAMES)) expect([name, shown(name)]).toEqual([name, NOT_BUILT.includes(name) ? 0 : 1]);
  });

  it('shows no administrator\'s page while the session is being read', async () => {
    let letGo: (a: Answer) => void = () => undefined;
    serve(new Promise<Answer>(go => { letGo = go; }));
    mount();
    openEveryGroup();
    await waitFor(() => expect(screen.getByTestId('session-not-known').textContent).toBe('Reading the session…'));
    for (const name of Object.values(ADMIN_NAMES)) expect(shown(name)).toBe(0);
    await act(async () => letGo(captured.me_admin));
    //  W2407 - the Administration section is drawn once the answer admits it, closed: it is opened to read its pages
    fireEvent.click(await screen.findByRole('button', { name: 'Administration' }));
    await waitFor(() => expect(shown('Accounts')).toBe(1));
  });

  it('sends feedback with the page it is on, and says it was kept', async () => {
    const sent = serve(captured.me_reviewer);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Leave feedback' }));
    expect(screen.getByText('Feedback on this page (/law)')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Feedback on this page (/law)'), { target: { value: 'W1672 made-up feedback' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));
    await waitFor(() => expect(screen.getByTestId('feedback-said').textContent)
      .toBe(`Kept, with the page ${captured.feedback_kept.body.page}. Thank you.`));
    expect(sent).toEqual([{ text: 'W1672 made-up feedback', page: '/law' }]);
    expect((screen.getByLabelText('Feedback on this page (/law)') as HTMLTextAreaElement).value).toBe('');
  });

  it('says the route\'s reason when the feedback was not kept, and keeps the words', async () => {
    serve(captured.me_reviewer, captured.feedback_refused);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Leave feedback' }));
    fireEvent.change(screen.getByLabelText('Feedback on this page (/law)'), { target: { value: 'W1672 made-up words' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));
    await waitFor(() => expect(screen.getByTestId('feedback-said').textContent)
      .toBe(`Not kept: Failed (HTTP ${captured.feedback_refused.status}): ${captured.feedback_refused.body.detail}`));
    expect((screen.getByLabelText('Feedback on this page (/law)') as HTMLTextAreaElement).value).toBe('W1672 made-up words');
  });
});
