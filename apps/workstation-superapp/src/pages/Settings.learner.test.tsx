// W1776 (merged round M29: W1775, W1776; P5.17) — high contrast and a practice reminder, in Settings, held by
// hold H27. The theme's every text pair is computed against the stated ratio and matched to the stylesheet that draws
// it; the toggle is saved in the preferences; the reminder is off by default, asks for notifications only at its own
// click, is shown by the browser at the chosen time and day only, and sends nothing. Settings is rendered with the
// hold's answer stood in, every other read refused (its own tests drive those).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { HIGH_CONTRAST, HIGH_CONTRAST_CLASS, STATED_RATIO, TEXT_PAIRS, applyHighContrast, contrastRatio } from '../lib/highContrast';
import { REMINDER_TITLE, reminderOf, startReminders } from '../lib/reminders';
import { getPrefs } from '../lib/userPrefs';
import { Settings } from './Settings';
import { MemoryRouter } from 'react-router-dom';
import { Accounts } from './Accounts';
import { QEPReligionHub } from './domains/QEPReligionHub';

//  review 2: the religion hub's heavy children are stood in, as its own test does (their pages are not sampled here)
vi.mock('../components/QEPStudio', () => ({ QEPStudio: () => <p className="text-slate-500">studio stand-in</p> }));
vi.mock('../components/qep/QEPIntelligence', () => ({ default: () => <p>intelligence stand-in</p> }));
vi.mock('../components/QepDonorStatement', () => ({ default: () => <p>donor statement stand-in</p> }));
vi.mock('../components/qep/ScholarReviewPanel', () => ({ default: () => <p>scholar review stand-in</p> }));

//  the stylesheet as stored (a ?raw import of a .css file is emptied by the runner's own css handling)
const css = readFileSync(join(__dirname, '..', 'index.css'), 'utf-8');
const OPEN = { hold: 'H27', open: true, said: 'Review access: not released to the public', reminder_said: 'the reminder sentence of this test' };

function serve(hold: unknown | null) {
  const calls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push(`${(init?.method ?? 'GET').toUpperCase()} ${url}`);
    const open = url === '/api/v1/qep/device-features' && hold !== null;
    return { ok: open, status: open ? 200 : 404, statusText: '', json: async () => (open ? hold : { detail: `not served here: ${url}` }) } as unknown as Response;
  }));
  return calls;
}
function standInNotification(permission: NotificationPermission) {
  const shown: { title: string; body?: string }[] = [];
  const N = vi.fn(function (this: unknown, title: string, opts?: NotificationOptions) { shown.push({ title, body: opts?.body }); }) as unknown as {
    permission: NotificationPermission; requestPermission: ReturnType<typeof vi.fn> };
  N.permission = permission;
  N.requestPermission = vi.fn(async () => { N.permission = 'granted'; return 'granted' as NotificationPermission; });
  vi.stubGlobal('Notification', N);
  return { N, shown };
}

afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); applyHighContrast(false); });

