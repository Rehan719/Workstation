// Merged round G22 (W3318, W3319, W3320) - AN A2UI SURFACE IS DRAWN ONLY FROM THE CATALOGUE, INSIDE THE PAGE'S FRAME.
// The legs: every catalogue component draws its semantic element (name and role); the frame's band can't be hidden;
// a generated surface says so; a refused surface draws the static fallback; a data-model update is validated again; a
// button's words are the registry's label (a generated hint only as secondary text); an image is this origin's own file
// with no referrer; on a trusted page or inside a trusted shell nothing is drawn; and the keyboard legs (D05): focus
// order is the tree's (no positive tabindex), every interactive control at least 24 by 24 by its classes and never
// without the focus ring, tabs move by arrows (mirrored in right to left), the frame carries the direction.
import { fireEvent, render, screen } from '@testing-library/react';
import React from 'react';
import { describe, expect, it, vi } from 'vitest';
import { RULES, type A2UISurfaceSpec } from '@workstation/ui/catalogue';
import { A2UISurface, TARGET } from './A2UISurface';

const ALL: A2UISurfaceSpec = {
  version: '1.0', surfaceId: 'all', root: 'r',
  components: [
    { id: 'r', component: 'Column', children: ['h', 't', 'img', 'l', 'c', 'row', 'tabs', 'b', 'tf', 'cb', 'sel', 'df', 'dv', 'ch'] },
    { id: 'h', component: 'Heading', level: '2', text: 'A heading' },
    { id: 't', component: 'Text', tone: 'muted', text: { path: '/line' } },
    { id: 'img', component: 'Image', dataId: 'brand.mark', alt: 'The mark' },
    { id: 'l', component: 'List', ordered: true, children: ['l1'] },
    { id: 'l1', component: 'Text', text: 'First item' },
    { id: 'c', component: 'Card', title: 'A card', children: ['c1'] },
    { id: 'c1', component: 'Text', text: 'Inside the card' },
    { id: 'row', component: 'Row', gap: 'small', children: ['r1'] },
    { id: 'r1', component: 'Text', text: 'In a row' },
    { id: 'tabs', component: 'Tabs', children: ['tab1', 'tab2'] },
    { id: 'tab1', component: 'Tab', title: 'One', children: ['tab1t'] },
    { id: 'tab1t', component: 'Text', text: 'Panel one' },
    { id: 'tab2', component: 'Tab', title: 'Two', children: ['tab2t'] },
    { id: 'tab2t', component: 'Text', text: 'Panel two' },
    { id: 'b', component: 'Button', action: 'open.projects', hint: 'Where your projects are' },
    { id: 'tf', component: 'TextField', name: 'topic', caption: 'Topic' },
    { id: 'cb', component: 'CheckBox', name: 'keep', caption: 'Keep it' },
    { id: 'sel', component: 'Select', name: 'size', caption: 'Size', options: ['Small', 'Large'] },
    { id: 'df', component: 'DateField', name: 'when', caption: 'When' },
    { id: 'dv', component: 'Divider' },
    { id: 'ch', component: 'Chart', title: 'Tasks', kind: 'bar', series: { path: '/s' } },
  ],
  dataModel: { line: 'Bound from the data model', s: [{ label: 'Mon', value: 3 }, { label: 'Tue', value: 5 }] },
};

const draw = (props: Partial<React.ComponentProps<typeof A2UISurface>> = {}) =>
  render(<A2UISurface surface={ALL} route="/composed" {...props} />);

