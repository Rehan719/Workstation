import React from 'react';

// W2404 (merged round D03, P11.8) - THE SHARED COMPONENTS ARE TYPED, DRAWN FROM TOKENS AND KEEP THEIR CALLERS.
// Button, Card and Badge take their element's own props (a test id, a title, an aria label, a handler: each is passed on
// to the element); `variant` and `color` keep every name a caller uses today (the guard's census of the importers'
// source decides the unions); a name outside them is drawn in the neutral style, and a development build says so in the
// console. Their classes are the token utilities (docs/DESIGN_TOKENS.json's semantic names: bg-accent, text-ink,
// border-subtle, text-unavailable ...); nothing scales on hover (motion that says nothing). The toast is the toaster's
// (./toaster.tsx: one live region); the states a page says are ./states.tsx's. The placeholder that called an action
// "Coming Soon" is gone: no page called it (W1033), and a control names what it does or is not drawn.

export { toast, Toaster, dismissToast, TOAST_MS } from './toaster';
export * from './states';
export type { UiIsTyped } from './noAny';   // G144 (P11.8): an exported component typed `any` fails tsc

const DEV = Boolean((import.meta as ImportMeta & { env?: { DEV?: boolean } }).env?.DEV);

/** said once per unknown name, in a development build only */
const warned = new Set<string>();
function warnUnknown(component: string, prop: string, value: string): void {
  const key = `${component}.${prop}.${value}`;
  if (!DEV || warned.has(key)) return;
  warned.add(key);
  console.warn(`${component}: ${prop} "${value}" is not one of its names; it is drawn in the neutral style.`);
}

//  FU-2239 (found by D02's appearance smoke) - a page's own colour class wins over the variant's. The variant's classes
//  and the page's were joined in one list, so a page asking for `bg-slate-900 text-aura` got whichever rule the
//  stylesheet emitted last (on the deep routes, words drawn in the colour of their own fill). A variant class is now
//  left out when the page's classes hold one of the same kind (a fill, a text colour or a border colour, at the same
//  state prefix such as hover:). A plain string join: no class-merging package.
const COLOUR_KINDS: Array<[string, RegExp]> = [
  ['bg', /^bg-(?!(?:none|fixed|local|scroll|repeat|no-repeat|repeat-x|repeat-y|cover|contain|auto|center|top|bottom|left|right|clip-\w+|origin-\w+|gradient-.+|blend-.+|opacity-.+)$)[a-z][\w-]*(?:\/\d+)?$/],
  ['text', /^text-(?!(?:xs|sm|base|lg|xl|left|right|center|justify|start|end|wrap|nowrap|balance|pretty|clip|ellipsis|opacity-.+)$)(?!\d)[a-z][\w-]*(?:\/\d+)?$/],
  ['border', /^border-(?!(?:0|2|4|8|x|y|t|r|b|l|s|e|solid|dashed|dotted|double|none|hidden|collapse|separate|opacity-.+)(?:-|$))[a-z][\w-]*(?:\/\d+)?$/],
];

function colourKind(cls: string): string | null {
  const at = cls.lastIndexOf(':');
  const base = cls.slice(at + 1);
  for (const [kind, re] of COLOUR_KINDS) if (re.test(base)) return cls.slice(0, at + 1) + kind;
  return null;
}

/** the component's own classes, less any colour of a kind the page's classes set, then the page's classes */
export function joinClasses(own: string, given: string = ''): string {
  const taken = new Set(given.split(/\s+/).map(colourKind).filter((k): k is string => k !== null));
  const kept = own.split(/\s+/).filter(c => c && !taken.has(colourKind(c) ?? ''));
  return [...kept, ...given.split(/\s+/).filter(Boolean)].join(' ');
}

export const BUTTON_VARIANTS = {
  primary: 'bg-accent text-accent-ink hover:bg-aura/90',
  secondary: 'bg-surface-raised text-ink hover:bg-slate-700',
  outline: 'border border-strong text-ink-muted hover:text-ink hover:border-aura',
  ghost: 'bg-transparent text-ink-muted hover:text-ink',
} as const;
export type ButtonVariant = keyof typeof BUTTON_VARIANTS;
const BUTTON_NEUTRAL = 'border border-strong text-ink';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
}

export const Button = ({ children, variant = 'primary', className = '', type = 'button', ...props }: ButtonProps) => {
  const own = BUTTON_VARIANTS[variant as ButtonVariant];
  if (own === undefined) warnUnknown('Button', 'variant', String(variant));
  return (
    <button
      type={type}
      className={joinClasses(`px-6 py-3 rounded-xl font-bold transition-colors flex items-center gap-2 ${own ?? BUTTON_NEUTRAL}`, className)}
      {...props}
    >
      {children}
    </button>
  );
};

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {}

