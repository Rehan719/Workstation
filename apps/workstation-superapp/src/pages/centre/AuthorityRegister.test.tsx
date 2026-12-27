// G180 (FU-3498; P16.25) - the authority register's part of the Command Centre, driven against a made-up server that keeps
// a register by the routes' own rules (one state at a time; a cutover and a return only by the id both agreed, once), in
// both themes and at 375 px and 320 px. Keyboard only: every control is a native one in the tab order, a form goes by its
// own submit and a button by its own press. The layout at those widths is measured in a real browser by
// integration_tests/test_g180_both_sides.py, where one is installed.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Centre } from './Centre';

const fence = (s: string) => ({ untrusted: JSON.stringify(s) });
const MID = '0b3f1c2e-1111-4a2b-9c3d-000000000180';
const FN = 'issue "invoices"';
const STATES = ['shadow', 'staged', 'verified', 'parallel', 'authorised', 'transferred', 'stabilised', 'accepted'];
const BASE = `/api/v1/migrations/${MID}`;
type Body = { object_type?: string; system_of_record?: string; function?: string; object_types?: string[]; to?: string; approval_id?: string };

/** The made-up server: its register, every act it was sent, and a gate a test may hold an answer behind. */
function server() {
  const reg = { objects: [] as { object_type: string; system_of_record: string; fence: number }[],
    functions: [] as { function: string; state: string; object_types: string[] }[], used: [] as string[] };
  const sent: { act: string; body: Body }[] = [];
  const gate: { wait: Promise<void> | null } = { wait: null };
  const refuse = (status: number, detail: string): [number, object] => [status, { detail }];
  const doAct = (name: string, b: Body): [number, object] => {
    if (name === 'register') {
      if (reg.objects.some(o => o.object_type === b.object_type)) return refuse(409, 'made-up: in the register already');
      reg.objects.push({ object_type: b.object_type || '', system_of_record: b.system_of_record || '', fence: 1 });
      return [200, {}];
    }
    if (name === 'plan') { reg.functions.push({ function: b.function || '', state: 'shadow', object_types: b.object_types || [] }); return [200, {}]; }
    const f = reg.functions.find(x => x.function === b.function);
    if (!f) return refuse(404, 'made-up: no such function');
    const need = name === 'revert' ? 'cca-back' : b.to === 'authorised' ? 'cca-forward' : null;
    if (name === 'advance' && STATES[STATES.indexOf(f.state) + 1] !== b.to) return refuse(422, 'made-up: one state at a time');
    if (need && (b.approval_id !== need || reg.used.includes(need))) return refuse(403, 'made-up: both must agree: this approval does not hold');
    if (need) reg.used.push(need);
    f.state = name === 'revert' ? 'parallel' : b.to || '';
    return [200, {}];
  };
  const status = () => ({ mandate_id: MID, entry: { kind: 'existing', word: 'established business' }, mandate: { state: 'current', versions: [], entity: null },
    restricted: null, steps: [], levels: [], approvals_waiting: [], sources: { items: [], zones: {}, basis: '' },
    ledger: { by_disposition: {}, ledgers: 0, basis: '' }, exceptions: { crosswalk: [], staging: 0, basis: '' },
    authority: { objects: reg.objects.map(o => ({ ...o, object_type: fence(o.object_type) })), cutovers: [], basis: 'made-up authority basis',
      ...(reg.objects.length ? {} : { empty: 'made-up: nothing is registered yet' }),
      functions: reg.functions.map(f => ({ function: fence(f.function), state: f.state, object_types: f.object_types.map(fence) })) },
    equivalence: { rows: [], basis: '' }, unread: [], sentence: 'made-up', operator_sentence: 'made-up' });
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    let out: [number, object] = [404, { detail: 'made-up: no such route' }];
    if (url === '/api/v1/migrations/centre') out = [200, { mandates: [{ mandate_id: MID, entry: { kind: 'existing', word: 'x' }, state: 'current', versions: 1 }], entries: [], sentence: '', operator_sentence: '' }];
    else if (url === `${BASE}/centre`) out = [200, status()];
    else if (url === `${BASE}/approvals`) out = [200, { request: { cca_id: 'cca-asked' } }];
    else if (url.startsWith(`${BASE}/authority/`)) {
      const b = JSON.parse(String(init && init.body)) as Body;
      sent.push({ act: url.split('/').pop() || '', body: b });
      if (gate.wait) await gate.wait;
      out = doAct(url.split('/').pop() || '', b);
    }
    return { ok: out[0] < 400, status: out[0], statusText: '', json: async () => out[1] } as unknown as Response;
  }));
  return { reg, sent, gate };
}