describe('A2UISurface (merged round G22)', () => {
  it('draws every catalogue component by its semantic element, inside the frame with its band', async () => {
    const { container } = draw();
    expect(await screen.findByText('A heading')).toBeTruthy();
    expect(screen.getByRole('heading', { level: 2, name: 'A heading' })).toBeTruthy();
    expect(screen.getByText('Bound from the data model')).toBeTruthy();
    expect(screen.getByRole('img', { name: 'The mark' })).toBeTruthy();
    expect(screen.getByRole('list')).toBeTruthy();
    expect(screen.getByRole('tablist')).toBeTruthy();
    expect(screen.getByRole('textbox', { name: 'Topic' })).toBeTruthy();
    expect(screen.getByRole('checkbox', { name: 'Keep it' })).toBeTruthy();
    expect(screen.getByRole('combobox', { name: 'Size' })).toBeTruthy();
    expect(screen.getByLabelText('When')).toBeTruthy();
    expect(screen.getByRole('separator')).toBeTruthy();
    expect(container.querySelector('[data-a2ui="Chart"] figure')).toBeTruthy();
    const drawn = new Set([...container.querySelectorAll('[data-a2ui]')].map(e => e.getAttribute('data-a2ui')));
    for (const name of Object.keys(RULES.components).filter(n => n !== 'Tab')) expect(drawn.has(name)).toBe(true);
    expect(screen.getByText(RULES.generation.band)).toBeTruthy();
    expect(container.querySelector('[data-a2ui-generated]')).toBeNull();
  });

  it('a button says the registry label; a generated hint is secondary text; pressing it asks where it leads', async () => {
    const onAction = vi.fn();
    draw({ onAction });
    const b = await screen.findByRole('button', { name: RULES.actions['open.projects'].label });
    expect(screen.getByText('Where your projects are').tagName).toBe('SPAN');
    fireEvent.click(b);
    expect(onAction).toHaveBeenCalledWith('open.projects');
  });

  it('a generated surface says AI-generated beside the band', async () => {
    const { container } = draw({ generated: true });
    expect(await screen.findByText('AI-generated')).toBeTruthy();
    expect(screen.getByText(RULES.generation.label)).toBeTruthy();
    expect(container.querySelector('[data-a2ui-frame] [data-a2ui-band]')).toBeTruthy();
  });

  it('an image is this origin\'s own file with no referrer', async () => {
    draw();
    const img = await screen.findByRole('img', { name: 'The mark' });
    expect(img.getAttribute('src')).toBe(RULES.images['brand.mark'].file);
    expect(img.getAttribute('referrerpolicy')).toBe('no-referrer');
  });

  it('a refused surface draws the static fallback: an unknown component, an approval surface, a URL button', async () => {
    const bad: Array<[string, A2UISurfaceSpec]> = [
      ['unknown', { ...ALL, components: [{ id: 'r', component: 'Marquee' }] }],
      ['approve', { version: '1.0', root: 'r', components: [{ id: 'r', component: 'Text', text: 'Approve payment' }], dataModel: {} }],
      ['url', { version: '1.0', root: 'r', components: [{ id: 'r', component: 'Button', action: 'open.projects', href: 'https://x.invalid' }], dataModel: {} }],
      ['trusted action', { version: '1.0', root: 'r', components: [{ id: 'r', component: 'Button', action: 'wallet.pay' }], dataModel: {} }],
    ];
    for (const [, s] of bad) {
      const { container, unmount } = render(<A2UISurface surface={s} route="/composed" fallback={<p>The page's own view</p>} />);
      expect(await screen.findByText("The page's own view")).toBeTruthy();
      expect(container.querySelector('[data-a2ui-tree]')).toBeNull();
      expect(container.querySelector('[data-a2ui-fallback]')).toBeTruthy();
      unmount();
    }
  });

  it('a data-model update is validated again: one that makes the surface approval-like is refused', async () => {
    const { container, rerender } = draw();
    expect(await screen.findByText('Bound from the data model')).toBeTruthy();
    rerender(<A2UISurface surface={ALL} route="/composed" dataModel={{ ...ALL.dataModel, line: 'Sign to release the funds' }} />);
    expect(await screen.findByTestId('a2ui-fallback-why')).toBeTruthy();
    expect(container.querySelector('[data-a2ui-tree]')).toBeNull();
    expect(screen.queryByText('Sign to release the funds')).toBeNull();
  });

  it('on a trusted page, or inside a trusted shell, nothing is drawn', async () => {
    const { container, unmount } = render(<A2UISurface surface={ALL} route="/wallet" />);
    expect(await screen.findByTestId('a2ui-fallback-why')).toBeTruthy();
    expect(container.querySelector('[data-a2ui-tree]')).toBeNull();
    unmount();
    const shell = render(<div data-trusted-shell=""><A2UISurface surface={ALL} route="/composed" /></div>);
    expect(await screen.findByTestId('a2ui-fallback-why')).toBeTruthy();
    expect(shell.container.querySelector('[data-a2ui-tree]')).toBeNull();
  });

  it('keyboard: focus order is the tree\'s, every control is at least 24 by 24 and keeps the focus ring', async () => {
    const { container } = draw();
    await screen.findByText('A heading');
    const controls = [...container.querySelectorAll<HTMLElement>('[data-a2ui-control]')];
    expect(new Set(controls.map(c => c.getAttribute('data-a2ui-control')))).toEqual(
      new Set(Object.entries(RULES.components).filter(([, c]) => c.interactive).map(([n]) => n)));
    for (const c of controls) {
      for (const cls of TARGET.split(' ')) expect(c.className).toContain(cls);
      expect(c.className).not.toMatch(/(?:^|\s)(?:outline-none|focus:outline-none|focus-visible:outline-none)(?:\s|$)/);
      expect(Number(c.getAttribute('tabindex') ?? '0')).toBeLessThanOrEqual(0);
    }
    expect(container.querySelectorAll('[tabindex]:not([tabindex="0"]):not([tabindex="-1"])').length).toBe(0);
  });

  it('tabs move by arrows, mirrored in right to left; the frame carries the direction', async () => {
    const { container, unmount } = draw();
    const one = await screen.findByRole('tab', { name: 'One' });
    fireEvent.keyDown(one, { key: 'ArrowRight' });
    expect(screen.getByRole('tab', { name: 'Two' }).getAttribute('aria-selected')).toBe('true');
    expect(container.querySelector('[data-a2ui-frame]')?.getAttribute('dir')).toBe('ltr');
    unmount();
    const rtl = draw({ direction: 'rtl' });
    const one2 = await screen.findByRole('tab', { name: 'One' });
    fireEvent.keyDown(one2, { key: 'ArrowLeft' });
    expect(screen.getByRole('tab', { name: 'Two' }).getAttribute('aria-selected')).toBe('true');
    expect(rtl.container.querySelector('[data-a2ui-frame]')?.getAttribute('dir')).toBe('rtl');
  });
});
