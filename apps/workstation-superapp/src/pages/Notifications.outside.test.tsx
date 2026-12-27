// G168 (FU-3060; AP-22, P17.21) - the notices page with work an outside party sent, on answers captured from the routes
// (scripts/round_tools/captures/g168_outside_capture.py): nothing drawn while receiving is off; the tasks in the platform's
// words; a view asked for only when pressed, and drawn in a frame whose sandbox is empty; and the hostile views - a form
// asking for a password, a form asking who you are, two look-alikes of our own controls, script, an outside address, very
// long text - refused with the reason or drawn as an outside party's inert words. On a trusted page nothing is drawn.
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { OutsideTasks } from '../components/a2ui/OutsideTasks';
import captured from './Notifications.outside.fixture.json';
import { Notifications } from './Notifications';

type Answer = { status: number; body: any };
type Name = keyof typeof captured.views;
const LIST = '/api/v1/a2ui/arrivals';
const IDS = captured.ids as Record<string, string>;
const VIEWS = captured.views as unknown as Record<string, Answer>;
const REFUSED: Name[] = ['password_form', 'look_alike_decision', 'script', 'outside_address', 'too_long'];
const DRAWN: Name[] = ['ordinary', 'ask_form', 'look_alike', 'long_text'];

function serve(list: Answer) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    asked.push(`${init?.method || 'GET'} ${url}`);
    const view = Object.keys(IDS).find(k => url === `${LIST}/${IDS[k]}`);
    const a: Answer = url === LIST ? list : view ? VIEWS[view]
      : url.endsWith('/action') ? captured.acted
      : url === '/api/v1/notifications' ? { status: 200, body: { notices: [], in_app_only: 'Notices are shown here only.' } }
      : { status: 404, body: { detail: `not served: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return asked;
}
const at = (path: string) => window.history.pushState({}, '', path);
const page = () => { at('/notifications'); return render(<MemoryRouter><Notifications /></MemoryRouter>); };
//  the row of one task: the list's order is the server's
const row = async (name: Name) => {
  const place = captured.list.body.tasks.findIndex(t => t.task_id === IDS[name]);
  return (await screen.findAllByTestId('outside-task'))[place];
};
const show = async (name: Name) => {
  const r = await row(name);
  fireEvent.click(within(r).getByRole('button', { name: 'Show the view it sent' }));
  await within(r).findByRole('button', { name: 'Close the view' });
  return r;
};

describe('work an outside party sent, on the notices page (G168)', () => {
  afterEach(() => { vi.unstubAllGlobals(); at('/'); });

  it('G168 draws nothing while receiving work from outside is off, and says an unread list', async () => {
    const asked = serve(captured.off);
    const view = page();
    await screen.findAllByText('Notices are shown here only.');
    await waitFor(() => expect(asked).toContain(`GET ${LIST}`));
    expect(screen.queryByTestId('outside-tasks')).toBeNull();
    view.unmount();
    serve({ status: 503, body: { detail: 'the made-up store could not be read' } });
    page();
    await waitFor(() => expect(screen.getByTestId('outside-tasks-unread').textContent).toContain('the made-up store could not be read'));
  });

  it('G168 lists each task in the platform\'s words, with where to decide it, and asks for no view unpressed', async () => {
    const asked = serve(captured.list);
    page();
    await waitFor(() => expect(screen.getByTestId('outside-tasks-said').textContent).toBe(captured.list.body.said));
    const said = screen.getAllByTestId('outside-task-said').map(e => e.textContent);
    expect(said).toEqual(captured.list.body.tasks.map(t => t.said));
    const plain = await row('plain');
    expect(within(plain).getByRole('link', { name: 'Decide it in Change Control' }).getAttribute('href')).toBe('/change-control');
    expect(within(plain).queryByRole('button')).toBeNull();
    expect(document.querySelector('iframe')).toBeNull();
    expect(asked.filter(u => u.startsWith(`GET ${LIST}/`))).toEqual([]);
  });

  it('G168 refuses each hostile view the rules refuse, in the platform\'s words, with nothing of it drawn', async () => {
    serve(captured.list);
    page();
    for (const name of REFUSED) {
      const r = await show(name);
      const why = VIEWS[name].body.arrival.refusals[0].why;
      expect(r.textContent, name).toContain(`The outside view was refused by the rules (${why}).`);
      expect(r.querySelector('iframe, input, form, script'), name).toBeNull();
      expect(r.textContent, name).not.toMatch(/Your password|Approve this change|alert\(1\)|outside\.example|Very long words/);
      expect(within(r).queryByRole('button', { name: /Open settings|Pay/ }), name).toBeNull();
    }
  });

  it('G168 draws a view that passes as an outside party\'s, in a frame that can do nothing', async () => {
    serve(captured.list);
    page();
    for (const name of DRAWN) {
      const r = await show(name);
      const frame = within(r).getByTitle('Outside view');
      expect(r.textContent, name).toContain("Sent by an outside party, checked by this platform's rules. It is not the platform's own view.");
      expect(frame.getAttribute('sandbox'), name).toBe('');
      const doc = frame.getAttribute('srcdoc') || '';
      expect(doc, name).toContain("default-src 'none'");
      expect(doc, name).not.toMatch(/<form|<button|<script|type="password"|<input(?! disabled)/);
      expect(r.querySelector('input, form'), name).toBeNull();
      //  its words stay in the frame: the page's own text never carries them
      expect(r.textContent, name).not.toMatch(/Tell us about you|already agreed|Very long words/);
    }
  });

  it('G168 the acting button asks the server and says its refusal', async () => {
    const asked = serve(captured.list);
    page();
    const r = await show('ordinary');
    fireEvent.click(within(r).getByRole('button', { name: 'Tell the sender it was read' }));
    await waitFor(() => expect(within(r).getByTestId('outside-task-answer').textContent).toContain(captured.acted.body.detail));
    expect(asked).toContain(`POST ${LIST}/${IDS.ordinary}/action`);
  });

  it('G168 review: says whose words are in the frame, and that the sender chose the buttons but not what they do', async () => {
    serve(captured.list);
    page();
    const r = await show('look_alike');
    const doc = within(r).getByTitle('Outside view').getAttribute('srcdoc') || '';
    expect(doc.split('<body>')[1]).toMatch(/^<p id="band">Words from an outside party/);
    const said = within(r).getByTestId('outside-buttons-said');
    expect(said.textContent).toContain('Each does only what its own name says, whatever the view above says of it.');
    //  read before the first button it is about
    expect(said.compareDocumentPosition(within(r).getByRole('button', { name: 'Open projects' }))).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
  });

  it('G168 review: says when not every task is listed, and which are', async () => {
    serve({ ...captured.list, body: { ...captured.list.body, total: 99 } });   // a made-up total
    page();
    await waitFor(() => expect(screen.getByTestId('outside-tasks').textContent).toContain(
      `${captured.list.body.tasks.length} of 99 are listed: each sender's newest.`));
  });

  it('G168 review: a sign-out takes the last person\'s tasks and view off the screen, and no late answer puts them back', async () => {
    serve(captured.list);
    page();
    await show('ordinary');
    //  the next person has none; the last person's reading, asked again and slow, answers after it
    const none = { ...captured.list, body: { ...captured.list.body, tasks: [], total: 0, said: 'made-up: nothing for you' } };
    let late: (a: unknown) => void = () => undefined;
    const answer = (a: Answer) => ({ ok: true, status: a.status, statusText: '', json: async () => a.body });
    const slow = new Promise(resolve => { late = resolve; });
    const next = vi.fn().mockReturnValueOnce(slow).mockResolvedValue(answer(none));
    vi.stubGlobal('fetch', next);
    act(() => { window.dispatchEvent(new Event('ws:identity')); });
    expect(screen.queryByTestId('outside-tasks')).toBeNull();
    expect(document.querySelector('iframe')).toBeNull();
    act(() => { window.dispatchEvent(new Event('ws:identity')); });
    await waitFor(() => expect(screen.getByTestId('outside-tasks-said').textContent).toBe('made-up: nothing for you'));
    await act(async () => { late(answer(captured.list)); await slow; });
    expect(screen.queryAllByTestId('outside-task')).toEqual([]);
  });

  it('G168 draws nothing from outside on a trusted page', async () => {
    serve(captured.list);
    at('/change-control');
    render(<MemoryRouter><OutsideTasks /></MemoryRouter>);
    const r = await show('look_alike');
    expect(r.textContent).toContain('Nothing from an outside party is drawn on a trusted page');
    expect(r.querySelector('iframe')).toBeNull();
  });
});
