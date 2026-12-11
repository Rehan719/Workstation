// W1976g (F06, part 7) - a saved cascade can be retired from the page, and the page asks first, naming what else the
// retirement touches (W508, FU-010). Rendered against the routes' own answers on a fresh store (NativeAI.fixture.json,
// W1242c/W1048's captures; NativeAI.saved.fixture.json, captured by w1976e_nativeai_capture.py: one made-up cascade
// defined, bound to no entity). Nothing is retired here: the confirmation is read and withdrawn.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './NativeAI.fixture.json';
import saved from './NativeAI.saved.fixture.json';
import { NativeAI } from './NativeAI';

type Answer = { status: number; body: unknown };
const answers = { ...captured.answers, ...saved.answers } as Record<string, Answer>;
const CASCADE = saved.answers['/api/v1/resources/swarm'].body.cascades[0] as { id: string; name: string; vsb_id?: string | null };

describe('NativeAI: a saved cascade is retired only after the page says what it touches (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('Retire asks first, naming the cascade and what else changes, and pressing it again withdraws the question', async () => {
    const asked: { url: string; method: string }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { method?: string }) => {
      const method = init?.method ?? 'GET';
      asked.push({ url, method });
      const a = method === 'GET' ? answers[url] : undefined;
      const r = a ?? { status: 404, body: { detail: `not served here: ${url}` } };
      return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
    }));
    render(<NativeAI />);
    await screen.findByText(CASCADE.name);
    await waitFor(() => expect(screen.getByTestId('cascade-delete').textContent).toBe('Retire'));
    fireEvent.click(screen.getByTestId('cascade-delete'));
    const confirm = await screen.findByTestId('cascade-delete-confirm');
    expect(CASCADE.vsb_id ?? null).toBeNull();
    expect(within(confirm).getByText((_, el) => el?.tagName === 'P' && el.textContent ===
      `Retire “${CASCADE.name}”? This cannot be undone. It is not bound to an entity, so nothing else changes.`)).toBeTruthy();
    fireEvent.click(screen.getByTestId('cascade-delete'));
    await waitFor(() => expect(screen.queryByTestId('cascade-delete-confirm')).toBeNull());
    expect(asked.filter(a => a.method === 'DELETE')).toEqual([]);
  });
});
