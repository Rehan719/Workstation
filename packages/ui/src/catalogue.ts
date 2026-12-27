// Merged round G22 (W3318, AP-19; P17.18) - THE A2UI CATALOGUE AND THE CLIENT'S VALIDATOR (D03-owned table).
//
// Each A2UI component in scope maps to what draws it (a packages/ui primitive, an app component or a native element,
// as the rules' primitive_forms says; G73, FU-2912, drew the native ones through packages/ui/src/primitives.tsx) with its allowed props (CATALOGUE, read from
// ./a2ui_rules.json, the byte-for-byte copy of agentic_core/interop/a2ui/rules.json that scripts/a2ui_rules.py --write
// makes: one rules file for the server's validator and this one). validate() is the server's validate.py, step for
// step, over the same rules; catalogue.test.ts replays the parity fixture (./a2ui_parity.fixture.json, the server's
// verdicts) through it. Anything the catalogue does not name is refused, never drawn as a plain box; nothing here
// takes markup, runs a script or loads an outside address. AvatarPlaceholder and RealmSelector are out of its scope.

import RULES_JSON from './a2ui_rules.json';

type PropSpec = { type: string; required?: boolean; bindable?: boolean; values?: string[] };
type CompSpec = {
  primitive: string; children: boolean; props: Record<string, PropSpec>; draws: Array<[string, string, boolean]>;
  interactive?: boolean; edge?: boolean; parent_components?: string[]; child_components?: string[];
};
export interface A2UIRules {
  a2ui_versions: string[];
  top_keys: string[];
  node_keys: string[];
  limits: Record<string, number>;
  patterns: Record<string, string>;
  forbidden_prop_names: string[];
  forbidden_prop_patterns: string[];
  text_refusals: Array<{ code: string; pattern: string; flags?: string; why: string }>;
  components: Record<string, CompSpec>;
  images: Record<string, { file: string; about: string }>;
  actions: Record<string, { label: string; operation: string; page: string; kind: string; trusted_kind?: string }>;
  trusted_kinds: string[];
  trusted_pages: string[];
  approval_vocabulary: { latin: string[]; other: string[]; confusables?: Record<string, string>;
    digits: Record<string, string>; separators: string };
  generation: { band: string; label: string };
  fallback: { said: string };
}

export const RULES = RULES_JSON as unknown as A2UIRules;

/** each A2UI component in scope, and what draws it (packages/ui:<Export>, app:<Component> or element:<name>) */
export const CATALOGUE: Record<string, string> = Object.fromEntries(
  Object.entries(RULES.components).map(([name, c]) => [name, c.primitive]));

export type Binding = { path: string };
export type A2UINode = { id: string; component: string; children?: string[]; [prop: string]: unknown };
export interface A2UISurfaceSpec {
  version: string; surfaceId?: string; root: string; components: A2UINode[]; dataModel?: Record<string, unknown>;
}
export interface Refusal { code: string; at: string; why: string }
export interface Verdict { ok: boolean; refusals: Refusal[]; nodes: number }

const PATTERNS = Object.fromEntries(Object.entries(RULES.patterns).map(([k, v]) => [k, new RegExp(v)]));
const TEXT_RULES = RULES.text_refusals.map(s => ({ code: s.code, rx: new RegExp(s.pattern, s.flags ?? ''), why: s.why }));
const FORBIDDEN_SHAPES = RULES.forbidden_prop_patterns.map(p => new RegExp(p));
const FORMAT = /\p{Cf}/gu;
const MARKS = /\p{M}/gu;

/** NFKC with every format character (zero-width and bidirectional marks among them) taken out: validate.py's readable */
export function readable(text: string): string {
  return text.normalize('NFKC').replace(FORMAT, '');
}

const CONFUSABLES: Record<string, string> = RULES.approval_vocabulary.confusables ?? {};

/** the vocabulary's reading: readable(), combining marks out, lower-cased, lookalike letters of other scripts read as
 *  the Latin ones they show before it is lower-cased (the rules' confusables; review 1 of G22) - trusted.py's folded */
export function folded(text: string): string {
  const s = readable(text).normalize('NFD').replace(MARKS, '').normalize('NFC');
  return Array.from(s, ch => (Object.prototype.hasOwnProperty.call(CONFUSABLES, ch) ? CONFUSABLES[ch] : ch)).join('').toLowerCase();
}

const utf8Len = (s: string): number => new TextEncoder().encode(s).length;

