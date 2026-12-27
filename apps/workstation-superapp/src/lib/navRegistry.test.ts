// W2407 (merged round D05, P11.13) - the navigation registry against App.tsx's own route table, read as text (App.tsx
// is not imported: it mounts the whole app). Every routed path is a row, once; every row is a routed path; a redirect
// is a redirect to the target App.tsx names, and that target is a page; a row out of the main navigation says why.
// Then what each kind of account is shown: the sections and their pages in the Owner's order, roles and holds applied
// as the sidebar applies them, and the measure the Owner's ruling asked for (how many entries the sidebar carries for
// a signed-out person, the one person with sign-in off, a review account and an administrator, before and after).
// The accounts are made up; no session route is asked (the identities are what lib/auth.ts whoami returns).
// W2407 first-impression pass (2026-12-05): the main navigation is the page audit's (S/page_audit_2026-12-05.md):
// 18 pages for a review account, 21 for the one person with sign-in off, 19 for an administrator with sign-in on (the
// pricing page held, H36; the sole-trader pack only with sign-in off); every other page is in the palette with its
// reason, and the three not built (CoE Hub, Introspection, Contribute) are listed apart with their own sentences.
import { describe, expect, it } from 'vitest';
import appSource from '../App.tsx?raw';
import { ADMIN_PAGES } from './roles';
import type { WhoAmI } from './auth';
import { NAV, NAV_GROUPS, NAV_HOLDS, paletteFor, sidebarSections, opensFor } from './navRegistry';

//  (the pattern spells Rout[e] so that this file is never counted as one that defines a route: test_w499)
const routes = [...appSource.matchAll(/<Rout[e]\s+path="([^"]+)"\s+element=\{\s*<(\w+)([^>]*)\/?>/g)].map(m => ({
  path: m[1], element: m[2], to: m[2] === 'Navigate' ? (m[3].match(/to="([^"]+)"/) ?? [])[1] : undefined }));

const SIGNED_OUT: WhoAmI = { mode: 'anonymous' };
const OFF: WhoAmI = { mode: 'auth-off' };
const USER: WhoAmI = { mode: 'authenticated', username: 'w2407-made-up-user', role: 'user' };
const REVIEWER: WhoAmI = { mode: 'authenticated', username: 'w2407-made-up-reviewer', role: 'reviewer' };
const REVIEW: WhoAmI = { mode: 'authenticated', username: 'w2407-made-up-review', role: 'reviewer', review: true };
const ADMIN: WhoAmI = { mode: 'authenticated', username: 'w2407-made-up-admin', role: 'admin' };

//  entries the sidebar carried at the base (b513e467: six sections, 43 pages, six of them an administrator's), for the
//  same accounts, every section opened: sections + pages
const BEFORE = { signedOut: 6 + 37, off: 6 + 43, review: 6 + 37, admin: 6 + 43 };
//  the same measure once W2407's first part had landed (before the first-impression pass): 40, 47, 42, 46
const PART_ONE = { signedOut: 40, off: 47, review: 42, admin: 46 };
const count = (who: WhoAmI) => sidebarSections(who).reduce((n, s) => n + 1 + s.entries.length, 0);
const pages = (who: WhoAmI) => sidebarSections(who).reduce((n, s) => n + s.entries.length, 0);

describe('the navigation registry names every route App.tsx serves (W2407)', () => {
  it('holds every routed path once, and no path App.tsx does not route', () => {
    expect(routes.length).toBeGreaterThan(80);
    const routed = routes.map(r => r.path);
    expect(new Set(routed).size).toBe(routed.length);
    for (const p of routed) expect(NAV.filter(e => e.path === p).map(e => e.path)).toEqual([p]);
    expect(NAV.map(e => e.path).filter(p => !routed.includes(p))).toEqual([]);
    expect(new Set(NAV.map(e => e.id)).size).toBe(NAV.length);
  });

  it('keeps every redirect, to the target App.tsx names, and every target is a page it routes', () => {
    const pages = new Set(NAV.filter(e => e.kind !== 'redirect').map(e => e.path));
    for (const r of routes) {
      const row = NAV.find(e => e.path === r.path)!;
      expect([r.path, row.kind === 'redirect']).toEqual([r.path, r.element === 'Navigate']);
      if (r.element !== 'Navigate') continue;
      expect([r.path, row.redirectTo]).toEqual([r.path, r.to]);
      expect([r.path, pages.has(r.to!.split('?')[0])]).toEqual([r.path, true]);
    }
  });

  it('says why every row out of the main navigation is out, and every in-nav row is a page', () => {
    for (const e of NAV) {
      if (e.inNav) expect([e.id, e.kind, e.notInNavReason ?? '']).toEqual([e.id, 'page', '']);
      else expect([e.id, (e.notInNavReason ?? '').length > 10]).toEqual([e.id, true]);
      if (e.aliasOf) expect([e.id, NAV.some(x => x.path === e.aliasOf && x.kind === 'page' && !x.aliasOf)]).toEqual([e.id, true]);
    }
  });

  it('marks every administrator\'s page of lib/roles.ts as one, and names only the holds it was given', () => {
    for (const id of ADMIN_PAGES) expect([id, NAV.find(e => e.id === id)?.roles]).toEqual([id, 'admin']);
    for (const e of NAV) if (e.hold) expect(NAV_HOLDS).toContain(e.hold);
  });
});

