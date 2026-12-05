// W2400 (P11.2, P11.3) - ONE TOKEN FILE DRAWS EVERY COLOUR, AND THE DARK THEME IS UNCHANGED, PROVEN WITHOUT A SCREENSHOT.
// V1: every name in docs/DESIGN_TOKENS.json has, as its dark value, exactly what its class drew at the base: Tailwind's
// own value (tailwindcss/colors) for a palette name, and for the five names the base tailwind.config.js added, the
// value it held (written here as the base held them). V2: lib/highContrast.ts's contrastRatio and
// scripts/contrast_census.py agree on five pairs. V3: src/styles/tokens.css is a fresh render of the token file
// (scripts/build_tokens.py --print); a stale file is red. W2402 (P11.5): every name also has its light value.
import { describe, expect, it } from 'vitest';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import colors from 'tailwindcss/colors';

import { contrastRatio } from '../lib/highContrast';

const REPO = join(__dirname, '..', '..', '..', '..');
type Spec = { dark: string; light: string | null; roles: string[] };
const tokens = JSON.parse(readFileSync(join(REPO, 'docs', 'DESIGN_TOKENS.json'), 'utf-8')) as {
  version: number; names: Record<string, Spec>; semantic: Record<string, { dark: string; roles: string[]; alpha?: number }> };
//  the base tailwind.config.js (before W2400), its five own colours as it wrote them
const BASE_CONFIG: Record<string, string> = { sovereign: '#020617', aura: '#64ffda', highlight: '#ffd740', vital: '#ff5252', surface: '#0f172a' };

const full = (hex: string) => (hex.length === 4 ? '#' + [...hex.slice(1)].map(c => c + c).join('') : hex).toLowerCase();
const palette = colors as unknown as Record<string, Record<string, string> | string>;

function python(args: string[]): string {
  for (const exe of ['python3', 'python']) {
    try { return execFileSync(exe, args, { cwd: REPO, encoding: 'utf-8', timeout: 120_000 }); }
    catch (e) { if ((e as NodeJS.ErrnoException).code !== 'ENOENT') throw e; }
  }
  throw new Error('no python on this machine: scripts/build_tokens.py and scripts/contrast_census.py cannot be run');
}

describe('W2400 V1: the dark value of every token name is what its class drew at the base', () => {
  it('every name (81 at D01), each equal to Tailwind\'s own value or the base config\'s', () => {
    const names = Object.keys(tokens.names);
    expect(tokens.version).toBe(1);
    expect(names.length).toBeGreaterThanOrEqual(81);
    for (const name of names) {
      const shade = /^([a-z]+)-(\d+)$/.exec(name);
      const base = shade ? (palette[shade[1]] as Record<string, string>)[shade[2]]
        : name in BASE_CONFIG ? BASE_CONFIG[name] : (palette[name] as string);
      expect(base, `${name}: no base value`).toBeTruthy();
      expect(tokens.names[name].dark, name).toBe(full(base));
      //  W2402 (P11.5): every name has its light value (the light theme), and the dark value stays the base's
      expect(tokens.names[name].light, `${name}: no light value`).toMatch(/^#[0-9a-f]{6}$/);
    }
  });
  it('every semantic name refers to a token name', () => {
    for (const [name, spec] of Object.entries(tokens.semantic)) expect(tokens.names, name).toHaveProperty([spec.dark]);
  });
});

describe('W2400 V2: one formula, two languages', () => {
  it('contrastRatio and the contrast census agree on five pairs', () => {
    const pairs: [string, string][] = [['slate-500', 'slate-800'], ['slate-600', 'slate-900'], ['white', 'sovereign'],
      ['aura', 'surface'], ['slate-400', 'slate-950']];
    const said = JSON.parse(python(['-c', 'import json, sys; sys.path.insert(0, "scripts"); import contrast_census as c; '
      + `t = json.load(open("docs/DESIGN_TOKENS.json", encoding="utf-8")); p = ${JSON.stringify(pairs)}; `
      + 'print(json.dumps([c.contrast_ratio(t["names"][a]["dark"], t["names"][b]["dark"]) for a, b in p]))'])) as number[];
    pairs.forEach(([a, b], i) => {
      const ts = contrastRatio(tokens.names[a].dark, tokens.names[b].dark);
      expect(said[i], `${a} on ${b}`).toBeCloseTo(ts, 10);
    });
    expect(contrastRatio(tokens.names['slate-500'].dark, tokens.names['slate-800'].dark).toFixed(2)).toBe('3.07');
    expect(contrastRatio(tokens.names['slate-600'].dark, tokens.names['slate-900'].dark).toFixed(2)).toBe('2.36');
  });
});

describe('W2400 V3: tokens.css is not stale', () => {
  it('equals a fresh render of docs/DESIGN_TOKENS.json', () => {
    const have = readFileSync(join(__dirname, 'tokens.css'), 'utf-8').replace(/\r\n/g, '\n');
    expect(have).toBe(python(['scripts/build_tokens.py', '--print']).replace(/\r\n/g, '\n'));
  });
});