export function textRefusal(text: string): [string, string] | null {
  const lim = RULES.limits.string_bytes;
  if (utf8Len(text) > lim) return ['limit_string', `a string is at most ${lim} bytes`];
  const seen = readable(text);
  for (const r of TEXT_RULES) if (r.rx.test(seen)) return [r.code, r.why];
  return null;
}

export function isBinding(v: unknown): v is Binding {
  return typeof v === 'object' && v !== null && !Array.isArray(v) && Object.keys(v).length === 1
    && typeof (v as Binding).path === 'string';
}

export function resolve(dm: unknown, path: string): [boolean, unknown] {
  let cur: unknown = dm;
  for (const part of path.replace(/^\/+|\/+$/g, '').split('/')) {
    if (cur && typeof cur === 'object' && !Array.isArray(cur) && Object.prototype.hasOwnProperty.call(cur, part)) {
      cur = (cur as Record<string, unknown>)[part];
    } else if (Array.isArray(cur) && /^\d+$/.test(part) && Number(part) < cur.length) {
      cur = cur[Number(part)];
    } else return [false, undefined];
  }
  return [true, cur];
}

const hasOwn = (o: object, k: string): boolean => Object.prototype.hasOwnProperty.call(o, k);
/** a component's entry, read as an own key only (a name such as "constructor" is not a component) */
const compSpec = (name: unknown): CompSpec | undefined =>
  (typeof name === 'string' && hasOwn(RULES.components, name) ? RULES.components[name] : undefined);
const isNumber = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);

export function forbiddenName(name: string): boolean {
  const low = name.toLowerCase();
  return RULES.forbidden_prop_names.includes(low) || FORBIDDEN_SHAPES.some(rx => rx.test(low));
}

/** (where, text) of every string the surface would draw, bindings read from its data model */
export function composedTexts(payload: A2UISurfaceSpec): Array<[string, string]> {
  const dm = isObj(payload.dataModel) ? payload.dataModel : {};
  const out: Array<[string, string]> = [];
  for (const node of payload.components ?? []) {
    if (!isObj(node)) continue;
    const spec = compSpec(node.component);
    if (!spec) continue;
    for (const [name, ps] of Object.entries(spec.props)) {
      if (!hasOwn(node, name)) continue;
      let v: unknown = node[name];
      const at = `${node.id}.${name}`;
      if (ps.type === 'text') {
        if (isBinding(v)) { const [found, got] = resolve(dm, v.path); v = found ? got : undefined; }
        if (isNumber(v)) v = String(v);
        if (typeof v === 'string') out.push([at, v]);
      } else if (ps.type === 'options' && Array.isArray(v)) {
        v.forEach((o, i) => { if (typeof o === 'string') out.push([`${at}[${i}]`, o]); });
      } else if (ps.type === 'series_binding' && isBinding(v)) {
        const [found, series] = resolve(dm, v.path);
        if (found && Array.isArray(series)) {
          series.forEach((p, i) => { if (isObj(p) && typeof p.label === 'string') out.push([`${at}[${i}].label`, p.label]); });
        }
      }
    }
  }
  return out;
}

// ── the trusted-surface guard (trusted.py) ──────────────────────────────────────────────────────────────────────
const escapeRx = (s: string) => s.replace(/[.*+?^${}()|[\]\\-]/g, '\\$&');
const LATIN = new RegExp('(?<![a-z0-9_])(?:' + [...RULES.approval_vocabulary.latin].sort((a, b) => b.length - a.length)
  .map(escapeRx).join('|') + ')(?![a-z0-9_])');
const OTHER = RULES.approval_vocabulary.other.map(folded);

const { digits: DIGITS, separators: SEPARATORS } = RULES.approval_vocabulary;
const DIGITED = new RegExp('[a-z' + Object.keys(DIGITS).map(escapeRx).join('') + ']+', 'g');
const APART = [...RULES.approval_vocabulary.latin.filter(w => w.length > 2 && /^[a-z]+$/.test(w)),
  ...OTHER.filter(w => Array.from(w).length > 1)];

/** digits and marks read as the letters they stand for, in words that hold a letter too: once with 1 as i, once as l
 *  (G195, FU-3600) - trusted.py's _undigited */
function undigited(s: string): string[] {
  return [0, 1].map(i => s.replace(DIGITED, m => (/[a-z]/.test(m) ? Array.from(m, ch => {
    const r = Object.prototype.hasOwnProperty.call(DIGITS, ch) ? DIGITS[ch] : ch;
    return r[Math.min(i, r.length - 1)];
  }).join('') : m)));
}