describe('what each account is shown (W2407)', () => {
  it('draws the Owner\'s sections in their order, each with its pages in theirs', () => {
    expect(NAV_GROUPS.map(g => g.label)).toEqual(['Home', 'Work and organisation', 'Learning', 'Law and care', 'Money',
      'Science and tools', 'Settings and governance', 'Administration']);
    //  W2407 first-impression pass - the page audit's navigation, for the one person with sign-in off
    expect(sidebarSections(OFF).map(s => [s.group.id, s.entries.map(e => e.id)])).toEqual([
      ['home', ['dashboard', 'my-work']],
      ['work', ['projects', 'deliverables', 'genesis', 'business-plan', 'employment']],
      ['learning', ['qep', 'religion', 'education']],
      ['law-care', ['law', 'care']],
      ['money', ['marketplace', 'pricing', 'sole-trader']],
      ['science-tools', ['science', 'resource-fabric']],
      ['settings', ['settings', 'governance-hub']],
      ['admin', ['accounts', 'safeguarding', 'feedback-inbox']],   // G162
    ]);
    //  an administrator with sign-in on: the pricing page held (H36), the sole-trader pack not in the sidebar
    expect(sidebarSections(ADMIN).find(s => s.group.id === 'money')!.entries.map(e => e.id)).toEqual(['marketplace']);
    //  a review account: the pricing page opens; no administrator's section
    expect(sidebarSections(REVIEW).map(s => [s.group.id, s.entries.map(e => e.id)])).toEqual([
      ['home', ['dashboard', 'my-work']],
      ['work', ['projects', 'deliverables', 'genesis', 'business-plan', 'employment']],
      ['learning', ['qep', 'religion', 'education']],
      ['law-care', ['law', 'care']],
      ['money', ['marketplace', 'pricing']],
      ['science-tools', ['science', 'resource-fabric']],
      ['settings', ['settings', 'governance-hub']],
    ]);
  });

  it('shows no administrator\'s page to any other account, and every one to an administrator and with sign-in off', () => {
    for (const who of [SIGNED_OUT, USER, REVIEWER, REVIEW, null]) {
      const shown = sidebarSections(who).flatMap(s => s.entries.map(e => e.id));
      expect(shown.filter(id => ADMIN_PAGES.includes(id) || NAV.find(e => e.id === id)?.roles === 'admin')).toEqual([]);
      expect(sidebarSections(who).map(s => s.group.id)).not.toContain('admin');
    }
    for (const who of [ADMIN, OFF]) {
      const shown = sidebarSections(who).flatMap(s => s.entries.map(e => e.id));
      for (const id of ['accounts', 'feedback-inbox']) expect(shown).toContain(id);
      //  W2407 first-impression pass - the administrator's health pages are in the palette, not the sidebar
      for (const id of ['organism', 'sovereign-evolution', 'admin-console']) {
        expect(shown).not.toContain(id);
        expect(paletteFor(who).sections.flatMap(s => s.entries.map(e => e.id))).toContain(id);
      }
    }
    //  the sole-trader pack: in the sidebar with sign-in off only; in an administrator's palette either way
    expect(sidebarSections(OFF).flatMap(s => s.entries.map(e => e.id))).toContain('sole-trader');
    expect(sidebarSections(ADMIN).flatMap(s => s.entries.map(e => e.id))).not.toContain('sole-trader');
    expect(paletteFor(ADMIN).sections.flatMap(s => s.entries.map(e => e.id))).toContain('sole-trader');
  });

  it('keeps a held page out of the main navigation, and shows it to a review account; never a page not built', () => {
    const ids = (who: WhoAmI | null) => sidebarSections(who).flatMap(s => s.entries.map(e => e.id));
    for (const who of [SIGNED_OUT, USER, REVIEWER, ADMIN, OFF, null]) expect(ids(who)).not.toContain('my-week');
    //  W2407 first-impression pass - my week is in the palette, out of every sidebar: a review account opens it there
    expect(ids(REVIEW)).not.toContain('my-week');
    expect(paletteFor(REVIEW).sections.flatMap(s => s.entries.map(e => e.id))).toContain('my-week');
    expect(ids(REVIEW)).toContain('pricing');
    expect(ids(OFF)).toContain('pricing');              // its routes answer with sign-in off (the Owner's install)
    expect(ids(USER)).not.toContain('pricing');
    for (const who of [ADMIN, OFF, REVIEW]) expect(ids(who)).not.toContain('admin');
  });

  it('lists in the palette what opens for the account, and apart what its role admits that is held or not built', () => {
    for (const who of [SIGNED_OUT, USER, REVIEWER, REVIEW, ADMIN, OFF]) {
      const { sections, held } = paletteFor(who);
      for (const e of sections.flatMap(s => s.entries)) expect([e.id, opensFor(who, e)]).toEqual([e.id, true]);
      for (const e of held) expect([e.id, opensFor(who, e)]).toEqual([e.id, false]);
      const listed = [...sections.flatMap(s => s.entries), ...held].map(e => e.id);
      expect(listed.filter(id => ADMIN_PAGES.includes(id)).length).toBe(who === OFF ? ADMIN_PAGES.length
        : who === ADMIN ? ADMIN_PAGES.length - 1 : 0);   // G162: the safeguarding page is not every administrator's
      expect(listed.some(id => ['login', 'set-password', 'not-found', 'qep-religion', 'dashboard-address'].includes(id))).toBe(false);
    }
    expect(paletteFor(USER).held.map(e => e.id)).toContain('my-week');
    expect(paletteFor(USER).held.map(e => e.id)).not.toContain('admin');
    expect(paletteFor(ADMIN).held.map(e => e.id)).toContain('admin');
  });

  it('marks the three pages not built, each with its own sentence, apart for every account (W2407 first-impression)', () => {
    const SAID: Record<string, string> = {
      coe: 'Not built yet: no centre of excellence exists; the page shows insights computed from your projects.',
      'cognitive-introspection': 'Not built yet: nothing is measured; the page shows labels, not signals.',
      contribute: 'Not built yet: no public contribution process is wired; the registry and RFC feed are not connected.',
    };
    for (const who of [SIGNED_OUT, USER, REVIEW, ADMIN, OFF]) {
      const held = paletteFor(who).held;
      for (const [id, said] of Object.entries(SAID)) {
        expect([id, held.find(e => e.id === id)?.planned]).toEqual([id, said]);
        expect(sidebarSections(who).flatMap(s => s.entries.map(e => e.id))).not.toContain(id);
      }
      //  every page out of the sidebar that opens for the account is still in its palette (the finder)
      const listed = paletteFor(who).sections.flatMap(s => s.entries.map(e => e.id));
      for (const id of ['economy', 'ceo', 'vsb-cockpit', 'support', 'horizon-companion', 'native-ai']) expect(listed).toContain(id);
    }
    expect(NAV.filter(e => e.planned && e.kind === 'page').map(e => e.id).sort()).toEqual(
      ['coe', 'cognitive-introspection', 'contribute']);
  });

  it('carries fewer entries for every account than the sidebar did (the Owner\'s measure)', () => {
    const after = { signedOut: count(SIGNED_OUT), off: count(OFF), review: count(REVIEW), admin: count(ADMIN) };
    // eslint-disable-next-line no-console
    console.log(`W2407 sidebar entries (sections + pages), before -> part one -> after: ${JSON.stringify(BEFORE)} -> `
      + `${JSON.stringify(PART_ONE)} -> ${JSON.stringify(after)}; sections: `
      + `${[SIGNED_OUT, OFF, REVIEW, ADMIN].map(w => sidebarSections(w).length).join('/')}`);
    for (const k of Object.keys(BEFORE) as (keyof typeof BEFORE)[]) expect([k, after[k] < PART_ONE[k], PART_ONE[k] < BEFORE[k]]).toEqual([k, true, true]);
    //  W2407 first-impression pass - the page audit's counts, pages alone: 18 for a review account, 22 with sign-in
    //  off (G162: the safeguarding page), 19 for an administrator with sign-in on, 17 for any other account and signed out
    expect({ review: pages(REVIEW), off: pages(OFF), admin: pages(ADMIN), user: pages(USER), signedOut: pages(SIGNED_OUT) })
      .toEqual({ review: 18, off: 22, admin: 19, user: 17, signedOut: 17 });
    expect(after).toEqual({ signedOut: 24, off: 30, review: 25, admin: 27 });
  });
});
