// W1255 — a deliverable opened on the Deliverables page is rendered as formatted text, through the shared renderer.
//
// The Owner's live test of 2026-11-27 found an opened deliverable printed as raw markdown ("## Executive Summary",
// "- term"): the page set its content in a <pre> as it came. It is rendered by components/RichText.tsx now. This
// mounts the real page against the deliverable the routes composed on a fresh store with no model
// (Deliverables.fixture.json, W989's capture): its section headings are headings and no marker is left.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { RichText } from '../components/RichText';
import captured from './Deliverables.fixture.json';
import { Deliverables } from './Deliverables';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const one = captured.one;

//  the text as the shared renderer shows it, read off a render of its own
const shownOf = (text: string) => {
  const r = render(<RichText text={text} />);
  const said = r.container.textContent ?? '';
  r.unmount();
  return said;
};

function serve() {
  const base: Record<string, Reply> = {
    '/api/v1/deliverables': ok(captured.list), '/api/v1/deliverables/types': ok(captured.types),
    '/api/v1/deliverables/output-formats': ok(captured.formats), [`/api/v1/deliverables/${one.id}`]: ok(one),
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = base[url] ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
}

describe('Deliverables, an opened deliverable rendered as formatted text', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('renders the deliverable\'s section headings and lists, with no markdown marker left', async () => {
    serve();
    render(<Deliverables />);
    fireEvent.click(await screen.findByRole('button', { name: new RegExp(one.title) }));
    const want = shownOf(one.content);
    await waitFor(() => expect(screen.getByTestId('deliverable-content').textContent).toBe(want));
    const box = screen.getByTestId('deliverable-content');
    expect(within(box).getAllByRole('heading').map(h => h.textContent)).toEqual(
      one.content.split('\n').filter(l => /^#{1,6} /.test(l)).map(l => l.replace(/^#{1,6} +/, '')));
    expect(box.textContent).not.toContain('##');
    expect(box.tagName).not.toBe('PRE');
    for (const el of box.querySelectorAll('p, li, h3, h4, h5, h6')) expect(el.textContent?.startsWith('- ')).toBe(false);
  });
});
