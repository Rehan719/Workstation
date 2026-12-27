// G162 (FU-3475) - THE SAFEGUARDING PAGE, rendered against made-up answers of its routes' own shape (what the routes answer is
// held by integration_tests/test_g162_safeguarding.py). Held here: no word of a concern before it is opened, and none left
// after it is closed or the sign-in changes; nobody named in the address, the tab, a heading or a message; "dealt with" sends
// the note and the typed words; the keyboard is put where the reader is; each notice only to whom the server says.
import axe from 'axe-core';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter, useNavigate } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { SafeguardingLeadNotice } from '../components/SafeguardingLeadNotice';
import WaitingPanel from '../components/WaitingPanel';
import { shownTo } from '../lib/roles';
import { IF_DANGER, Safeguarding } from './Safeguarding';

const Q = '/api/v1/child-mode/safeguarding';
const WORDS = 'made-up words a child wrote';
const CHILD = 'Madeup Child';
const row = (n: number, more: object = {}) => ({
  id: `sg-${n}`, number: n, at: `2026-12-2${n}T08:00:00Z`, waiting: true, read: 0, last_read: null, acts: [], ...more });
const LIST = {
  lead: true, order: 'What nobody has read comes first.', cannot: 'This platform does not call anyone.', type_this: 'dealt with',
  note_most: 2000, help: [{ place: 'England', said: 'Tell the council (https://www.gov.uk/report-child-abuse, read on 1 May).' }],
  messages: [row(1), row(2, { waiting: false, read: 2, last_read: '2026-12-23T08:00:00Z',
    acts: [{ act: 'dealt with', at: '2026-12-23T09:00:00Z', by: 'you' }] })],
};
const OPENED = { ...row(1), read: 1, text: WORDS, child: CHILD, child_account: 'made-up-child', page: '/p',
  openings: [{ at: '2026-12-24T08:00:00Z', by: 'you' }] };

function serve(over: Record<string, { status: number; body: unknown }> = {}) {
  const sent: { url: string; body: any }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === 'POST') sent.push({ url, body: init.body ? JSON.parse(String(init.body)) : null });
    const a = over[url] ?? (url === Q ? { status: 200, body: LIST } : url === `${Q}/sg-1/open` ? { status: 200, body: OPENED }
      : url === `${Q}/sg-1/dealt-with` ? { status: 200, body: { ...row(1), waiting: false, read: 1,
        acts: [{ act: 'dealt with', at: '2026-12-24T09:00:00Z', by: 'you' }] } } : { status: 404, body: { detail: 'not served' } });
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}
const drawn = async () => { const r = render(<Safeguarding />); await screen.findByTestId('safeguarding-waiting'); return r; };
const nobodyNamed = (root: Element) => {
  const outside = `${window.location.href} ${document.title} ${[...root.querySelectorAll('h1,h2,h3,[role=status],[role=alert],button')]
    .map(e => e.textContent).join(' ')}`;
  expect(outside).not.toContain(CHILD); expect(outside).not.toContain(WORDS); expect(outside).not.toContain('made-up-child');
};
const accessible = async (where: Element) => {
  const r = await axe.run(where, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
    rules: { 'color-contrast': { enabled: false } }, resultTypes: ['violations'] });
  expect(r.violations.flatMap(v => v.nodes.map(n => `${v.id}: ${n.target.join(' ')}`))).toEqual([]);
};

