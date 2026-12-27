// W1958 (P6.19) - child mode, the gate that draws it in place of the adult app, and the guardian's page, rendered
// against answers in the server's shape (agentic_core/auth/child_accounts.py). Every name is made up.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { HELP, IN_DANGER, ChildMode } from './ChildMode';
import { CHECKING_SAID, ChildModeGate, HELD_SAID, SLOW_AFTER_MS } from '../../components/ChildModeGate';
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
    urgent: ['If you are in danger right now, call 999, or tell a grown-up near you.',
      "If you're under 19, you can contact Childline, by phone on 0800 1111 or online.",
      'You can always talk to your teacher or your parent or guardian.'] },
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
  it('says to call 999 while the page is being asked for, and when it cannot be shown', async () => {
    let answer: (r: Response) => void = () => undefined;
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(ok => { answer = ok; })));
    render(<MemoryRouter><ChildMode /></MemoryRouter>);
    expect(screen.getByTestId('child-danger').textContent).toBe(IN_DANGER);
    expect(IN_DANGER).toMatch(/^If you are in danger right now, call 999/);
    answer(new Response(JSON.stringify({ detail: 'made up: not now' }), { status: 503 }));
    await waitFor(() => expect(screen.getByTestId('child-mode-refused')).toBeTruthy());
    expect(screen.getByTestId('child-mode').textContent?.startsWith(IN_DANGER)).toBe(true);
  });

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

  it('G193: a child whose record cannot be read is told so, and has the ways to get help and tell someone, and no empty headings', async () => {
    const hello = 'Your page cannot be opened just now.';
    const box = (name: string) => ({ name, about: `About: ${name}`, ask: 'Write it here', who: 'The lead.', not_for_danger: 'Not for danger.',
      no_names: 'No names.', grown_up: 'Ask a grown-up.' });
    const ways = { my_information: box('Say it was wrong'), hard_to_use: box('Say it is hard'), kept_here: { name: 'Kept here', about: ['Made up.'] } };
    const calls = network(url => (url === '/api/v1/child-mode/home' ? [200, { ...HOME, hello, tools: [], learning: [], ways }] : childNet(url)));
    render(<MemoryRouter><ChildMode /></MemoryRouter>);
    //  the message, G194's one heading with its three buttons, and not a word more
    await waitFor(() => expect(screen.getByTestId('child-mode-home').textContent).toBe(
      `${hello}About this place${ways.my_information.name}${ways.hard_to_use.name}${ways.kept_here.name}`));
    expect(screen.getByTestId('child-mode').textContent?.startsWith(IN_DANGER)).toBe(true);
    expect(screen.getByTestId('tell-someone-urgent').textContent).toContain('999');
    expect(calls.every(c => c.url.startsWith('/api/v1/child-mode/'))).toBe(true);
    //  G194's ways are offered on the shut page too, and open: such a child may complain about just that
    for (const w of [ways.my_information, ways.hard_to_use]) {
      fireEvent.click(await screen.findByRole('button', { name: w.name }));
      expect(await screen.findByText(w.about)).toBeTruthy();
      expect(screen.getByTestId('tell-someone-urgent').textContent).toContain('999');
      fireEvent.click(screen.getByRole('button', { name: /back/i }));
    }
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

// G162's review - a child is never left with a promise that somebody reads their words while nobody can
describe('tell someone says what is true now', () => {
  const urgent = HOME.tell_someone.urgent;
  const CAN = { said: 'S: a grown-up can read it.', lead_named: true, lead_said: '', urgent, sent_said: 'S: kept, a grown-up can read it.',
    kept_only: 'S: your message is kept.', may_not_be_kept: 'S: may not have been kept.', saw_here: 'M: a grown-up can read this.' };
  const NOBODY = { ...CAN, said: 'S: tell a grown-up now. Nobody can read this.', lead_named: false, lead_said: 'S: kept, not read.',
    sent_said: 'S: kept, but nobody can read it.', saw_here: 'M: nobody can read this.' };
  const drawn = async (state: { now: any; home?: number; send?: [number, any]; saw?: any }) => {
    network(url => {
      if (url === '/api/v1/child-mode/home') return [state.home ?? 200, { ...HOME, tell_someone: state.now }];
      if (url === '/api/v1/child-mode/tell-someone') return state.send ?? [200, { said: state.now.sent_said, tell_someone: state.now }];
      if (url === '/api/v1/child-mode/moderation/tell-someone') return [200, { said: state.saw }];
      return childNet(url);
    });
    render(<MemoryRouter><ChildMode /></MemoryRouter>);
    await waitFor(() => expect(screen.getAllByTestId('child-mode-tool').length).toBe(5));
  };
  const box = () => screen.getByTestId('tell-someone').textContent || '';
  const send = () => {
    fireEvent.change(screen.getByTestId('tell-someone-text'), { target: { value: 'a made-up worry' } });
    fireEvent.click(screen.getByTestId('tell-someone-send'));
  };

  //  CHANGED ON PURPOSE (G174, FU-3521: the coordinator's decision of 27 December 2026): the ways to help come before every
  //  word about a message, because a message is never answered at once. It was: that nobody can read it, the ways to help, that
  //  it is kept. That nobody can read it is still said before that it is kept, in bold, and nothing is promised.
  it('says the ways to help first, then that nobody can read it, then that it is kept', async () => {
    await drawn({ now: NOBODY });
    const at = [...urgent, 'Tell someone', NOBODY.said, NOBODY.lead_said].map(x => box().indexOf(x));
    expect(at[0]).toBe(0);
    expect(at.every((x, i) => x >= 0 && (i === 0 || at[i - 1] < x)), at.join()).toBe(true);
    expect(box()).not.toContain('can read it.');
    expect(screen.getByTestId('tell-someone-first').className).toContain('font-bold');
  });

  it('takes the old words away when the answer to a message says the lead has gone', async () => {
    const state: any = { now: CAN, send: [200, { said: NOBODY.sent_said, tell_someone: NOBODY }] };
    await drawn(state);
    expect(box()).toContain(CAN.said);
    fireEvent.click(screen.getByTestId('tell-someone-open'));
    send();
    await waitFor(() => expect(screen.getByTestId('tell-someone-said').textContent).toBe(NOBODY.sent_said));
    expect(box()).not.toContain(CAN.said);
    expect(box()).toContain(NOBODY.said);
  });

  it('asks again when the box is opened, at each screen and on coming back, and what was said of a sent message follows', async () => {
    const state: any = { now: CAN };
    await drawn(state);
    state.now = NOBODY;
    fireEvent.click(screen.getByTestId('tell-someone-open'));
    await waitFor(() => expect(box()).toContain(NOBODY.said));
    state.now = CAN;
    fireEvent.click(screen.getAllByTestId('child-mode-tool')[0]);
    await waitFor(() => expect(box()).toContain(CAN.said));
    send();
    await waitFor(() => expect(screen.getByTestId('tell-someone-said').textContent).toBe(CAN.sent_said));
    state.now = NOBODY;
    fireEvent.focus(window);
    await waitFor(() => expect(screen.getByTestId('tell-someone-said').textContent).toBe(NOBODY.sent_said));
    expect(box()).not.toMatch(/a grown-up can read/);
  });

  it('promises nothing while it cannot be asked, and keeps the ways to help', async () => {
    const state: any = { now: CAN };
    await drawn(state);
    fireEvent.click(screen.getByTestId('tell-someone-open'));
    send();
    await waitFor(() => expect(screen.getByTestId('tell-someone-said').textContent).toBe(CAN.sent_said));
    state.home = 503;
    fireEvent.focus(window);
    await waitFor(() => expect(screen.getByTestId('tell-someone-said').textContent).toBe(CAN.kept_only));
    expect(box()).not.toMatch(/can read/);
    expect(box()).toContain(urgent[0]);
    state.send = [503, { detail: 'x' }];
    send();
    await waitFor(() => expect(screen.getByTestId('tell-someone-said').textContent).toBe(CAN.may_not_be_kept));
  });

  it('says the same of what a child saw, and drops an answer that no longer stands', async () => {
    const state: any = { now: CAN, saw: 'M: kept, a grown-up can read this.' };
    await drawn(state);
    fireEvent.click(screen.getByTestId('tell-a-moderator-open'));
    expect(screen.getByTestId('tell-a-moderator-first').textContent).toBe(CAN.saw_here);
    fireEvent.click(screen.getByTestId('tell-a-moderator-send'));
    await waitFor(() => expect(screen.getByTestId('tell-a-moderator-said').textContent).toBe(state.saw));
    state.now = NOBODY;
    fireEvent.focus(window);
    await waitFor(() => expect(screen.getByTestId('tell-a-moderator-first').textContent).toBe(NOBODY.saw_here));
    expect(box()).not.toMatch(/a grown-up can read/);
  });
});

// G174 (FU-3521, the coordinator's decision of 27 December 2026) - 999, then Childline's number, then the grown-up: the first
// thing on the page and in the message box, open, larger than the page's ordinary words, in every case
describe('the ways to get help are drawn first', () => {
  const SIZES = ['text-xs', 'text-sm', 'text-base', 'text-lg', 'text-xl', 'text-2xl'];
  const size = (e: Element | null): string => (e ? SIZES.find(s => e.classList.contains(s)) ?? size(e.parentElement) : 'none');
  const first = (id: string, inside: string) => {
    const list = screen.getByTestId(id);
    const lines = [...list.querySelectorAll('li')];
    expect(lines.map(l => l.textContent)).toEqual(HELP);
    expect(screen.getByTestId(inside).textContent?.startsWith(HELP.join(''))).toBe(true);
    expect(list.closest('details, [hidden], [aria-hidden="true"]')).toBeNull();
    lines.forEach(l => expect(SIZES.indexOf(size(l)), `${id}: ${size(l)}`).toBeGreaterThanOrEqual(SIZES.indexOf('text-base')));
    //  nothing about writing a message stands before it
    screen.getByTestId(inside).querySelectorAll('button, textarea, input').forEach(b =>
      expect(list.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy());
  };
  const tell = HOME.tell_someone;

  it.each([
    ['a lead known', { ...tell, said: 'S: a grown-up can read it.', lead_named: true, lead_said: '' }],
    ['no lead known', tell],
    ['an answer that carries no line', { ...tell, urgent: [] }],
  ])('%s: on the home and on every other screen', async (_case, now) => {
    let status = 200;
    network(url => (url === '/api/v1/child-mode/home' ? [status, { ...HOME, tell_someone: now }] : childNet(url)));
    render(<MemoryRouter><ChildMode /></MemoryRouter>);
    await waitFor(() => expect(screen.getAllByTestId('child-mode-tool').length).toBe(5));
    const both = () => { first('child-help', 'child-mode'); first('tell-someone-urgent', 'tell-someone'); };
    both();
    fireEvent.click(screen.getByTestId('tell-someone-open'));
    await waitFor(() => expect(screen.getByTestId('tell-someone-text')).toBeTruthy());
    both();
    for (let i = 0; i < 7; i += 1) {
      fireEvent.click([...screen.getAllByTestId('child-mode-tool'), ...screen.getAllByTestId('child-mode-feature')][i]);
      await waitFor(() => expect(screen.getByTestId('child-mode-back')).toBeTruthy());
      both();
      fireEvent.click(screen.getByTestId('child-mode-back'));
      await waitFor(() => expect(screen.getAllByTestId('child-mode-tool').length).toBe(5));
    }
    status = 503;                                       // who can read a message is not known now
    fireEvent.focus(window);
    await waitFor(() => expect(screen.queryByTestId('tell-someone-first')).toBeNull());
    both();
  });

  it('while the page is asked for, and when it is refused', async () => {
    let answer: (r: Response) => void = () => undefined;
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(ok => { answer = ok; })));
    render(<MemoryRouter><ChildMode /></MemoryRouter>);
    first('child-help', 'child-mode');
    answer(new Response(JSON.stringify({ detail: 'made up: not now' }), { status: 503 }));
    await waitFor(() => expect(screen.getByTestId('child-mode-refused')).toBeTruthy());
    first('child-help', 'child-mode');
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
    //  CHANGED ON PURPOSE (FU-3524, the coordinator's decision of 27 December 2026): the three lines of help stand first here,
    //  and one names Childline. The screen's own words still say of nobody that they are a child or an adult.
    const words = screen.getByTestId('child-mode-held').textContent || '';
    expect(words.startsWith(HELP.join(''))).toBe(true);
    expect(words.slice(HELP.join('').length)).toBe(`${HELD_SAID}Try again`);
    expect(words.slice(HELP.join('').length)).not.toMatch(/child|adult/i);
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

// FU-3524 (G174, the coordinator's decision of 27 December 2026) - the ways to get help while it is checked who is signed in
describe('the ways to get help on the sign-in check', () => {
  //  a token of its own for each test: a read still out is shared by whoever asks with the same token (lib/auth.ts)
  let nth = 0;
  const signedIn = () => { nth += 1; localStorage.setItem('workstation_token', `g174-made-up-token-${nth}`); };
  const draw = () => render(<MemoryRouter><ChildModeGate><p>the adult app</p></ChildModeGate></MemoryRouter>);
  const helpFirst = (id: string, said: string) => {
    const box = screen.getByTestId(id);
    const list = screen.getByTestId('child-help');
    expect(box.firstElementChild).toBe(list);
    expect([...list.querySelectorAll('li')].map(l => l.textContent)).toEqual(HELP);
    expect(list.className).toContain('text-lg');                       // the size of the child's page
    expect(list.closest('details, [hidden], [aria-hidden="true"]')).toBeNull();
    expect((box.textContent || '').startsWith(HELP.join('') + said)).toBe(true);
  };
  const tick = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });
  afterEach(() => { vi.useRealTimers(); });

  it('slow: none for one second, then first, for as long as no answer comes', async () => {
    vi.useFakeTimers();
    signedIn();
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(() => undefined)));
    draw();
    expect(SLOW_AFTER_MS).toBe(1000);
    await tick(999);
    expect(screen.getByTestId('child-mode-checking').textContent).toBe(CHECKING_SAID);
    await tick(2);
    helpFirst('child-mode-checking', CHECKING_SAID);
    await tick(60_000);
    expect(screen.queryByText('the adult app')).toBeNull();
    expect(screen.getByTestId('child-help')).toBeTruthy();
  });

  it.each([
    ['refused', async () => new Response(JSON.stringify({ detail: 'down' }), { status: 503 })],
    ['not reached', async () => { throw new TypeError('Failed to fetch'); }],
    ['answered with what is not JSON', async () => new Response('<html>proxy error</html>', { status: 200 })],
  ])('failed (%s): first at once, and kept while it is asked again', async (_case, fetcher) => {
    vi.useFakeTimers();
    signedIn();
    let answer: () => Promise<Response> = fetcher as () => Promise<Response>;
    vi.stubGlobal('fetch', vi.fn(() => answer()));
    draw();
    await tick(500);
    helpFirst('child-mode-held', HELD_SAID);
    answer = () => new Promise<Response>(() => undefined);
    fireEvent.click(screen.getByTestId('child-mode-held-again'));
    await tick(0);
    helpFirst('child-mode-checking', CHECKING_SAID);
  });

  it('quick: never drawn, for an adult, whatever is said later', async () => {
    vi.useFakeTimers();
    signedIn();
    let seen = 0;
    const watch = new MutationObserver(() => { seen += document.querySelectorAll('[data-testid="child-help"]').length; });
    watch.observe(document.body, { childList: true, subtree: true });
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(ok => { window.setTimeout(() => ok(new Response(
      JSON.stringify({ username: 'g174-adult', review_account: { mode: 'adult', band: BAND, said: 'adult' } }), { status: 200 })), 900); })));
    draw();
    await tick(850);
    expect(screen.getByTestId('child-mode-checking').textContent).toBe(CHECKING_SAID);
    await tick(5000);
    expect(screen.queryByText('the adult app')).not.toBeNull();
    expect(screen.queryByTestId('child-help')).toBeNull();
    expect(seen).toBe(0);
    watch.disconnect();
  });
});

describe('W1958 the guardian\'s page', () => {
  it('shows the consent record and each feature\'s notice, switches it, and shows the headings with no claim', async () => {
    const page = { no_ranking: 'No ranking.', from_a_child: 'made-up: what a child writes', privacy: 'High privacy.',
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
    expect(screen.getByTestId('guardian-from-a-child').textContent).toBe('made-up: what a child writes');   // the Owner, 27 December 2026 (FU-3740)
    fireEvent.click(screen.getAllByTestId('guardian-switch')[0]);
    fireEvent.click(screen.getAllByTestId('guardian-switch')[1]);
    await waitFor(() => expect(calls.filter(c => c.method === 'POST').length).toBe(2));
    expect(calls.filter(c => c.method === 'POST').map(c => [c.url, c.body])).toEqual([
      ['/api/v1/child-mode/guardian/w1958-child/feature/recitation_scoring', { on: false }],
      ['/api/v1/child-mode/guardian/w1958-child/keep-recordings', { on: true }]]);
  });
});