describe('W1776 L3: the high-contrast theme', () => {
  it('meets the stated ratio on every text pair, and the stylesheet draws only from those pairs', () => {
    expect(STATED_RATIO).toBeGreaterThanOrEqual(7);
    for (const [fg, bg] of TEXT_PAIRS) {
      expect(contrastRatio(HIGH_CONTRAST[fg], HIGH_CONTRAST[bg]), `${fg} on ${bg}`).toBeGreaterThanOrEqual(STATED_RATIO);
    }
    const rules = css.split('\n').filter(l => l.startsWith(`.${HIGH_CONTRAST_CLASS} `));
    expect(rules.length).toBeGreaterThan(5);
    const used = new Set(rules.flatMap(l => [...l.matchAll(/var\((--hc-[a-z-]+)\)/g)].map(m => m[1])));
    for (const v of used) expect(Object.keys(HIGH_CONTRAST), v).toContain(v);
    const texts = new Set(rules.flatMap(l => [...l.matchAll(/(?:^|[ ;{])color: var\((--hc-[a-z-]+)\)/g)].map(m => m[1])));
    const backs = new Set(rules.flatMap(l => [...l.matchAll(/background-color: var\((--hc-[a-z-]+)\)/g)].map(m => m[1])));
    for (const fg of texts) for (const bg of backs) expect(TEXT_PAIRS.some(([a, b]) => a === fg && b === bg), `${fg} on ${bg}`).toBe(true);
    //  review 1: no text keeps a colour the theme did not choose, and no text sits on a background it did not choose
    const firstText = rules.findIndex(l => l.includes('[class*="text-'));
    expect(rules[firstText]).toBe(`.${HIGH_CONTRAST_CLASS} [class*="text-"] { color: var(--hc-text-dim) !important; }`);
    expect(rules).toContain(`.${HIGH_CONTRAST_CLASS} [class*="bg-"]:not(:empty) { background-color: var(--hc-surface) !important; background-image: none !important; }`);
  });

  it('is put on the root element and taken off again', () => {
    applyHighContrast(true);
    expect(document.documentElement.classList.contains(HIGH_CONTRAST_CLASS)).toBe(true);
    expect(document.documentElement.style.getPropertyValue('--hc-bg')).toBe(HIGH_CONTRAST['--hc-bg']);
    applyHighContrast(false);
    expect(document.documentElement.classList.contains(HIGH_CONTRAST_CLASS)).toBe(false);
  });

  it('is offered only where the hold opens, and the toggle is saved in the preferences', async () => {
    serve(null);
    const first = render(<Settings />);
    await waitFor(() => expect(screen.getByRole('button', { name: 'Save preferences' })).toBeTruthy());
    await new Promise(r => setTimeout(r, 20));
    expect(screen.queryByTestId('learner-device-settings')).toBeNull();
    first.unmount();
    serve(OPEN);
    render(<Settings />);
    await waitFor(() => expect(screen.getByTestId('learner-device-band').textContent).toBe(OPEN.said));
    fireEvent.click(screen.getByTestId('pref-high-contrast'));
    fireEvent.click(screen.getByRole('button', { name: 'Save preferences' }));
    await waitFor(() => expect(getPrefs().highContrast).toBe(true));
  });
});

//  review 2: the theme's colours as the stylesheet computes them, on the pages review 1 did not sample. A model of the
//  cascade for the theme's own rules (each !important: the most specific, then the last, wins; colour inherits; a
//  background is the nearest one drawn), over every element that holds text; anything the theme cannot reach (an inline
//  colour or background, a form field with no background class, a component class that sets its own colours, an
//  opacity class) is named as a failure, never passed
type HcRule = { sel: string; spec: number; order: number; color?: string; back?: string };
function hcRules(): HcRule[] {
  const out: HcRule[] = [];
  css.split('\n').filter(l => l.startsWith(`.${HIGH_CONTRAST_CLASS} `)).forEach((line, i) => {
    const [sels, body] = [line.slice(0, line.indexOf('{')), line.slice(line.indexOf('{'))];
    const color = /(?:[{;]\s*)color: var\((--hc-[a-z-]+)\)/.exec(body)?.[1];
    const back = /background-color: var\((--hc-[a-z-]+)\)/.exec(body)?.[1];
    for (const sel of sels.split(',').map(s => s.trim())) {
      const tail = sel.slice(`.${HIGH_CONTRAST_CLASS} `.length);
      const spec = (tail.match(/\[|\./g) ?? []).length * 10 + ((tail.match(/:/g) ?? []).length - (tail.match(/:not\(/g) ?? []).length) * 10
        + (/^[a-z]/.test(tail) ? 1 : 0) + 10;
      out.push({ sel, spec, order: i, color, back });
    }
  });
  return out;
}
const COMPONENT_CLASSES = [...css.matchAll(/^\s+\.([a-z0-9-]+) \{\s*\n\s*@apply ([^;]+);/gm)]
  .filter(m => /\b(?:text|bg|placeholder)-/.test(m[2])).map(m => m[1]);
function contrastFailures(scope: HTMLElement): string[] {
  const rules = hcRules();
  const win = (el: Element, k: 'color' | 'back') => rules.filter(r => r[k] && el.matches(r.sel))
    .sort((a, b) => (b.spec - a.spec) || (b.order - a.order))[0]?.[k];
  const colourOf = (el: Element | null): string => {
    if (!el || el === document.documentElement) return '--hc-text';
    return win(el, 'color') ?? colourOf(el.parentElement);
  };
  const failures: string[] = [];
  const said = (el: Element, why: string) => failures.push(`${why}: <${el.tagName.toLowerCase()} class="${el.getAttribute('class') ?? ''}">${(el.textContent ?? '').trim().slice(0, 40)}`);
  for (const el of Array.from(scope.querySelectorAll('*'))) {
    const field = /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName) && !/^(checkbox|radio|range|hidden)$/.test(el.getAttribute('type') ?? '');
    const text = field || Array.from(el.childNodes).some(n => n.nodeType === 3 && (n.textContent ?? '').trim());
    if (!text) continue;
    let back: string | undefined;
    for (let a: Element | null = el; a && !back; a = a.parentElement) {
      const cls = a.getAttribute('class') ?? '';
      if (/(?:^|\s)opacity-(?!100\b)\d+/.test(cls)) said(el, 'an opacity class the theme does not undo');
      if (COMPONENT_CLASSES.some(c => a!.classList.contains(c))) said(el, 'a component class that sets its own colours');
      back = win(a, 'back');
      if (!back && /background/.test((a as HTMLElement).style.cssText)) said(el, 'an inline background');
      if (!back && a === el && field) said(el, 'a form field on the browser\'s own background');
      if (!back && a === document.body) back = '--hc-bg';
    }
    if (!win(el, 'color') && /(?:^|;)\s*color/.test((el as HTMLElement).style.cssText)) said(el, 'an inline colour');
    const fg = colourOf(el);
    const ratio = contrastRatio(HIGH_CONTRAST[fg], HIGH_CONTRAST[back ?? '--hc-bg']);
    if (ratio < STATED_RATIO) said(el, `${fg} on ${back} is ${ratio.toFixed(2)}:1`);
  }
  return failures;
}

describe('W1776 L3 (review 2): the theme computed on Settings, the religion hub and Accounts', () => {
  const USERS = { users: [{ username: 'w1776-made-up-admin', role: 'admin', created_at: '2026-11-29T00:00:00Z', api_keys_count: 0,
    access_revoked: false, revoked_at: null, tester_role: null, synthetic: false },
  { username: 'w1776-made-up-user', role: 'user', created_at: '2026-11-29T00:00:00Z', api_keys_count: 1,
    access_revoked: true, revoked_at: '2026-11-29T01:00:00Z', tester_role: null, synthetic: false }], total: 2 };
  function serveAll() {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const body = url === '/api/v1/qep/device-features' ? OPEN : url === '/api/v1/auth/users' ? USERS : null;
      return { ok: body !== null, status: body ? 200 : 404, statusText: '', json: async () => body ?? { detail: `not served here: ${url}` } } as unknown as Response;
    }));
  }
  it('the model sees a failure where there is one', () => {
    applyHighContrast(true);
    const probe = document.createElement('div');
    probe.innerHTML = '<p class="bg-aura text-slate-950"><span style="color:#777">a</span></p><input class="text-sm"/><p class="opacity-50">b</p>';
    document.body.appendChild(probe);
    expect(contrastFailures(probe).length).toBe(3);
    probe.remove();
  });
  //  W2400 (P11.2, 8b) - a semantic utility (text-ink-muted, bg-canvas ...) is inside high contrast as a palette class is
  it('a semantic class takes the theme\'s colours as the palette classes do', () => {
    applyHighContrast(true);
    const probe = document.createElement('div');
    probe.innerHTML = '<div class="bg-canvas"><p class="text-ink-muted">a</p><p class="text-ink">b</p><p class="text-danger">c</p>'
      + '<p class="text-ok bg-surface-raised">d</p><p class="text-info bg-overlay">e</p><p class="text-warn bg-accent">f</p>'
      + '<p class="text-accent-ink border border-strong">g</p><p class="text-unavailable">h</p><p class="text-simulated">i</p></div>';
    document.body.appendChild(probe);
    expect(contrastFailures(probe)).toEqual([]);
    const rules = hcRules();
    const won = (cls: string, k: 'color' | 'back') => {
      const el = probe.querySelector(`.${cls}`)!;
      return rules.filter(r => r[k] && el.matches(r.sel)).sort((a, b) => (b.spec - a.spec) || (b.order - a.order))[0]?.[k];
    };
    expect(won('text-ink-muted', 'color')).toBe('--hc-text-dim');
    expect(won('text-danger', 'color')).toBe('--hc-alert');
    expect(won('text-ok', 'color')).toBe('--hc-ok');
    expect(won('text-info', 'color')).toBe('--hc-link');
    expect(won('text-warn', 'color')).toBe('--hc-accent');
    expect(won('bg-canvas', 'back')).toBe('--hc-surface');
    expect(won('bg-overlay', 'back')).toBe('--hc-surface');
    expect(rules.some(r => r.sel.includes('[class*="text-ink"]'))).toBe(true);
    probe.remove();
  });
  for (const [name, page, ready] of [
    ['Settings', () => <Settings />, () => screen.getByTestId('learner-device-band')],
    ['the religion hub', () => <MemoryRouter initialEntries={['/qep']}><QEPReligionHub /></MemoryRouter>, () => screen.getByText('donor statement stand-in')],
    ['Accounts', () => <Accounts />, () => screen.getByTestId(`account-${USERS.users[1].username}`)],
  ] as [string, () => React.ReactElement, () => HTMLElement][]) {
    it(`every text on ${name} meets the stated ratio`, async () => {
      serveAll();
      applyHighContrast(true);
      const { container } = render(page());
      await waitFor(() => expect(ready()).toBeTruthy());
      await new Promise(r => setTimeout(r, 20));
      expect(container.querySelectorAll('*').length).toBeGreaterThan(10);
      expect(contrastFailures(container)).toEqual([]);
    });
  }
});

describe('W1776 L4: the reminder is the browser\'s own', () => {
  it('is off by default, asks for notifications at its own click only, and sends no request', async () => {
    expect(reminderOf(undefined).on).toBe(false);
    const { N } = standInNotification('default');
    const calls = serve(OPEN);
    render(<Settings />);
    await waitFor(() => expect(screen.getByTestId('pref-reminder-said').textContent).toBe(OPEN.reminder_said));
    expect((screen.getByTestId('pref-reminder-on') as HTMLInputElement).checked).toBe(false);
    expect(N.requestPermission).not.toHaveBeenCalled();
    fireEvent.click(screen.getByTestId('pref-reminder-on'));
    await waitFor(() => expect(screen.getByTestId('pref-reminder-allow')).toBeTruthy());
    expect(N.requestPermission).not.toHaveBeenCalled();
    const before = calls.length;
    fireEvent.click(screen.getByTestId('pref-reminder-allow'));
    await waitFor(() => expect(screen.getByTestId('pref-reminder-permission').textContent).toBe('notifications: granted'));
    expect(N.requestPermission).toHaveBeenCalledTimes(1);
    expect(calls.slice(before)).toEqual([]);
    expect(calls.every(c => c.startsWith('GET '))).toBe(true);
  });

  it('is shown once, at the chosen time on a chosen day, and never without permission', () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal('fetch', fetchSpy);
    const at = (d: string) => () => new Date(d);
    const pref = { on: true, time: '07:15', days: [1] };      // Monday
    let shown = standInNotification('granted').shown;
    let stop = startReminders(pref, at('2026-12-07T07:15:00'));  // a Monday, at the time
    stop();
    expect(shown.map(s => s.title)).toEqual([REMINDER_TITLE]);
    shown = standInNotification('granted').shown;
    stop = startReminders(pref, at('2026-12-08T07:15:00'));      // a Tuesday
    stop();
    stop = startReminders(pref, at('2026-12-07T07:16:00'));      // the Monday, a minute late
    stop();
    expect(shown).toEqual([]);
    shown = standInNotification('default').shown;
    stop = startReminders(pref, at('2026-12-07T07:15:00'));
    stop();
    stop = startReminders({ ...pref, on: false }, at('2026-12-07T07:15:00'));
    stop();
    expect(shown).toEqual([]);
    expect(fetchSpy).not.toHaveBeenCalled();
  });
});
