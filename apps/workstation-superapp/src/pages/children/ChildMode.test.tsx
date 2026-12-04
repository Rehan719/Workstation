// W1958 (P6.19) - child mode, the gate that draws it in place of the adult app, and the guardian's page, rendered
// against answers in the server's shape (agentic_core/auth/child_accounts.py). Every name is made up.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ChildMode } from './ChildMode';
import { ChildModeGate } from '../../components/ChildModeGate';
import { GuardianPanel } from '../../components/GuardianPanel';

const BAND = 'Review access: not released to the public';
const LABEL = 'A computer made these tips, not a teacher. Computers can get things wrong. Your teacher knows best.';
const HOME = {
  display_name: 'Made-up Child One', age_band: '8-10', band: BAND, hello: 'Hello, Made-up Child One! What would you like to do?',
  tools: [
    { id: 'memorisation-practice', path: '/children/memorisation-practice', name: 'Practise remembering, with your grown-up' },
    { id: 'own-past-challenge', path: '/children/own-past-challenge', name: 'Beat your own last week, with your grown-up' },
    { id: 'teaching-aids', path: '/children/teaching-aids', name: 'Lesson sheets, for your teacher' },
    { id: 'private-reflection', path: '/children/private-reflection', name: 'Think and write, with your grown-up' },
    { id: 'self-check-in', path: '/children/self-check-in', name: 'How am I today? With your grown-up' },
  ],
  learning: [
    { id: 'recitation_scoring', name: 'Check my reading', does: 'Read out loud and a computer gives you some tips.', label: LABEL,
      on: true, coming: true, said: 'This is coming soon. It is not ready yet, so nothing happens when you use it today.' },
    { id: 'ask_a_scholar', name: 'Ask a question', does: 'Ask about what you are learning and a computer helps you.',
      label: 'A computer wrote this answer, not a teacher or a scholar.', on: false, coming: true,
      said: 'Your grown-up has switched this off for you.' },
  ],
  tell_someone: { said: 'You can tell someone here.', lead_named: false, lead_said: 'No safeguarding lead is named yet.',
    urgent: ['If you are in danger right now, tell a grown-up near you, or call 999.'] },
  no_ranking: 'No ranking, no streaks and no reminders to come back.', privacy: 'High privacy by default.',
};

type Call = { url: string; method: string; body: any };
function network(answers: (url: string) => [number, any]): Call[] {
  const calls: Call[] = [];
  vi.stubGlobal('fetch', vi.fn(async (u: any, init: any = {}) => {
    const url = String(u);
    calls.push({ url, method: init.method || 'GET', body: init.body ? JSON.parse(init.body) : undefined });
    const [status, body] = answers(url);
    return new Response(JSON.stringify(body), { status });
  }));
  return calls;
}
const childNet = (url: string): [number, any] => {
  if (url === '/api/v1/child-mode/home') return [200, HOME];
  if (url === '/api/v1/child-mode/tell-someone') return [200, { said: 'Thank you for telling us.' }];
  if (url.startsWith('/api/v1/qep/children/')) return [423, { detail: 'HELD: the children\'s tools are held.' }];
  return [404, { detail: 'not here' }];
};

afterEach(() => { vi.unstubAllGlobals(); try { localStorage.clear(); } catch { /* none */ } });