const type = (el: Element, value: string) => fireEvent.change(el, { target: { value } });
const said = () => screen.getByTestId('centre-authority-said');
/** A press as the keyboard makes it: the control takes the focus from the tab order, then acts by its own default. */
function press(el: HTMLElement) {
  expect(['BUTTON', 'INPUT', 'SELECT']).toContain(el.tagName);
  expect(el.tabIndex).toBe(0);
  el.focus();
  expect(document.activeElement).toBe(el);
  fireEvent.click(el, { detail: 0 });
}

const width = window.innerWidth;
afterEach(() => { vi.unstubAllGlobals(); delete document.documentElement.dataset.appearance; window.innerWidth = width; });

describe('the authority register, carried out on the page (G180, FU-3498)', () => {
  for (const theme of ['light', 'dark']) for (const w of [375, 320]) {
    it(`registers, plans, moves on and returns, each once, by the approval's id where one is needed (${theme}, ${w} px, keyboard)`, async () => {
      document.documentElement.dataset.appearance = theme;
      window.innerWidth = w;
      const { reg, sent } = server();
      render(<MemoryRouter initialEntries={['/centre?tab=migration']}><Centre /></MemoryRouter>);
      press(await screen.findByText(MID));
      const reform = await screen.findByTestId('centre-register');
      expect(screen.getByTestId('centre-authority').textContent).toContain('made-up: nothing is registered yet');
      expect(screen.queryByTestId('centre-plan')).toBeNull();                      // no function over nothing
      //  register: the same press twice sends once
      type(reform.querySelector('input') as Element, 'invoice');
      const go = reform.querySelector('button') as HTMLButtonElement;
      press(go); press(go);
      await waitFor(() => expect(said().textContent).toBe('Registered.'));
      await waitFor(() => expect(document.activeElement).toBe(said()));           // the place is kept, at the server's words
      expect(screen.getByTestId('centre-objects').textContent).toContain('"invoice": held by source, fence 1');
      press(go);
      await waitFor(() => expect(said().textContent).toContain('made-up: in the register already'));
      await waitFor(() => expect(document.activeElement).toBe(said()));
      //  plan
      const plan = screen.getByTestId('centre-plan');
      const make = plan.querySelector('button') as HTMLButtonElement;
      type(plan.querySelector('input') as Element, FN);
      expect(make.disabled).toBe(true);
      press(plan.querySelector('input[type="checkbox"]') as HTMLElement);
      press(make);
      await waitFor(() => expect(screen.getByTestId(`centre-function-${FN}`).textContent).toContain(': shadow'));
      //  on, one state at a time; a double press moves it one state
      for (const to of ['staged', 'verified', 'parallel']) {
        const b = screen.getByTestId(`centre-advance-${FN}`);
        expect(b.textContent).toBe(`Move it on to ${to}`);
        press(b); fireEvent.click(b);
        await waitFor(() => expect(screen.getByTestId(`centre-function-${FN}`).textContent).toContain(`: ${to} `));
        await waitFor(() => expect(document.activeElement).toBe(said()));
        expect(reg.functions[0].state).toBe(to);
      }
      //  the cutover: no id, no press; a wrong id refused in the server's words; the right one, once
      const cut = () => screen.getByTestId(`centre-advance-${FN}`) as HTMLButtonElement;
      expect(cut().disabled).toBe(true);
      expect(screen.queryByTestId(`centre-revert-${FN}`)).toBeNull();
      press(screen.getByTestId(`centre-ask-forward-${FN}`));
      await waitFor(() => expect(screen.getByTestId(`centre-ask-said-forward-${FN}`).textContent).toContain('the request cca-asked waits'));
      type(screen.getByTestId(`centre-approval-${FN}`), 'cca-other');
      press(cut());
      await waitFor(() => expect(said().textContent).toContain('made-up: both must agree: this approval does not hold'));
      await waitFor(() => expect(document.activeElement).toBe(said()));
      expect(reg.functions[0].state).toBe('parallel');
      type(screen.getByTestId(`centre-approval-${FN}`), 'cca-forward');
      press(cut());
      await waitFor(() => expect(cut().textContent).toBe('Move it on to transferred'));
      expect(screen.getByTestId(`centre-function-${FN}`).textContent).toContain('gives Workstation authority');
      await waitFor(() => expect(document.activeElement).toBe(said()));
      press(cut());
      //  the return: by its own approval's id
      const back = await screen.findByTestId(`centre-revert-${FN}`) as HTMLButtonElement;
      await waitFor(() => expect(document.activeElement).toBe(said()));
      expect(back.disabled).toBe(true);
      type(screen.getByTestId(`centre-approval-${FN}`), 'cca-back');
      press(back); press(back);
      await waitFor(() => expect(screen.getByTestId(`centre-function-${FN}`).textContent).toContain(': parallel '));
      expect(sent.map(x => [x.act, x.body.to ?? null, x.body.approval_id ?? null])).toEqual([['register', null, null], ['register', null, null],
        ['plan', null, null], ['advance', 'staged', null], ['advance', 'verified', null], ['advance', 'parallel', null],
        ['advance', 'authorised', 'cca-other'], ['advance', 'authorised', 'cca-forward'], ['advance', 'transferred', null],
        ['revert', null, 'cca-back']]);
      //  nothing in this part is taken out of the tab order but the line the server's words are said on
      expect(Array.from(screen.getByTestId('centre-authority').querySelectorAll('[tabindex]'))).toEqual([said()]);
    });
  }

  //  G180 review 2: at the join with G164's review, a function both let go forward and one of them no longer stands had no way on here
  it('authorised, and one of the two gone since: both can be asked again here, and the new approval goes with the transfer', async () => {
    const { reg, sent } = server();
    reg.objects.push({ object_type: 'invoice', system_of_record: 'source', fence: 1 });
    reg.functions.push({ function: FN, state: 'authorised', object_types: ['invoice'] });
    render(<MemoryRouter initialEntries={['/centre?tab=migration']}><Centre /></MemoryRouter>);
    fireEvent.click(await screen.findByText(MID));
    expect(await screen.findByTestId(`centre-ask-forward-${FN}`)).toBeTruthy();
    expect(screen.getByTestId(`centre-function-${FN}`).textContent).toContain('only if one of the two who agreed no longer stands');
    type(screen.getByTestId(`centre-approval-${FN}`), 'cca-anew');
    fireEvent.click(screen.getByTestId(`centre-advance-${FN}`));
    await waitFor(() => expect(said().textContent).toBe('Moved on: it is transferred now.'));
    expect(sent.map(x => x.body)).toEqual([{ function: FN, to: 'transferred', approval_id: 'cca-anew' }]);
  });

  it('one act at a time: while one is on its way, no other act of the register is sent', async () => {
    const { reg, sent, gate } = server();
    reg.objects.push({ object_type: 'invoice', system_of_record: 'source', fence: 1 });
    for (const f of ['one', 'two']) reg.functions.push({ function: f, state: 'shadow', object_types: ['invoice'] });
    render(<MemoryRouter initialEntries={['/centre?tab=migration']}><Centre /></MemoryRouter>);
    fireEvent.click(await screen.findByText(MID));
    let let_go: () => void = () => undefined;
    gate.wait = new Promise<void>(r => { let_go = r; });
    fireEvent.click(await screen.findByTestId('centre-advance-one'));
    fireEvent.click(screen.getByTestId('centre-advance-one'));
    fireEvent.click(screen.getByTestId('centre-advance-two'));
    expect(said().textContent).toBe('Sending.');
    await act(async () => { let_go(); });
    await waitFor(() => expect(said().textContent).toBe('Moved on: it is staged now.'));
    expect(sent).toHaveLength(1);
    expect(reg.functions.map(f => f.state)).toEqual(['staged', 'shadow']);
  });
});
