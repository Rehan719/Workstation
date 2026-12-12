import containerQueries from '@tailwindcss/container-queries';
import { readFileSync } from 'node:fs';

//  W2400 (P11.2) - EVERY COLOUR THE TREE DRAWS IS A VARIABLE FROM ONE TOKEN FILE. docs/DESIGN_TOKENS.json names each
//  colour the tree uses (scripts/appearance_census.py); src/styles/tokens.css (scripts/build_tokens.py) declares each as
//  its rgb channels, and here each used name draws `rgb(var(--ws-<name>) / <alpha-value>)`, so every opacity modifier
//  keeps working and the dark values are Tailwind's own (or the base config's for the five names it added). A palette
//  name the tree does not use keeps Tailwind's default. The semantic utilities (bg-canvas, text-ink-muted,
//  border-strong ...) are added beside them; high contrast (index.css) stays above every theme.
const tokens = JSON.parse(readFileSync(new URL('../../docs/DESIGN_TOKENS.json', import.meta.url), 'utf-8'));
const variable = (name, alpha) => `rgb(var(--ws-${name}) / ${alpha ?? '<alpha-value>'})`;
const colors = {};
for (const name of Object.keys(tokens.names)) {
  const shade = /^([a-z]+)-(\d+)$/.exec(name);
  if (shade) (colors[shade[1]] ??= {})[shade[2]] = variable(name);
  else colors[name] = variable(name);
}
//  the base config's `border` colour (white at 10%) is the semantic border-subtle
colors.border = variable('border-subtle', tokens.semantic['border-subtle'].alpha);
const semantic = { textColor: {}, backgroundColor: {}, borderColor: {}, ringColor: {}, outlineColor: {} };
const ROLE = { text: 'textColor', bg: 'backgroundColor', border: 'borderColor', ring: 'ringColor', outline: 'outlineColor' };
//  Tailwind's own default ring colour is blue-500 at 50%; a variable is not a colour it can parse, so without this the
//  preflight would fall back to another blue (found by diffing the built CSS against the base's)
semantic.ringColor.DEFAULT = ({ opacityValue }) => `rgb(var(--ws-blue-500) / ${opacityValue ?? 1})`;
//  W2402 (P11.5) - THE TEXT ROLE. A name with a text split draws text-<name> from --ws-<name>-text (its fills and
//  borders keep --ws-<name>), and one with an opacity floor draws text-<name>/<alpha> at no less than
//  --ws-<name>-text-floor; scripts/contrast_census.py computes every pair the same way. Each is listed in
//  docs/DESIGN_TOKENS.json (names.<name>.text) and rendered into tokens.css by scripts/build_tokens.py.
const textRole = (name, split) => {
  const v = split.dark || split.light ? `--ws-${name}-text` : `--ws-${name}`;
  const floored = Object.values(split.alpha_floor || {}).some(Boolean);
  return ({ opacityValue }) => {
    if (opacityValue === undefined) return `rgb(var(${v}))`;
    if (floored && /^(?:0|0?\.\d+)$/.test(String(opacityValue))) return `rgb(var(${v}) / max(${opacityValue}, var(--ws-${name}-text-floor)))`;
    return `rgb(var(${v}) / ${opacityValue})`;
  };
};
for (const [name, spec] of Object.entries(tokens.names)) {
  if (!spec.text) continue;
  const shade = /^([a-z]+)-(\d+)$/.exec(name);
  if (shade) (semantic.textColor[shade[1]] ??= {})[shade[2]] = textRole(name, spec.text);
  else semantic.textColor[name] = textRole(name, spec.text);
}
for (const [name, spec] of Object.entries(tokens.semantic)) {
  if (name in tokens.names) continue;   // surface: the config's own name already draws it
  for (const role of spec.roles) {
    semantic[ROLE[role]][role === 'border' ? name.replace(/^border-/, '') : name] = variable(name, spec.alpha);
  }
  //  W2408 (merged round G12, D06) - a semantic text utility draws its name's text value (--ws-<name>-text, which
  //  scripts/build_tokens.py points at the referenced name's text split), as text-<name> does
  if (spec.roles.includes('text')) semantic.textColor[name] = variable(`${name}-text`, spec.alpha);
}

