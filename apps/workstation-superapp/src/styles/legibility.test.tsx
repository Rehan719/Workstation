// W2402 (P11.6; merged round D02) - THE LEGIBILITY FLOOR AND REDUCED MOTION, without editing a page. V3: a label whose
// class names 9px is drawn at 0.75rem (12px at the default root size) with styles/legibility.css loaded, even after the
// size class's own rule (as Tailwind writes it); an uppercase label's tracking-widest is spaced at 0.06em. V4: the
// provider hands framer-motion reducedMotion="user", so a device that asks for reduced motion (matchMedia stood in) is
// followed; motion.css names every keyframe tailwind.config.js defines and the page transition.
import { render, screen } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const seenMotion: unknown[] = [];
vi.mock('framer-motion', async (orig) => {
  const real = await orig<typeof import('framer-motion')>();
  return { ...real, MotionConfig: (p: { reducedMotion?: string; children?: React.ReactNode }) => { seenMotion.push(p.reducedMotion); return <>{p.children}</>; } };
});
import { AdaptiveUIProvider } from '../components/AdaptiveUIProvider';

const css = (name: string) => readFileSync(join(__dirname, name), 'utf-8');
afterEach(() => { document.head.querySelectorAll('style[data-w2402]').forEach(s => s.remove()); vi.unstubAllGlobals(); });
function sheet(text: string) {
  const s = document.createElement('style');
  s.setAttribute('data-w2402', '');
  s.textContent = text;
  document.head.appendChild(s);
}

describe('W2402 V3: the 12px floor', () => {
  it('a 9px-class label is drawn at 0.75rem (12px) with legibility.css loaded, after the class\'s own rule', () => {
    sheet(css('legibility.css'));
    sheet('.text-\\[9px\\] { font-size: 9px; } .tracking-widest { letter-spacing: 0.1em; }');
    render(<div><span className="text-[9px] font-black uppercase tracking-widest">a made-up label</span>
      <span className="text-[9px]">plain</span><span className="text-[19px]">big</span></div>);
    const size = getComputedStyle(screen.getByText('a made-up label')).fontSize;
    expect(size).toBe('0.75rem');
    expect(parseFloat(size) * 16).toBe(12);
    expect(getComputedStyle(screen.getByText('plain')).fontSize).toBe('0.75rem');
    expect(getComputedStyle(screen.getByText('big')).fontSize).not.toBe('0.75rem');
    expect(getComputedStyle(screen.getByText('a made-up label')).letterSpacing).toBe('0.06em');
  });
  it('without legibility.css the same label is 9px (the floor is the stylesheet\'s, not the test\'s)', () => {
    sheet('.text-\\[9px\\] { font-size: 9px; }');
    render(<span className="text-[9px]">a made-up label</span>);
    expect(getComputedStyle(screen.getByText('a made-up label')).fontSize).toBe('9px');
  });
});

describe('W2402 V4: reduced motion', () => {
  it('under a device that asks for reduced motion, MotionConfig receives "user"', () => {
    window.matchMedia = vi.fn((q: string) => ({ matches: q.includes('reduce'), media: q, addEventListener: () => undefined,
      removeEventListener: () => undefined })) as unknown as typeof window.matchMedia;
    seenMotion.length = 0;
    render(<AdaptiveUIProvider><p>a made-up page</p></AdaptiveUIProvider>);
    expect(window.matchMedia('(prefers-reduced-motion: reduce)').matches).toBe(true);
    expect(seenMotion).toEqual(['user']);
    expect(screen.getByText('a made-up page')).toBeTruthy();
  });
  it('motion.css stops every keyframe tailwind.config.js defines, keeps the spinner and makes the page transition instant', () => {
    const cfg = readFileSync(join(__dirname, '..', '..', 'tailwind.config.js'), 'utf-8');
    const anim = /animation:\s*\{([\s\S]*?)\n\s*\},/.exec(cfg)![1];
    const names = [...anim.matchAll(/'([a-z-]+)':|\n\s*([a-z]+):/g)].map(m => m[1] || m[2]);
    expect(names.length).toBe(11);
    const motion = css('motion.css');
    const reduce = motion.slice(motion.indexOf('@media (prefers-reduced-motion: reduce)'));
    for (const n of names) expect(reduce, n).toContain(`.animate-${n},`);
    expect(reduce).toContain('.page-enter-active {\n    transition: none !important;');
    expect(reduce).toContain('.animate-spin {\n    animation-duration: 2s !important;');
  });
});