/** every run of single characters set apart by one to three separators, as the word it shows - trusted.py's _spelled_apart */
function spelledApart(s: string): string[] {
  const out: string[] = [];
  let run = '';
  let word: string[] = [];
  let gap = 0;
  for (const ch of `${s}    `) {
    if (SEPARATORS.includes(ch)) {
      gap += 1;
      if (gap === 1 && word.length) {
        if (word.length === 1) run += word[0];
        else { out.push(run); run = ''; }
        word = [];
      }
      if (gap === 4) { out.push(run); run = ''; }
    } else { gap = 0; word.push(ch); }
  }
  return out.filter(r => Array.from(r).length > 1);
}

export function approvalWord(text: unknown): string | null {
  if (typeof text !== 'string') return null;
  const s = folded(text);
  for (const one of [s, ...undigited(s)]) {
    const m = LATIN.exec(one);
    if (m) return m[0];
  }
  for (const w of OTHER) if (w && s.includes(w)) return w;
  for (const run of spelledApart(s)) {
    for (const one of [run, ...undigited(run)]) for (const w of APART) if (one.includes(w)) return w;
  }
  return null;
}

const unescapeRun = (m: string): string => { try { return decodeURIComponent(m); } catch { return m; } };

/** a route as the router reads it, folded: query and fragment off, percent-escapes decoded, lower-cased (the router
 *  matches without regard to case), repeated slashes made one, the trailing slash off (trusted.py's route_path;
 *  review 1 of G22) */
