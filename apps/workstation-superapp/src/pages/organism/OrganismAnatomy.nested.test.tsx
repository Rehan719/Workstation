// W1256 - the organism's settings, nested ones included, shown readably on the Anatomy tab.
//
// On the live site the tab printed "domains.religion = [object Object]" (also science and education): each domain's
// setting holds settings of its own ({ enabled, priority }) and the page put it through String(). Its edit field
// started from that text, so Apply would have written "[object Object]" over every value inside it. This mounts the
// real page against the organism routes' answers (OrganismAnatomy.fixture.json, W998's capture) and, for the change,
// the reconfiguration route's own answers on a fresh store (OrganismAnatomy.nested.fixture.json, captured by
// w1256's capture_config.py): a nested setting is a nested list, its edit field holds the values it is stored as,
// a change is sent as those values, what is not in that form is said before anything is sent, and the history says
// a change of several values in words.
// Capture (W1769): OrganismAnatomy.nested.fixture.json - its capture script is not kept; how it was captured: W1256:
// the reconfiguration router's answers to a nested update and the history after it, on a fresh temporary data root
// (the fixture's _captured_by); the script was not kept.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OrganismAnatomy.fixture.json';
import changed from './OrganismAnatomy.nested.fixture.json';
import { OrganismAnatomy } from './OrganismAnatomy';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const UPDATE = '/api/v1/organism/config/update';
const HISTORY = '/api/v1/organism/config/history';

