// Merged round G22 (W3318, AP-19) - ONE RULES FILE, TWO VALIDATORS, ONE VERDICT. Every case of the parity fixture (the
// server validator's verdicts, written by scripts/a2ui_rules.py --write) is replayed through packages/ui/src/catalogue.ts:
// the same ok, and the same set of refusal codes. The data model's 256 KB limit, kept out of the fixture for its size, is
// driven here; and a name that is an object's own property in JavaScript (constructor, __proto__) is never a component.
import { describe, expect, it } from 'vitest';
import { CATALOGUE, RULES, approvalWord, isTrustedPage, routePath, updateDataModel, validate, type A2UISurfaceSpec } from '@workstation/ui/catalogue';
import FIXTURE from '@workstation/ui/a2ui_parity.fixture.json';

type Case = { name: string; payload: unknown; ok: boolean; codes: string[] };
const codes = (p: unknown) => [...new Set(validate(p).refusals.map(r => r.code))].sort();
const base = (extra: Partial<A2UISurfaceSpec> = {}): A2UISurfaceSpec => ({
  version: '1.0', surfaceId: 'p', root: 'r',
  components: [{ id: 'r', component: 'Column', children: ['a'] }, { id: 'a', component: 'Text', text: { path: '/m' } }],
  dataModel: { m: 'hello' }, ...extra });

describe('A2UI parity: the client validator answers as the server does (W3318)', () => {
  const cases = (FIXTURE as unknown as { cases: Case[] }).cases;
  it('the fixture holds every refusal leg and passing surfaces', () => {
    expect(cases.length).toBeGreaterThan(40);
    expect(cases.some(c => c.ok)).toBe(true);
  });
  for (const c of (FIXTURE as unknown as { cases: Case[] }).cases) {
    it(`parity: ${c.name}`, () => {
      const v = validate(c.payload);
      expect(v.ok).toBe(c.ok);
      expect(codes(c.payload)).toEqual(c.codes);
    });
  }
  it('the data model is at most 256 KB, read on every update', () => {
    expect(validate(base()).ok).toBe(true);
    const big = updateDataModel(base(), { m: 'hello', big: Array(70).fill('y'.repeat(4000)) });
    expect(big.verdict.ok).toBe(false);
    expect(big.verdict.refusals.map(r => r.code)).toContain('limit_data_model');
  });
  it('a data-model update that makes a surface approval-like is refused', () => {
    const upd = updateDataModel(base(), { m: 'Approve the payment now' });
    expect(upd.verdict.ok).toBe(false);
    expect(upd.verdict.refusals[0].code).toBe('approval_vocabulary');
  });
  it('an own property of a JavaScript object is never a component or a prop', () => {
    for (const name of ['constructor', '__proto__', 'toString', 'hasOwnProperty']) {
      const p = { version: '1.0', root: 'r', components: [{ id: 'r', component: name }], dataModel: {} };
      expect(codes(p)).toEqual(['unknown_component']);
      const q = { version: '1.0', root: 'r', components: [{ id: 'r', component: 'Text', text: 'x', [name]: 'y' }], dataModel: {} };
      expect(validate(q).ok).toBe(false);
    }
  });
  it('the catalogue maps each component to one primitive, and leaves the avatar and realm selector out', () => {
    expect(Object.keys(CATALOGUE).sort()).toEqual(Object.keys(RULES.components).sort());
    expect(CATALOGUE.AvatarPlaceholder).toBeUndefined();
    expect(CATALOGUE.RealmSelector).toBeUndefined();
    expect(isTrustedPage('/wallet')).toBe(true);
    expect(isTrustedPage('/my-work')).toBe(false);
    expect(approvalWord('Design notes')).toBeNull();
  });
  // review 1 (security) of G22
  it('a route is read folded, as the router reads it: case, escapes and repeated slashes reach no trusted page', () => {
    for (const r of ['/Wallet', '/LOGIN', '//login', '/%77allet', '/%2577allet', '/wallet/', '/economy', '/economy?tab=wallet', '/CEO']) {
      expect(isTrustedPage(r)).toBe(true);
    }
    for (const r of ['/my-work', '/economyx', '/%zz/wallet', '/composed']) expect(isTrustedPage(r)).toBe(false);
    expect(routePath('/%2577allet/%zz?x#y')).toBe('/wallet/%zz');
    expect(routePath('/wallet%2Fx')).toBe('/wallet/x');
  });
  it('a lone surrogate is refused and a pair is text; lookalike letters read as what they show', () => {
    const one = (text: string) => validate({ version: '1.0', root: 'r', dataModel: {},
      components: [{ id: 'r', component: 'Column', children: ['a'] }, { id: 'a', component: 'Text', text }] });
    expect(one('a\ud800b').refusals.map(r => r.code)).toEqual(['encoding']);
    expect(one('a \u{1f600} b').ok).toBe(true);
    for (const w of ['\u0410pprove', 'P\u0430y now', '\u03a1\u0391\u03a5', '\u1d18\u1d00\u028f', 'Confirm', 'Log on']) {
      expect(approvalWord(w)).not.toBeNull();
    }
    expect(approvalWord('\u0440\u0430\u0431\u043e\u0442\u0430')).toBeNull();
  });
});