export function routePath(route: unknown): string {
  if (typeof route !== 'string') return '/';
  let path = route.split(/[?#]/, 1)[0];
  for (let i = 0; i < 3; i += 1) {
    const next = path.replace(/(?:%[0-9A-Fa-f]{2})+/g, unescapeRun);
    if (next === path) break;
    path = next;
  }
  path = path.toLowerCase().replace(/\/{2,}/g, '/');
  return path.replace(/\/+$/, '') || '/';
}

export function isTrustedPage(route: unknown): boolean {
  if (typeof route !== 'string') return false;
  const path = routePath(route);
  return RULES.trusted_pages.some(p => path === p || path.startsWith(p + '/'));
}

export function actionRefusal(actionId: unknown): string | null {
  const a = typeof actionId === 'string' && Object.prototype.hasOwnProperty.call(RULES.actions, actionId)
    ? RULES.actions[actionId] : undefined;
  if (!a) return 'a button names an action the registry maps; this one maps to nothing';
  if (a.kind === 'trusted' || (a.trusted_kind !== undefined && RULES.trusted_kinds.includes(a.trusted_kind)) || isTrustedPage(a.page)) {
    return `this action is done only on the platform's own trusted page; an A2UI surface never draws it (${a.trusted_kind ?? 'a trusted page'})`;
  }
  return null;
}

export function guard(payload: A2UISurfaceSpec): Refusal[] {
  const out: Refusal[] = [];
  for (const node of payload.components ?? []) {
    if (isObj(node) && node.component === 'Button') {
      const why = actionRefusal(node.action);
      if (why) out.push({ code: 'action_trusted', at: `${node.id}.action`, why });
    }
  }
  for (const [at, text] of composedTexts(payload)) {
    if (approvalWord(text)) {
      out.push({ code: 'approval_vocabulary', at, why: "the surface reads as one of the platform's trusted controls (approve, pay, sign, release, decide, delete ...); those are drawn only by its own trusted pages" });
    }
  }
  return out;
}

// ── the validator (validate.py) ────────────────────────────────────────────────────────────────────────────────
function checkText(out: Refusal[], at: string, v: unknown): void {
  if (typeof v !== 'string') { out.push({ code: 'bad_value', at, why: 'a text prop is a string' }); return; }
  const bad = textRefusal(v);
  if (bad) out.push({ code: bad[0], at, why: bad[1] });
}

function checkProp(out: Refusal[], node: A2UINode, name: string, ps: PropSpec, dm: Record<string, unknown>): void {
  const v = node[name];
  const at = `${node.id}.${name}`;
  const t = ps.type;
  const no = (code: string, why: string, where = at): void => { out.push({ code, at: where, why }); };
  if (isBinding(v) && t !== 'series_binding') {
    if (!ps.bindable) return no('binding', 'this prop is never bound to the data model (an address, an id or an action never is)');
    if (!PATTERNS.path.test(v.path)) return no('binding', 'a binding is a path into the data model');
    const [found, val] = resolve(dm, v.path);
    if (!found) return no('binding', 'a binding names a path the data model does not hold');
    if (typeof val === 'boolean' || !(typeof val === 'string' || isNumber(val))) return no('binding', 'a bound text reads a string or a number');
    return checkText(out, at, String(val));
  }
  if (t === 'text') checkText(out, at, v);
  else if (t === 'enum') { if (typeof v !== 'string' || !(ps.values ?? []).includes(v)) no('bad_value', "not one of the prop's values"); }
  else if (t === 'bool') { if (typeof v !== 'boolean') no('bad_value', 'a true or false prop'); }
  else if (t === 'field_name') { if (typeof v !== 'string' || !PATTERNS.field_name.test(v)) no('bad_value', 'a field name is lower-case letters, digits and _'); }
  else if (t === 'image_id') {
    if (typeof v !== 'string' || !PATTERNS.data_id.test(v) || !Object.prototype.hasOwnProperty.call(RULES.images, v)) {
      no('image', "an image is named by an id of the rules' image list, never by an address");
    }
  } else if (t === 'action_id') {
    if (typeof v !== 'string' || !Object.prototype.hasOwnProperty.call(RULES.actions, v)) no('action_unmapped', 'a button names an action the registry maps; this one maps to nothing');
  } else if (t === 'options') {
    if (!Array.isArray(v) || v.length === 0 || v.length > RULES.limits.options) no('bad_value', `options are a list of 1 to ${RULES.limits.options} strings`);
    else v.forEach((o, i) => checkText(out, `${at}[${i}]`, o));
  } else if (t === 'series_binding') {
    if (!isBinding(v) || !PATTERNS.path.test(v.path)) return no('binding', "a chart's series is a binding into the data model");
    const [found, series] = resolve(dm, v.path);
    if (!found || !Array.isArray(series) || series.length > RULES.limits.series) return no('bad_value', `a chart's series is a list of at most ${RULES.limits.series} points`);
    series.forEach((p, i) => {
      if (!(isObj(p) && Object.keys(p).length === 2 && hasOwn(p, 'label') && hasOwn(p, 'value') && typeof p.label === 'string' && isNumber(p.value))) {
        no('bad_value', 'a point is {label, value}', `${at}[${i}]`);
        return;
      }
      checkText(out, `${at}[${i}].label`, p.label);
    });
  } else no('bad_value', 'a prop type this validator does not read is refused');
}

function checkTree(out: Refusal[], root: unknown, byId: Map<string, A2UINode>): void {
  if (typeof root !== 'string' || !byId.has(root)) { out.push({ code: 'root', at: 'root', why: 'the root names a component of the surface' }); return; }
  const parent = new Map<string, string>();
  const kidsOf = (n: A2UINode): unknown[] => (Array.isArray(n.children) ? n.children : []);
  for (const [nid, node] of byId) {
    for (const k of kidsOf(node)) {
      if (typeof k !== 'string') continue;
      const child = byId.get(k);
      if (!child) out.push({ code: 'missing_child', at: nid, why: 'a child names no component of the surface' });
      else if (parent.has(k) || k === root) out.push({ code: 'tree', at: k, why: 'a component has one parent, and the root none' });
      else {
        parent.set(k, nid);
        const want = compSpec(child.component)?.parent_components;
        if (want && !want.includes(String(node.component))) out.push({ code: 'tree', at: k, why: `${child.component} sits only in ${want.join(', ')}` });
        const allowed = compSpec(node.component)?.child_components;
        if (allowed && !allowed.includes(String(child.component))) out.push({ code: 'tree', at: k, why: `${node.component} holds only ${allowed.join(', ')}` });
      }
    }
  }
  for (const [nid, node] of byId) {
    const want = compSpec(node.component)?.parent_components;
    if (want && !parent.has(nid)) out.push({ code: 'tree', at: nid, why: `${node.component} sits only in ${want.join(', ')}` });
  }
  const seen = new Map<string, number>([[root, 1]]);
  const stack = [root];
  let deepest = 1;
  while (stack.length) {
    const nid = stack.pop() as string;
    for (const k of kidsOf(byId.get(nid) as A2UINode)) {
      if (typeof k === 'string' && byId.has(k) && parent.get(k) === nid && !seen.has(k)) {
        seen.set(k, (seen.get(nid) as number) + 1);
        deepest = Math.max(deepest, seen.get(k) as number);
        stack.push(k);
      }
    }
  }
  if (deepest > RULES.limits.depth) out.push({ code: 'limit_depth', at: 'root', why: `a surface is at most ${RULES.limits.depth} deep` });
  for (const nid of byId.keys()) {
    if (!seen.has(nid)) out.push({ code: 'unreachable', at: nid, why: 'a component the root does not reach (or a cycle) is refused' });
  }
}

/** the verdict on one surface: validate.py's validate, step for step, with the trusted-surface guard */
export function validate(payload: unknown): Verdict {
  const lim = RULES.limits;
  const out: Refusal[] = [];
  const done = (nodes: number): Verdict => ({ ok: out.length === 0, refusals: out.slice(0, lim.refusals_said), nodes });
  if (!isObj(payload)) { out.push({ code: 'shape', at: '', why: 'a surface is an object' }); return done(0); }
  for (const k of Object.keys(payload)) {
    if (!RULES.top_keys.includes(k)) out.push({ code: forbiddenName(k) ? 'forbidden_prop' : 'unknown_key', at: k, why: 'not a key of a surface' });
  }
  if (!RULES.a2ui_versions.includes(payload.version as string)) out.push({ code: 'version', at: 'version', why: 'not an A2UI version the compatibility register accepts' });
  const sid = payload.surfaceId;
  if (sid !== undefined && sid !== null && !(typeof sid === 'string' && PATTERNS.surface_id.test(sid))) out.push({ code: 'bad_value', at: 'surfaceId', why: 'a surface id is a short plain id' });
  let dm: Record<string, unknown> = {};
  const rawDm = hasOwn(payload, 'dataModel') ? payload.dataModel : {};
  if (!isObj(rawDm)) out.push({ code: 'shape', at: 'dataModel', why: 'the data model is an object' });
  else {
    dm = rawDm;
    if (utf8Len(JSON.stringify(dm)) > lim.data_model_bytes) out.push({ code: 'limit_data_model', at: 'dataModel', why: `the data model is at most ${lim.data_model_bytes} bytes` });
  }
  const nodes = payload.components;
  if (!Array.isArray(nodes) || nodes.length === 0) { out.push({ code: 'shape', at: 'components', why: 'components is a non-empty list' }); return done(0); }
  if (nodes.length > lim.nodes) { out.push({ code: 'limit_nodes', at: 'components', why: `a surface has at most ${lim.nodes} components` }); return done(nodes.length); }
  const byId = new Map<string, A2UINode>();
  nodes.forEach((raw, i) => {
    if (!isObj(raw)) { out.push({ code: 'shape', at: `components[${i}]`, why: 'a component is an object' }); return; }
    const node = raw as A2UINode;
    const nid = node.id;
    if (typeof nid !== 'string' || !PATTERNS.id.test(nid)) { out.push({ code: 'bad_value', at: `components[${i}].id`, why: 'a component id is a short plain id' }); return; }
    if (byId.has(nid)) { out.push({ code: 'duplicate_id', at: nid, why: 'two components have one id' }); return; }
    byId.set(nid, node);
    const name = node.component;
    const spec = compSpec(name);
    if (!spec) { out.push({ code: 'unknown_component', at: nid, why: 'not a component of the catalogue: it is refused, never drawn as a box' }); return; }
    for (const key of Object.keys(node)) {
      if (RULES.node_keys.includes(key)) continue;
      if (forbiddenName(key)) out.push({ code: 'forbidden_prop', at: `${nid}.${key}`, why: 'this prop is never accepted (markup, style, an address, an overlay or position, a label or a handler)' });
      else if (!hasOwn(spec.props, key)) out.push({ code: 'unknown_prop', at: `${nid}.${key}`, why: `${name} takes no such prop` });
    }
    for (const [pname, ps] of Object.entries(spec.props)) {
      if (hasOwn(node, pname)) checkProp(out, node, pname, ps, dm);
      else if (ps.required) out.push({ code: 'missing_prop', at: `${nid}.${pname}`, why: `${name} needs ${pname}` });
    }
    const kids = node.children;
    if (kids !== undefined && kids !== null) {
      if (!spec.children) out.push({ code: 'children', at: nid, why: `${name} holds no children` });
      else if (!Array.isArray(kids) || !kids.every(k => typeof k === 'string')) out.push({ code: 'children', at: nid, why: 'children is a list of component ids' });
      else if (kids.length > lim.children) out.push({ code: 'limit_children', at: nid, why: `a component holds at most ${lim.children} children` });
    }
  });
  checkTree(out, payload.root, byId);
  if (out.length === 0) out.push(...guard(payload as unknown as A2UISurfaceSpec));
  return done(nodes.length);
}

/** a data-model update: the surface with its new data model, validated whole again, the guard over the composed result */
export function updateDataModel(surface: A2UISurfaceSpec, dataModel: unknown): { surface: A2UISurfaceSpec; verdict: Verdict } {
  const next = { ...surface, dataModel: dataModel as Record<string, unknown> };
  return { surface: next, verdict: validate(next) };
}
