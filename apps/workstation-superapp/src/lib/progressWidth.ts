/**
 * Maps a 0-100 percentage to a literal Tailwind width class, snapped to the
 * nearest 5%. Used for data-driven progress bars so callers never need an
 * inline `style={{ width: ... }}` — every class below is a literal string
 * Tailwind's content scanner can discover at build time.
 */
const WIDTH_CLASSES: Record<number, string> = {
  0: 'w-[0%]', 5: 'w-[5%]', 10: 'w-[10%]', 15: 'w-[15%]', 20: 'w-[20%]',
  25: 'w-[25%]', 30: 'w-[30%]', 35: 'w-[35%]', 40: 'w-[40%]', 45: 'w-[45%]',
  50: 'w-[50%]', 55: 'w-[55%]', 60: 'w-[60%]', 65: 'w-[65%]', 70: 'w-[70%]',
  75: 'w-[75%]', 80: 'w-[80%]', 85: 'w-[85%]', 90: 'w-[90%]', 95: 'w-[95%]',
  100: 'w-[100%]',
};

export function progressWidthClass(percent: number): string {
  const clamped = Math.max(0, Math.min(100, percent));
  const snapped = Math.round(clamped / 5) * 5;
  return WIDTH_CLASSES[snapped] ?? 'w-[0%]';
}

/**
 * Maps a pixel height to the nearest literal Tailwind height class from a
 * fixed set of steps (Tailwind's own 4px-multiple spacing scale), so a
 * draggable resize handle can adjust element height without ever using an
 * inline `style={{ height }}`.
 */
const HEIGHT_STEPS: { px: number; cls: string }[] = [
  { px: 80, cls: 'h-20' }, { px: 96, cls: 'h-24' }, { px: 112, cls: 'h-28' },
  { px: 128, cls: 'h-32' }, { px: 144, cls: 'h-36' }, { px: 160, cls: 'h-40' },
  { px: 176, cls: 'h-44' }, { px: 192, cls: 'h-48' }, { px: 208, cls: 'h-52' },
  { px: 224, cls: 'h-56' }, { px: 240, cls: 'h-60' }, { px: 256, cls: 'h-64' },
  { px: 288, cls: 'h-72' }, { px: 320, cls: 'h-80' }, { px: 384, cls: 'h-96' },
];

export function heightClass(px: number): string {
  const clamped = Math.max(HEIGHT_STEPS[0].px, Math.min(HEIGHT_STEPS[HEIGHT_STEPS.length - 1].px, px));
  let nearest = HEIGHT_STEPS[0];
  let bestDiff = Infinity;
  for (const step of HEIGHT_STEPS) {
    const diff = Math.abs(step.px - clamped);
    if (diff < bestDiff) {
      bestDiff = diff;
      nearest = step;
    }
  }
  return nearest.cls;
}

export const FOOTER_MIN_HEIGHT_PX = HEIGHT_STEPS[0].px;
export const FOOTER_MAX_HEIGHT_PX = HEIGHT_STEPS[HEIGHT_STEPS.length - 1].px;

/**
 * W2406 (merged round G12, D04; P11.12 clause 2) - THE ONE RIGHT DOCK'S WIDTH, as the person sets it with its handle
 * (pointer, arrow keys, Home and End): literal arbitrary-width classes in 16px steps from 288 to 560, so the dock is
 * never sized by an inline style. Until the person sets one, the dock draws its default from index.css's
 * `.ws-dock-default` (clamp(320px, (viewport - nav) x 0.382, 440px)); folded, it is the 56px rail.
 */
const DOCK_WIDTH_CLASSES: Record<number, string> = {
  288: 'w-[288px]', 304: 'w-[304px]', 320: 'w-[320px]', 336: 'w-[336px]', 352: 'w-[352px]', 368: 'w-[368px]',
  384: 'w-[384px]', 400: 'w-[400px]', 416: 'w-[416px]', 432: 'w-[432px]', 448: 'w-[448px]', 464: 'w-[464px]',
  480: 'w-[480px]', 496: 'w-[496px]', 512: 'w-[512px]', 528: 'w-[528px]', 544: 'w-[544px]', 560: 'w-[560px]',
};

