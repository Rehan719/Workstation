// W1918 (P6.9 clause 1) - the scene module, rendered against a made-up scene description: the flat view and the text
// equivalent are always drawn; without WebGL the flat view stands and says why; the text equivalent is walked by the
// keyboard (every item a button Tab reaches, the arrow keys, Home and End move between them, Enter chooses); a reduced-
// motion preference is honoured.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Scene, type SceneDescription } from './Scene';

const SCENE: SceneDescription = {
  id: 'w1918-made-up', title: 'A made-up scene', summary: 'Three made-up objects.', viewBox: '0 0 200 160',
  objects: [
    { id: 'a', label: 'Made-up point A', says: 'what A says', kind: 'point', flat: { x: 20, y: 20 }, at: [0, 0, 0], emphasis: true },
    { id: 'b', label: 'Made-up point B', kind: 'point', flat: { x: 60, y: 60 }, at: [1, 0, 0] },
    { id: 'r', label: 'Made-up region', kind: 'region', flat: { x: 100, y: 80, rx: 20, ry: 10 }, at: [2, 0, 0] },
  ],
  stops: ['b', 'a'], label: 'placeholder figure (made-up label)',
};

describe('Scene: a flat view and a keyboard text equivalent, always (W1918)', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

  it('draws the flat view and the text equivalent without WebGL, and the keyboard reaches and chooses every item', async () => {
    render(<Scene scene={SCENE} />);
    expect(screen.getByTestId('scene-no-webgl').textContent).toContain('no 3D view');
    expect(screen.queryByTestId('scene-show-3d')).toBeNull();
    const flat = screen.getByTestId('scene-flat');
    expect(flat.querySelectorAll('[data-object]').length).toBe(3);
    expect(screen.getByTestId('scene-placeholder-label').textContent).toBe('placeholder figure (made-up label)');
    const items = screen.getAllByTestId('scene-item');
    expect(items.map(i => i.getAttribute('data-scene-item'))).toEqual(['b', 'a', 'r']);   // the stops first, in order
    expect(items[1].textContent).toBe('2. Made-up point A: what A says');
    for (const i of items) {                     // Tab reaches each: a button, in the page's order, none taken out of it
      expect(i.tagName).toBe('BUTTON');
      expect(i.tabIndex).toBe(0);
    }
    items[0].focus();
    fireEvent.keyDown(items[0], { key: 'ArrowDown' });
    expect(document.activeElement).toBe(items[1]);
    fireEvent.keyDown(items[1], { key: 'ArrowRight' });
    expect(document.activeElement).toBe(items[2]);
    fireEvent.keyDown(items[2], { key: 'ArrowDown' });
    expect(document.activeElement).toBe(items[2]);
    fireEvent.keyDown(items[2], { key: 'Home' });
    expect(document.activeElement).toBe(items[0]);
    fireEvent.keyDown(items[0], { key: 'End' });
    expect(document.activeElement).toBe(items[2]);
    fireEvent.keyDown(items[2], { key: 'ArrowUp' });
    expect(document.activeElement).toBe(items[1]);
    fireEvent.keyDown(items[1], { key: 'Enter' });
    await waitFor(() => expect(screen.getByTestId('scene-chosen').textContent).toBe('Chosen: Made-up point A. what A says'));
    expect(items[1].getAttribute('aria-current')).toBe('true');
    //  CHANGED ON PURPOSE (G144): the page draws the semantic name, so the test reads it
    expect(flat.querySelector('[data-object="a"]')?.getAttribute('class')).toContain('text-warn');
    expect(screen.getByTestId('scene').getAttribute('data-motion')).toBe('full');
  });

  it('offers the 3D view only where WebGL is, and keeps the flat view and the text equivalent with it', async () => {
    vi.stubGlobal('WebGLRenderingContext', function WebGLRenderingContext() { /* made-up */ });
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation((() => ({})) as never);
    render(<Scene scene={SCENE} />);
    expect(screen.queryByTestId('scene-no-webgl')).toBeNull();
    const show = screen.getByTestId('scene-show-3d');
    expect(show.getAttribute('aria-pressed')).toBe('false');
    expect(screen.queryByTestId('scene-3d')).toBeNull();          // drawn only when asked for
    fireEvent.click(show);
    await waitFor(() => expect(screen.getByTestId('scene-3d')).toBeTruthy());
    expect(screen.getByTestId('scene-flat')).toBeTruthy();
    expect(screen.getAllByTestId('scene-item').length).toBe(3);
  });

  it('honours a reduced-motion preference', () => {
    vi.stubGlobal('matchMedia', (q: string) => ({ matches: q.includes('reduce'), media: q, addEventListener() {}, removeEventListener() {} }));
    render(<Scene scene={SCENE} />);
    expect(screen.getByTestId('scene').getAttribute('data-motion')).toBe('reduced');
    expect(screen.getByTestId('scene-text-equivalent')).toBeTruthy();
  });
});