describe('W1958 child mode', () => {
  it('draws the child\'s home: the five tools, the two learning features labelled and coming, tell someone', async () => {
    network(childNet);
    render(<MemoryRouter><ChildMode /></MemoryRouter>);
    await waitFor(() => expect(screen.getAllByTestId('child-mode-tool').length).toBe(5));
    expect(screen.getAllByTestId('child-mode-feature').map(b => b.textContent)).toEqual([
      'Check my reading - This is coming soon. It is not ready yet, so nothing happens when you use it today.',
      'Ask a question - Your grown-up has switched this off for you.']);
    expect(screen.getByTestId('child-mode-band').textContent).toBe(BAND);
    expect(screen.getByTestId('tell-someone-no-lead').textContent).toContain('No safeguarding lead');
    expect(screen.getByTestId('tell-someone-urgent').textContent).toContain('999');
    expect(document.body.textContent || '').not.toMatch(/streak!|leaderboard|points|badge|rank #|you are #/i);
  });

  it('carries tell someone on every one of its screens, and each feature its computer label', async () => {
    network(childNet);
    render(<MemoryRouter><ChildMode /></MemoryRouter>);
    await waitFor(() => expect(screen.getAllByTestId('child-mode-tool').length).toBe(5));
    for (let i = 0; i < 7; i += 1) {
      const buttons = [...screen.getAllByTestId('child-mode-tool'), ...screen.getAllByTestId('child-mode-feature')];
      fireEvent.click(buttons[i]);
      await waitFor(() => expect(screen.getByTestId('child-mode-back').textContent).toBe('Back to my page'));
      expect(screen.getAllByTestId('tell-someone').length).toBe(1);
      if (i >= 5) expect(screen.getByTestId('child-ai-label').textContent).toContain('computer');
      fireEvent.click(screen.getByTestId('child-mode-back'));
      await waitFor(() => expect(screen.getAllByTestId('child-mode-tool').length).toBe(5));
    }
  });

  it('sends a tell-someone message to the safeguarding route and says it was kept', async () => {
    const calls = network(childNet);
    render(<MemoryRouter><ChildMode /></MemoryRouter>);
    await waitFor(() => expect(screen.getAllByTestId('child-mode-tool').length).toBe(5));
    fireEvent.click(screen.getByTestId('tell-someone-open'));
    fireEvent.change(screen.getByTestId('tell-someone-text'), { target: { value: 'a made-up worry' } });
    fireEvent.click(screen.getByTestId('tell-someone-send'));
    await waitFor(() => expect(screen.getByTestId('tell-someone-said').textContent).toBe('Thank you for telling us.'));
    const sent = calls.filter(c => c.method === 'POST');
    expect(sent).toEqual([{ url: '/api/v1/child-mode/tell-someone', method: 'POST', body: { text: 'a made-up worry', page: 'home' } }]);
  });
});

describe('W1958 the gate', () => {
  it('draws child mode, and nothing of the app, for a child\'s account', async () => {
    localStorage.setItem('workstation_token', 'w1958-made-up-token');
    network(url => (url === '/api/v1/auth/me'
      ? [200, { username: 'w1958-child', review_account: { mode: 'child', band: BAND, said: 'Child mode' } }] : childNet(url)));
    render(<MemoryRouter><ChildModeGate><p>the adult app</p></ChildModeGate></MemoryRouter>);
    expect(screen.queryByText('the adult app')).toBeNull();          // nothing of the app while /me is asked
    await waitFor(() => expect(screen.getAllByTestId('child-mode-tool').length).toBe(5));
    expect(screen.queryByText('the adult app')).toBeNull();
  });

  it('draws the app for an adult account, and at once with no token', async () => {
    localStorage.setItem('workstation_token', 'w1958-made-up-token');
    network(() => [200, { username: 'w1958-adult', review_account: { mode: 'adult', band: BAND, said: 'adult' } }]);
    const { unmount } = render(<MemoryRouter><ChildModeGate><p>the adult app</p></ChildModeGate></MemoryRouter>);
    await waitFor(() => expect(screen.queryByText('the adult app')).not.toBeNull());
    unmount();
    localStorage.clear();
    render(<MemoryRouter><ChildModeGate><p>the adult app</p></ChildModeGate></MemoryRouter>);
    expect(screen.queryByText('the adult app')).not.toBeNull();
  });

  //  W1958 review 2 (2026-11-29) - the gate fails closed: a holding screen, never the adult app, while /me fails
  it('draws a neutral holding screen, never the app, while /me is asked or fails, and tries again', async () => {
    localStorage.setItem('workstation_token', 'w1958-made-up-token');
    let me: [number, any] = [503, { detail: 'down' }];
    network(url => (url === '/api/v1/auth/me' ? me : childNet(url)));
    render(<MemoryRouter><ChildModeGate><p>the adult app</p></ChildModeGate></MemoryRouter>);
    expect(screen.getByTestId('child-mode-checking').textContent).toMatch(/Checking who is signed in/);
    await waitFor(() => expect(screen.queryByTestId('child-mode-held')).not.toBeNull());
    expect(screen.queryByText('the adult app')).toBeNull();
    expect(screen.getByTestId('child-mode-held').textContent).not.toMatch(/child|adult/i);
    me = [200, { username: 'w1958-child', review_account: { mode: 'child', band: BAND, said: 'Child mode' } }];
    fireEvent.click(screen.getByTestId('child-mode-held-again'));
    await waitFor(() => expect(screen.getAllByTestId('child-mode-tool').length).toBe(5));
    expect(screen.queryByText('the adult app')).toBeNull();
  });

  it('holds, never the app, when /me cannot be reached or answers what is not JSON', async () => {
    localStorage.setItem('workstation_token', 'w1958-made-up-token');
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch'); }));
    const { unmount } = render(<MemoryRouter><ChildModeGate><p>the adult app</p></ChildModeGate></MemoryRouter>);
    await waitFor(() => expect(screen.queryByTestId('child-mode-held')).not.toBeNull());
    expect(screen.queryByText('the adult app')).toBeNull();
    unmount();
    vi.stubGlobal('fetch', vi.fn(async () => new Response('<html>proxy error</html>', { status: 200 })));
    render(<MemoryRouter><ChildModeGate><p>the adult app</p></ChildModeGate></MemoryRouter>);
    await waitFor(() => expect(screen.queryByTestId('child-mode-held')).not.toBeNull());
    expect(screen.queryByText('the adult app')).toBeNull();
  });

  it('asks again when another tab signs in, and draws child mode for a child signed in there', async () => {
    localStorage.setItem('workstation_token', 'w1958-made-up-token');
    let me: [number, any] = [200, { username: 'w1958-adult', review_account: { mode: 'adult', band: BAND, said: 'adult' } }];
    network(url => (url === '/api/v1/auth/me' ? me : childNet(url)));
    render(<MemoryRouter><ChildModeGate><p>the adult app</p></ChildModeGate></MemoryRouter>);
    await waitFor(() => expect(screen.queryByText('the adult app')).not.toBeNull());
    me = [200, { username: 'w1958-child', review_account: { mode: 'child', band: BAND, said: 'Child mode' } }];
    window.dispatchEvent(new CustomEvent('ws:page-signin-changed'));
    await waitFor(() => expect(screen.queryByText('the adult app')).toBeNull());
    expect(screen.getByTestId('child-mode')).not.toBeNull();
  });
});

describe('W1958 the guardian\'s page', () => {
  it('shows the consent record and each feature\'s notice, switches it, and shows the headings with no claim', async () => {
    const page = { no_ranking: 'No ranking.', privacy: 'High privacy.',
      headings: [{ n: 1, heading: 'Best interests of the child', built: 'Child mode only.', test: 'test_w1958_' }],
      children: [{ child: 'w1958-child', display_name: 'Made-up Child One', age_band: '8-10', who: 'w1958-adult',
        when: '2026-11-29T09:00:00Z', how_verified: 'the Owner\'s command', what_for: ['Recitation scoring (AI-generated)'],
        notice: [{ feature: 'recitation_scoring', name: 'Recitation scoring', does: 'marks a reading', on: true,
          ai: 'It is AI-generated: a teacher or scholar does not check a mark before your child sees it.',
          calibrated: 'calibrated by teachers', now: 'Coming: the round that builds it (W1951-W1953) has not landed.',
          switch: 'You can switch this off.' },
        { feature: 'keep_recordings', name: 'Keeping recordings', does: 'not kept', on: false, switch: 'Off unless on.' }] }] };
    const calls = network(url => (url === '/api/v1/child-mode/guardian' ? [200, page] : [200, {}]));
    render(<GuardianPanel />);
    await waitFor(() => expect(screen.getAllByTestId('guardian-feature').length).toBe(2));
    expect(screen.getByTestId('guardian-consent').textContent).toContain('w1958-adult');
    expect(screen.getByTestId('guardian-feature-ai').textContent).toContain('AI-generated');
    expect(screen.getByTestId('guardian-feature-coming').textContent).toContain('W1951-W1953');
    expect(screen.getByTestId('childrens-code-headings').textContent).not.toMatch(/complian/i);
    fireEvent.click(screen.getAllByTestId('guardian-switch')[0]);
    fireEvent.click(screen.getAllByTestId('guardian-switch')[1]);
    await waitFor(() => expect(calls.filter(c => c.method === 'POST').length).toBe(2));
    expect(calls.filter(c => c.method === 'POST').map(c => [c.url, c.body])).toEqual([
      ['/api/v1/child-mode/guardian/w1958-child/feature/recitation_scoring', { on: false }],
      ['/api/v1/child-mode/guardian/w1958-child/keep-recordings', { on: true }]]);
  });
});