describe('the safeguarding page', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('lists what waits with no word of it, says what the platform cannot do and where help is, and reads one on asking', async () => {
    const sent = serve();
    const { container } = await drawn();
    expect(container.textContent).not.toContain(WORDS);
    expect(container.textContent).not.toContain(CHILD);
    expect(sent).toEqual([]);                                    // drawing the page opens nothing
    expect(screen.getByTestId('safeguarding-cannot').textContent).toBe(LIST.cannot);
    expect(within(screen.getByTestId('safeguarding-help')).getByRole('link').getAttribute('href')).toBe('https://www.gov.uk/report-child-abuse');
    expect(screen.getByRole('heading', { name: 'Concern 1: not read yet' })).toBeTruthy();
    await accessible(container);
    fireEvent.click(screen.getByRole('button', { name: 'Read concern 1' }));
    await waitFor(() => expect(screen.getByTestId('concern-words').textContent).toBe(WORDS));
    expect(sent).toEqual([{ url: `${Q}/sg-1/open`, body: null }]);
    expect(document.activeElement?.textContent).toBe('Concern 1: waiting');
    nobodyNamed(container);
    await accessible(container);
    //  closed: the words are gone, and the keyboard is back where it was
    fireEvent.click(screen.getByTestId('concern-back'));
    await waitFor(() => expect(document.activeElement?.textContent).toBe('Read concern 1'));
    expect(container.textContent).not.toContain(WORDS);
  });

  it('G168 review: with nothing waiting says so in words, and keeps what was dealt with', async () => {
    //  a made-up answer, as every one in this file
    serve({ [Q]: { status: 200, body: { ...LIST, messages: [LIST.messages[1]] } } });
    render(<Safeguarding />);
    await waitFor(() => expect(screen.getByTestId('safeguarding-none').textContent).toBe('No concern is waiting.'));
    expect(screen.queryByTestId('safeguarding-waiting')).toBeNull();
    expect(within(screen.getByTestId('safeguarding-page')).getByRole('heading', { name: 'Dealt with: 1' })).toBeTruthy();
    await waitFor(() => expect(within(screen.getByTestId('safeguarding-done')).getByRole('heading', { name: 'Concern 2' })).toBeTruthy());
  });

  it('sends the note and the typed words, says it was marked, and shows a refusal in the server\'s words', async () => {
    const sent = serve();
    const { container } = await drawn();
    fireEvent.click(screen.getByRole('button', { name: 'Read concern 1' }));
    const note = await screen.findByLabelText('What was done, and who was told');
    expect(note.getAttribute('spellcheck')).toBe('false');
    fireEvent.change(note, { target: { value: `made-up note on ${CHILD}` } });
    fireEvent.change(screen.getByLabelText(/^Type the words/), { target: { value: 'dealt with' } });
    fireEvent.submit(screen.getByTestId('concern-act'));
    await waitFor(() => expect(screen.getByTestId('safeguarding-status').textContent).toBe('Concern 1 is now marked dealt with.'));
    expect(sent[1]).toEqual({ url: `${Q}/sg-1/dealt-with`, body: { note: `made-up note on ${CHILD}`, typed: 'dealt with' } });
    expect(screen.getByTestId('concern-acts').textContent).toContain(`made-up note on ${CHILD}`);
    expect(screen.getByLabelText('Why it is opened again')).toBeTruthy();
    nobodyNamed(container);
  });

  it('keeps what was typed when the act is refused', async () => {
    serve({ [`${Q}/sg-1/dealt-with`]: { status: 422, body: { detail: 'Type the words.' } } });
    await drawn();
    fireEvent.click(screen.getByRole('button', { name: 'Read concern 1' }));
    fireEvent.change(await screen.findByTestId('concern-note'), { target: { value: 'made-up note' } });
    fireEvent.submit(screen.getByTestId('concern-act'));
    await waitFor(() => expect(screen.getByTestId('concern-failed').textContent).toBe('Type the words.'));
    expect((screen.getByTestId('concern-note') as HTMLTextAreaElement).value).toBe('made-up note');
  });

  it('leaves nothing of a concern on screen when the sign-in changes', async () => {
    serve();
    const { container } = await drawn();
    fireEvent.click(screen.getByRole('button', { name: 'Read concern 1' }));
    await screen.findByTestId('concern-words');
    act(() => { window.dispatchEvent(new Event('ws:identity')); });
    expect(container.textContent).not.toContain(WORDS);
    await screen.findByTestId('safeguarding-waiting');
  });

  it('leaves nothing of a concern in a page the browser keeps for its Back button', async () => {
    serve();
    const { container } = await drawn();
    fireEvent.click(screen.getByRole('button', { name: 'Read concern 1' }));
    await screen.findByTestId('concern-words');
    window.dispatchEvent(new Event('pagehide'));
    expect(container.textContent).not.toContain(WORDS);
    expect(container.textContent).not.toContain(CHILD);
  });

  it('says first that a concern could not be read, and still lists the others', async () => {
    serve({ [Q]: { status: 200, body: { ...LIST, unread: 1, unread_said: 'One concern could not be read.' } } });
    await drawn();
    expect(screen.getByTestId('safeguarding-unread').textContent).toBe('One concern could not be read.');
    expect(screen.getByRole('button', { name: 'Read concern 1' })).toBeTruthy();
  });

  it('says that one waits and how to name a lead, and offers nothing to read, when none is known', async () => {
    serve({ [Q]: { status: 200, body: { lead: false, messages: [], waits: 'One waits.', cannot: LIST.cannot, help: LIST.help,
      name_a_lead: ['Name one like this.'] } } });
    const { container } = render(<Safeguarding />);
    await waitFor(() => expect(screen.getByTestId('safeguarding-waits').textContent).toBe('One waits.'));
    expect(screen.getByTestId('safeguarding-name-a-lead').textContent).toContain('Name one like this.');
    expect(screen.queryByTestId('concern-open')).toBeNull();
    expect(screen.queryByTestId('concern-act')).toBeNull();
    await accessible(container);
  });

  it('says the refusal, and what to do about a child in danger, when the list is refused or a concern cannot be opened', async () => {
    serve({ [Q]: { status: 403, body: { detail: 'Only the lead reads this.' } } });
    const first = render(<Safeguarding />);
    await waitFor(() => expect(screen.getByTestId('safeguarding-failed').textContent).toBe(`Only the lead reads this.${IF_DANGER}`));
    first.unmount();
    serve({ [`${Q}/sg-1/open`]: { status: 503, body: { detail: 'It could not be written down.' } } });
    await drawn();
    fireEvent.click(screen.getByRole('button', { name: 'Read concern 1' }));
    await waitFor(() => expect(screen.getByTestId('safeguarding-not-opened').textContent)
      .toBe('Concern 1 was not opened. It could not be written down.'));
  });
});