/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
    "../../packages/ui/src/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      //  sovereign (deep space blue), aura (neural cyan), highlight (luminous amber), vital (kinetic red), surface:
      //  their values are in docs/DESIGN_TOKENS.json
      colors,
      ...semantic,
      //  W2405 (merged round D03, P11.10) - ONE TYPE SCALE AND FONT STACKS THAT NAME ONLY FONTS THAT LOAD. The stacks
      //  named Inter, SF Pro Display, JetBrains Mono and Cal Sans, and no page loads any of them (index.html links no
      //  font, and no font file ships): every page fell to whatever the device had. The stacks are now the system's own
      //  (docs/DESIGN_TOKENS.json type.fonts), so what is named is what is drawn; no font is fetched from any host.
      //  `display` is gone (its one user, index.css .neon-text, falls to sans). The sizes keep Tailwind's names, so pages
      //  keep text-sm and the rest; each size's line height and the reading measure (max-w-measure) are the token file's.
      fontFamily: tokens.type.fonts,
      fontSize: Object.fromEntries(Object.entries(tokens.type.sizes).map(
        ([name, size]) => [name, [size, { lineHeight: tokens.type.line_heights[tokens.type.size_line_height[name]] }]])),
      lineHeight: tokens.type.line_heights,
      maxWidth: { measure: tokens.type.measure },
      animation: {
        'ping-slow': 'ping 3s cubic-bezier(0, 0, 0.2, 1) infinite',
        'pulse-subtle': 'pulse 4s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'float': 'float 6s ease-in-out infinite',
        'avatar-blink': 'avatar-blink 4.5s ease-in-out infinite',
        'avatar-breathe': 'avatar-breathe 3.2s ease-in-out infinite',
        'avatar-talk': 'avatar-talk 0.32s ease-in-out infinite',
        'avatar-look': 'avatar-look 9s ease-in-out infinite',
        'avatar-sway': 'avatar-sway 5.5s ease-in-out infinite',
        'avatar-drift': 'avatar-drift 7s ease-in-out infinite',
        'avatar-brow': 'avatar-brow 6.5s ease-in-out infinite',
        'eq-bar': 'eq-bar 0.8s ease-in-out infinite',
      },
      keyframes: {
        float: {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-20px)' },
        },
        'avatar-blink': {
          '0%, 88%, 100%': { transform: 'scaleY(1)' },
          '94%': { transform: 'scaleY(0.08)' },
        },
        'avatar-breathe': {
          '0%, 100%': { transform: 'scaleY(1) translateY(0)' },
          '50%': { transform: 'scaleY(1.035) translateY(-0.5px)' },
        },
        'avatar-talk': {
          '0%, 100%': { transform: 'scaleY(0.35)' },
          '50%': { transform: 'scaleY(1)' },
        },
        'avatar-look': {
          '0%, 12%, 100%': { transform: 'translateX(0)' },
          '20%, 32%': { transform: 'translateX(1.4px)' },
          '45%, 57%': { transform: 'translateX(-1.4px)' },
          '70%, 100%': { transform: 'translateX(0)' },
        },
        'avatar-sway': {
          '0%, 100%': { transform: 'rotate(0deg)' },
          '50%': { transform: 'rotate(1.2deg)' },
        },
        'avatar-drift': {
          '0%, 100%': { transform: 'scale(1) translateY(0)', opacity: '0.25' },
          '50%': { transform: 'scale(1.08) translateY(-2px)', opacity: '0.4' },
        },
        'eq-bar': {
          '0%, 100%': { transform: 'scaleY(0.3)' },
          '50%': { transform: 'scaleY(1)' },
        },
        'avatar-brow': {
          '0%, 70%, 100%': { transform: 'translateY(0)' },
          '78%, 86%': { transform: 'translateY(-0.6px)' },
        },
      },
      backgroundImage: {
        'gradient-radial': 'radial-gradient(var(--tw-gradient-stops))',
        'aura-glow': 'radial-gradient(circle at 50% 50%, rgb(var(--ws-aura) / 0.1) 0%, transparent 70%)',
      }
    },
  },
  plugins: [containerQueries],
}