export const DOCK_STEP_PX = 16;
export const DOCK_MIN_PX = 288;
export const DOCK_MAX_PX = 560;
export const DOCK_DEFAULT_PX = 384;      // where a keyboard resize starts when the default's width cannot be measured
export const DOCK_RAIL_PX = 56;

/** The nearest step at or inside the dock's bounds. */
export function dockWidthPx(px: number): number {
  const clamped = Math.max(DOCK_MIN_PX, Math.min(DOCK_MAX_PX, px));
  return DOCK_MIN_PX + Math.round((clamped - DOCK_MIN_PX) / DOCK_STEP_PX) * DOCK_STEP_PX;
}

export function dockWidthClass(px: number): string {
  return DOCK_WIDTH_CLASSES[dockWidthPx(px)] ?? 'w-[384px]';
}

/** The footer's next height step up (dir 1) or down (dir -1) from px, inside its bounds: its handle's arrow keys. */
export function footerStep(px: number, dir: 1 | -1): number {
  const now = HEIGHT_STEPS.findIndex(s => s.px >= px);
  const at = now < 0 ? HEIGHT_STEPS.length - 1 : now;
  const next = HEIGHT_STEPS[Math.max(0, Math.min(HEIGHT_STEPS.length - 1, at + dir))];
  return next.px;
}

/**
 * Same snapping idea as `heightClass`, but for a draggable column *width*
 * (the far-right Workstation dock) — literal `w-N` classes only.
 */
const WIDTH_PX_STEPS: { px: number; cls: string }[] = [
  { px: 56, cls: 'w-14' }, { px: 64, cls: 'w-16' }, { px: 80, cls: 'w-20' },
  { px: 96, cls: 'w-24' }, { px: 112, cls: 'w-28' }, { px: 128, cls: 'w-32' },
  { px: 144, cls: 'w-36' }, { px: 160, cls: 'w-40' }, { px: 176, cls: 'w-44' },
  { px: 192, cls: 'w-48' }, { px: 208, cls: 'w-52' }, { px: 224, cls: 'w-56' },
  { px: 240, cls: 'w-60' }, { px: 256, cls: 'w-64' }, { px: 288, cls: 'w-72' },
  { px: 320, cls: 'w-80' }, { px: 384, cls: 'w-96' },
];

export function widthPxClass(px: number): string {
  const clamped = Math.max(WIDTH_PX_STEPS[0].px, Math.min(WIDTH_PX_STEPS[WIDTH_PX_STEPS.length - 1].px, px));
  let nearest = WIDTH_PX_STEPS[0];
  let bestDiff = Infinity;
  for (const step of WIDTH_PX_STEPS) {
    const diff = Math.abs(step.px - clamped);
    if (diff < bestDiff) {
      bestDiff = diff;
      nearest = step;
    }
  }
  return nearest.cls;
}

export const RIGHT_DOCK_COLLAPSED_PX = WIDTH_PX_STEPS[0].px; // 56
export const RIGHT_DOCK_MIN_PX = 240;
export const RIGHT_DOCK_MAX_PX = 384;

/**
 * Maps a 0-100 percentage to a literal Tailwind *height*-percent class,
 * snapped to the nearest 5% — the `h-[X%]` sibling of `progressWidthClass`.
 * Used for real-time audio-amplitude bars so they never need inline styles.
 */
const HEIGHT_PERCENT_CLASSES: Record<number, string> = {
  0: 'h-[0%]', 5: 'h-[5%]', 10: 'h-[10%]', 15: 'h-[15%]', 20: 'h-[20%]',
  25: 'h-[25%]', 30: 'h-[30%]', 35: 'h-[35%]', 40: 'h-[40%]', 45: 'h-[45%]',
  50: 'h-[50%]', 55: 'h-[55%]', 60: 'h-[60%]', 65: 'h-[65%]', 70: 'h-[70%]',
  75: 'h-[75%]', 80: 'h-[80%]', 85: 'h-[85%]', 90: 'h-[90%]', 95: 'h-[95%]',
  100: 'h-[100%]',
};

export function heightPercentClass(percent: number): string {
  const clamped = Math.max(0, Math.min(100, percent));
  const snapped = Math.round(clamped / 5) * 5;
  return HEIGHT_PERCENT_CLASSES[snapped] ?? 'h-[0%]';
}