describe('who is told about safeguarding, and where', () => {
  afterEach(() => { vi.unstubAllGlobals(); });
  const notice = (identity: any) => render(<MemoryRouter><SafeguardingLeadNotice identity={identity} /></MemoryRouter>).container;

  it('tells an administrator above every page that no lead is known, and nobody else anything', () => {
    const said = 'No safeguarding lead is known.';
    const told = notice({ mode: 'authenticated', role: 'admin', safeguarding: { lead: false, said } });
    expect(told.textContent).toContain(said);
    expect(told.querySelector('a')?.getAttribute('href')).toBe('/safeguarding');
    for (const who of [null, { mode: 'auth-off' }, { mode: 'authenticated', role: 'admin' }, { mode: 'authenticated', role: 'user' },
      { mode: 'authenticated', role: 'admin', safeguarding: { lead: true } }]) expect(notice(who).textContent).toBe('');
  });

  it('tells the lead above every page that one waits, and asks again at another page and after an act', async () => {
    const who = (said?: string) => ({ user: { username: 'made-up', role: 'admin' }, safeguarding: { lead: true, ...(said ? { said } : {}) } });
    const f = vi.fn(async () => ({ ok: true, status: 200, json: async () => who('One waits.') }) as unknown as Response);
    vi.stubGlobal('fetch', f);
    const lead = { mode: 'authenticated', role: 'admin', safeguarding: { lead: true } } as any;
    const Go = () => { const nav = useNavigate(); return <button onClick={() => nav('/elsewhere')}>go</button>; };
    const { container } = render(<MemoryRouter><SafeguardingLeadNotice identity={lead} /><Go /></MemoryRouter>);
    expect(screen.queryByTestId('safeguarding-lead-notice')).toBeNull();
    expect(f).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('go'));
    await waitFor(() => expect(screen.getByTestId('safeguarding-lead-notice').textContent).toContain('One waits.'));
    f.mockImplementation(async () => ({ ok: true, status: 200, json: async () => who() }) as unknown as Response);
    act(() => { window.dispatchEvent(new Event('ws:safeguarding')); });
    await waitFor(() => expect(container.querySelector('aside')).toBeNull());
  });

  it('asks nothing again for anybody else', () => {
    const f = vi.fn();
    vi.stubGlobal('fetch', f);
    notice({ mode: 'authenticated', role: 'user' });
    act(() => { window.dispatchEvent(new Event('ws:safeguarding')); });
    expect(f).not.toHaveBeenCalled();
  });

  it('offers the page to the lead, or to an administrator while no lead is known', () => {
    const adm = { mode: 'authenticated', role: 'admin' } as const;
    expect(shownTo({ ...adm, safeguarding: { lead: true } }, 'safeguarding')).toBe(true);
    expect(shownTo({ ...adm, safeguarding: { lead: false, said: 'x' } }, 'safeguarding')).toBe(true);
    expect(shownTo({ mode: 'auth-off' }, 'safeguarding')).toBe(true);
    expect(shownTo(adm, 'safeguarding')).toBe(false);
    expect(shownTo({ mode: 'authenticated', role: 'user' }, 'safeguarding')).toBe(false);
  });

  it('links the waiting list to the page, with no id and no name in the address', async () => {
    serve({ '/api/v1/waiting': { status: 200, body: { items: [{ source: 'safeguarding', kind: 'safeguarding', waiting_id: 'safeguarding-1',
      what: 'a safeguarding concern to read now', on: 'the safeguarding queue', where: 'the Safeguarding page', said: 'waiting 2 days',
      urgent: true, page: '/safeguarding' }], reads: [], not_read_yet: [], unread: [], safeguarding_said: 'No lead.' } } });
    render(<WaitingPanel />);
    const links = await screen.findAllByTestId('waiting-safeguarding-link');
    expect(links.map(a => a.getAttribute('href'))).toEqual(['/safeguarding', '/safeguarding']);
  });
});