function serve(history: Reply = changed.history_after as Reply, config: object = captured.config) {
  const answers: Record<string, Reply> = {
    '/api/v1/organism/health-summary': ok(captured.health), '/api/v1/organism/lifecycle': ok(captured.life),
    '/api/v1/organism/systems': ok(captured.systems), '/api/v1/organism/nervous/signals?n=25': ok(captured.signals),
    '/api/v1/organism/self-healing/log': ok(captured.heal_log), '/api/v1/organism/genome': ok(captured.genome),
    '/api/v1/organism/config': ok(config),
    [UPDATE]: changed.update_nested as Reply, [HISTORY]: history,
  };
  const sent: { url: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { method?: string; body?: string }) => {
    if (init?.method === 'POST') sent.push({ url, body: JSON.parse(init.body ?? 'null') });
    const r = answers[url] ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return sent;
}

const nested = (name: string) => {
  const el = screen.getAllByTestId('config-nested').find(e => e.textContent?.startsWith(`${name}:`));
  if (!el) throw new Error(`no nested setting shown for ${name}`);
  return el;
};
const rowOf = (el: HTMLElement) => el.parentElement?.parentElement as HTMLElement;

describe('OrganismAnatomy, a setting of several values shown and changed readably', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('shows each domain\'s setting as a nested list of its values, never as "[object Object]"', async () => {
    serve();
    render(<OrganismAnatomy />);
    const domains = Object.keys(captured.config.config.domains);
    await waitFor(() => expect(screen.getAllByTestId('config-nested')).toHaveLength(domains.length));
    for (const d of domains) {
      const block = nested(`domains.${d}`);
      const items = Array.from(within(block).getByTestId('value-list').children).map(li => li.textContent);
      const want = Object.entries((captured.config.config.domains as Record<string, Record<string, unknown>>)[d])
        .map(([k, v]) => `${k}: ${String(v)}`);
      expect(items).toEqual(want);
    }
    expect(document.body.textContent).not.toContain('[object Object]');
    //  a plain setting is still one line
    expect(screen.getByText('gateway.max_tokens =', { exact: false }).textContent).toBe('gateway.max_tokens = 4096');
  });

  it('edits a setting of several values as the values it holds, and sends them as values', async () => {
    const sent = serve();
    render(<OrganismAnatomy />);
    await waitFor(() => expect(screen.getAllByTestId('config-nested').length).toBeGreaterThan(0));
    fireEvent.click(within(rowOf(nested('domains.religion'))).getByRole('button', { name: 'edit' }));
    const field = screen.getByLabelText('config value') as HTMLInputElement;
    expect(field.value).toBe(JSON.stringify(captured.config.config.domains.religion));
    expect(screen.getByTestId('config-edit-nested').textContent).toContain('holds several values');

    fireEvent.change(field, { target: { value: 'enabled: no' } });
    fireEvent.click(screen.getByRole('button', { name: /Apply/ }));
    await waitFor(() => expect(screen.getByTestId('config-edit-refused').textContent).toBe(
      'domains.religion was not changed: it holds several values, written as {"name": value, ...}, and what is in the '
      + 'box is not in that form. Correct it and press Apply again.'));
    expect(sent).toEqual([]);

    fireEvent.change(field, { target: { value: JSON.stringify({ enabled: false, priority: 'high' }) } });
    fireEvent.click(screen.getByRole('button', { name: /Apply/ }));
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0]).toEqual({ url: UPDATE, body: { section: 'domains', key: 'religion',
      value: { enabled: false, priority: 'high' }, reason: 'Owner edit from the Anatomy panel' } });
    await waitFor(() => expect(screen.getByText(/^applied: domains\.religion/).textContent).toBe(
      `applied: domains.religion → enabled: false; priority: high — ${changed.update_nested.body.note}`));
  });

  it('says a change of several values in the history in words', async () => {
    serve();
    render(<OrganismAnatomy />);
    await waitFor(() => expect(screen.getAllByTestId('config-nested').length).toBeGreaterThan(0));
    fireEvent.click(screen.getByRole('button', { name: 'Change history' }));
    await waitFor(() => expect(screen.getByText(/domains\.religion: /).textContent).toContain(
      'domains.religion: enabled: true; priority: high → enabled: false; priority: high'));
    expect(document.body.textContent).not.toContain('[object Object]');
  });

  //  G186 - a person who is no administrator is given no name, reason or value before, and one line that says so
  it('says a change with no name on it, and that who made it is an administrator\'s to read', async () => {
    const left = 'Who made each change, and the reason they gave, are shown to an administrator only.';
    serve(ok({ history: [{ change_id: 'c1', section: 'gateway', key: 'max_tokens', new_value: 4097, wired: true,
      applied_at: '2026-12-27T09:00:00Z' }], total: 1, capacity: 100, store_unreadable: null, left_out: left, note: 'capped' }));
    render(<OrganismAnatomy />);
    await waitFor(() => expect(screen.getAllByTestId('config-nested').length).toBeGreaterThan(0));
    fireEvent.click(screen.getByRole('button', { name: 'Change history' }));
    await waitFor(() => expect(screen.getByTestId('config-history-left-out').textContent).toBe(left));
    expect(screen.getByText(/gateway\.max_tokens: /).textContent).toBe('2026-12-27T09:00:00 · gateway.max_tokens: → 4097');
    expect(document.body.textContent).not.toMatch(/· by|undefined/);
  });

  //  G186 - the server says whether this reader may change a setting; no control that it would refuse is shown
  it('says who may change a setting, and shows edit and reset only to a reader who may', async () => {
    const rule = 'Only an administrator changes a setting.';
    for (const may of [false, true]) {
      serve(undefined, { ...captured.config, may_change: may, change_rule: rule });
      const page = render(<OrganismAnatomy />);
      await waitFor(() => expect(screen.getByTestId('config-change-rule').textContent).toBe(rule));
      expect(screen.queryAllByRole('button', { name: 'edit' }).length > 0).toBe(may);
      expect(screen.queryAllByRole('button', { name: 'Reset to defaults' })).toHaveLength(may ? 1 : 0);
      expect(screen.getAllByRole('button', { name: 'propose' }).length).toBeGreaterThan(0);      // anyone may propose
      page.unmount();
      vi.unstubAllGlobals();
    }
  });
});