//  REVIEW 1 OF D03 - A CARD DRAWS AS IT DID. Joining a page's tint in place of the card's own surface (the Button's rule,
//  FU-2239) changed some forty tinted cards (bg-aura/5, bg-highlight/5 ...) from the surface the stylesheet drew to the bare tint,
//  and the appearance smoke measured words on two of them falling below 4.5:1 in light. So the card keeps its own classes,
//  the base's (slate-900 and slate-800, whose token values are the surface's and the raised surface's), with the page's
//  after them, as before the round; moving cards to the semantic names goes with the page waves, each tinted card's
//  words measured there.
export const Card = ({ children, className = '', ...props }: CardProps) => (
  <div className={`p-8 rounded-3xl bg-slate-900/40 border border-slate-800 backdrop-blur-sm ${className}`.trim()} {...props}>
    {children}
  </div>
);

//  each colour name in use, drawn by its status token: aura -> accent, highlight -> warn, vital -> danger,
//  emerald-500 -> ok, slate (and the two slate shades two pages pass) -> unavailable; sovereign keeps the ink
export const BADGE_COLORS = {
  aura: 'bg-aura/10 text-accent border-aura/20',
  highlight: 'bg-amber-400/10 text-warn border-amber-400/20',
  vital: 'bg-vital/10 text-danger border-vital/20',
  sovereign: 'bg-sovereign/10 text-ink border-sovereign/20',
  'emerald-500': 'bg-emerald-400/5 text-ok border-emerald-400/20',
  //  W460 - a neutral colour for "not evaluated / unavailable" (unknown colours used to fall back to aura)
  slate: 'bg-surface-raised/60 text-unavailable border-slate-700',
  'slate-500': 'bg-surface-raised/60 text-unavailable border-slate-700',
  'slate-800': 'bg-surface-raised/60 text-unavailable border-slate-700',
} as const;
export type BadgeColor = keyof typeof BADGE_COLORS;

//  the one variant two pages give a badge: its outline only (the page's own colour classes draw the rest)
export const BADGE_VARIANTS = {
  outline: 'bg-transparent',
} as const;
export type BadgeVariant = keyof typeof BADGE_VARIANTS;

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  //  a name outside BadgeColor is drawn neutral and said in the console (a page may compute its colour as a string)
  color?: BadgeColor | (string & {});
  variant?: BadgeVariant;
}

// W493 (refutation) - Badge accepted only children/color/className, so a `title` passed for
// disclosure (six domain hubs did) was silently DROPPED and never reached the DOM. A component
// that swallows a prop makes every caller's disclosure invisible.
export const Badge = ({ children, color = 'aura', variant, className = '', title, ...rest }: BadgeProps) => {
  const own = BADGE_COLORS[color as BadgeColor];
  if (own === undefined) warnUnknown('Badge', 'color', String(color));
  const shape = variant === undefined ? '' : BADGE_VARIANTS[variant as BadgeVariant];
  if (shape === undefined) warnUnknown('Badge', 'variant', String(variant));
  return (
    <span title={title} {...rest}
          className={joinClasses(joinClasses(`px-3 py-1 rounded-full text-xs font-black uppercase tracking-widest border ${own ?? BADGE_COLORS.slate}`, shape ?? ''), className)}>
      {children}
    </span>
  );
};

export interface FlowNodeProps<T> {
  data: T;
}

export const ModuleNode = ({ data }: FlowNodeProps<{ type: React.ReactNode; label: React.ReactNode }>) => (
  <div className="p-5 rounded-2xl bg-overlay border-2 border-slate-900 shadow-2xl min-w-36">
    <p className="text-xs font-black text-ink-muted uppercase tracking-widest mb-1">{data.type}</p>
    <p className="text-sm font-black text-ink uppercase">{data.label}</p>
  </div>
);

export const RecombinerNode = ({ data }: FlowNodeProps<{ strategy: React.ReactNode }>) => (
  <div className="p-6 rounded-full bg-aura/5 border-2 border-aura border-dashed flex items-center justify-center w-32 h-32 shadow-xl shadow-aura/10">
    <p className="text-xs font-black text-accent uppercase tracking-widest">{data.strategy}</p>
  </div>
);

export * from './CommandCenter';
export * from './AvatarPlaceholder';
export * from './RealmSelector';
//  G73 (FU-2912): the primitives A2UI's catalogue draws through (a2ui_rules.json `packages/ui:<Export>`)
export * from './primitives';
