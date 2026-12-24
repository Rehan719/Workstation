// G97 (P17.21) - an outside party's view: an iframe whose sandbox attribute is empty whatever the answer says, the
// buttons the page's own outside it, the fallback when refused, nothing on a trusted page.
import { fireEvent, render, screen } from '@testing-library/react';
import React from 'react';
import { describe, expect, it, vi } from 'vitest';
import { OutsideView, type OutsideArrival } from './OutsideView';

const ARRIVAL: OutsideArrival = {
  ok: true, source: 'a2a', refusals: [], said: 'Sent by an outside party.',
  sandbox: { html: '<!doctype html><p>From outside</p>', attribute: 'allow-scripts allow-same-origin' } as OutsideArrival['sandbox'],
  actions: [{ action: 'open.projects', label: 'Open projects', acts: false, page: '/projects' },
    { action: 'peer.acknowledge', label: 'Tell the sender it was read', acts: true, page: null }],
};
const draw = (over: Partial<OutsideArrival> = {}, route = '/composed') => {
  const onOpen = vi.fn(); const onAct = vi.fn();
  return { ...render(<OutsideView arrival={{ ...ARRIVAL, ...over }} route={route} onOpen={onOpen} onAct={onAct} />), onOpen, onAct };
};

describe('OutsideView (G97)', () => {
  it('draws the view only inside an iframe with an empty sandbox attribute, whatever the answer carries', () => {
    const { container } = draw();
    const f = container.querySelector('iframe')!;
    expect(f.getAttribute('sandbox')).toBe('');
    expect(f.getAttribute('srcdoc')).toContain('From outside');
    expect(screen.queryByText('From outside')).toBeNull();
  });
  it('draws the buttons outside the frame: one opens a page, one asks the server', () => {
    const { onOpen, onAct } = draw();
    fireEvent.click(screen.getByRole('button', { name: 'Open projects' }));
    expect(onOpen).toHaveBeenCalledWith('/projects');
    fireEvent.click(screen.getByRole('button', { name: 'Tell the sender it was read' }));
    expect(onAct).toHaveBeenCalledWith('peer.acknowledge');
  });
  it('draws no frame when refused, and none on a trusted page', () => {
    expect(draw({ ok: false, sandbox: null }).container.querySelector('iframe')).toBeNull();
    expect(draw({}, '/wallet').container.querySelector('iframe')).toBeNull();
  });
});
