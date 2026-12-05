// W1672 - the sidebar with a reviewer signed in. A reviewer is not shown an administrator's page in any group or among
// the pinned, and is shown every other page; an administrator, and the one person with sign-in off, are shown every
// page; while the session is being read none of the administrator's pages is shown. The feedback box sends the words
// and the page it is on, and says kept, or the route's reason. Mounted against what the routes answered on a fresh
// store with sign-in on (Sidebar.reviewer.fixture.json, captured by w1672_capture.py: the session of a made-up
// reviewer, of a made-up administrator, with sign-in off, and the feedback route's answers to that reviewer).
// Capture (W1769): Sidebar.reviewer.fixture.json - its capture script is not kept; how it was captured: W1673 -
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
const GROUPS = ['Home', 'Work in a Domain', 'Build an Enterprise', 'Platform', 'Governance & Trust', 'System'];
//  the administrator's pages by the names the sidebar gives them, one for each id in ADMIN_PAGES
const ADMIN_NAMES: Record<string, string> = {
  accounts: 'Accounts', admin: 'Entity Control', organism: 'Organism', 'sovereign-evolution': 'Sovereign Evolution',
  'sole-trader': 'Sole trader',   // W1692 - the Owner's sole-trader pack, an administrator's page
  'feedback-inbox': 'Feedback inbox',   // W1674 - the feedback inbox, an administrator's page
};
const PRODUCT = ['Dashboard', 'My Work', 'Law', 'Care', 'Genesis Journey', 'Projects', 'Economy', 'Native AI',
  'Change Control', 'Marketplace', 'Contribute', 'Support', 'Settings'];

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
const openEveryGroup = () => GROUPS.forEach(g => fireEvent.click(screen.getByRole('button', { name: g })));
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
  });

  it('shows an administrator every page, the administrator\'s among them', async () => {
    serve(captured.me_admin);
    mount();
    await waitFor(() => expect(screen.getByRole('button', { name: 'Sign out' })).toBeInTheDocument());
    openEveryGroup();
    for (const name of [...Object.values(ADMIN_NAMES), ...PRODUCT]) expect(shown(name)).toBe(1);
  });

  it('shows every page with sign-in off, where the one person is the Owner', async () => {
    serve(captured.me_off);
    mount();
    await waitFor(() => expect(screen.getByText('Single-user · auth off')).toBeInTheDocument());
    openEveryGroup();
    for (const name of Object.values(ADMIN_NAMES)) expect(shown(name)).toBe(1);
  });

  it('shows no administrator\'s page while the session is being read', async () => {
    let letGo: (a: Answer) => void = () => undefined;
    serve(new Promise<Answer>(go => { letGo = go; }));
    mount();
    openEveryGroup();
    await waitFor(() => expect(screen.getByTestId('session-not-known').textContent).toBe('Reading the session…'));
    for (const name of Object.values(ADMIN_NAMES)) expect(shown(name)).toBe(0);
    await act(async () => letGo(captured.me_admin));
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
