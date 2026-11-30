// W1908 (P6.4 clause 3) - the learner's own portion plan as a file, rendered against made-up answers in the routes'
// shapes. An imported file that names a teacher is sent as the learner chose it; the page shows the server's "imported
// by you" and the field it dropped, and never the teacher's name. A file over the bound is refused here and not sent.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { PlanFile } from './PlanFile';

const BASE = '/api/v1/qep/memorisation/plan/w1908-made-up';
const TEACHER = 'Made-up Teacher Name';
const FILE = { format: 'qep-portion-plan', version: 1, portions: [{ track: 'new_lesson', unit: 'page', start: 2, end: 3, teacher: TEACHER }] };
const KEPT = {
  imported_said: 'imported by you', imported_basis: 'made-up basis', imported_at: '2026-11-30T00:00:00Z',
  portions: [{ track: 'new_lesson', unit: 'page', start: 2, end: 3 }], dropped: ['portions[0].teacher'],
};

function serve(importAnswer: { status: number; body: object }) {
  const sent: { url: string; method: string; body: string | undefined }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, method: String(init?.method ?? 'GET'), body: init?.body as string | undefined });
    const a = url === `${BASE}/imported` ? { status: 200, body: { plan: null } }
      : url === `${BASE}/import` ? importAnswer : { status: 404, body: { detail: 'not served' } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}
const choose = (text: string) => {
  const f = new File([text], 'plan.json', { type: 'application/json' });
  if (typeof (f as File & { text?: unknown }).text !== 'function') Object.defineProperty(f, 'text', { value: async () => text });
  fireEvent.change(screen.getByTestId('plan-import'), { target: { files: [f] } });
};

describe('PlanFile: export and import of the learner own plan, never a teacher (W1908)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('sends the chosen file, shows imported by you and the dropped field, and never the teacher name', async () => {
    const sent = serve({ status: 200, body: { plan: KEPT, dropped: [{ field: 'portions[0].teacher', why: 'made-up why' }] } });
    render(<PlanFile uid="w1908-made-up" mostBytes={16384} />);
    choose(JSON.stringify(FILE));
    await waitFor(() => expect(screen.getByTestId('plan-kept-said').textContent).toBe('imported by you'));
    expect(screen.getByTestId('plan-dropped').textContent).toContain('portions[0].teacher: made-up why');
    const post = sent.find(s => s.url === `${BASE}/import`);
    expect(post?.method).toBe('POST');
    expect(JSON.parse(String(post?.body))).toEqual(FILE);
    expect(document.body.textContent).not.toContain(TEACHER);
  });

  it('refuses a file over the bound here and sends nothing', async () => {
    const sent = serve({ status: 200, body: {} });
    render(<PlanFile uid="w1908-made-up" mostBytes={64} />);
    choose(JSON.stringify({ ...FILE, pad: 'x'.repeat(200) }));
    await waitFor(() => expect(screen.getByTestId('plan-message').textContent).toBe('Nothing was kept: a plan file is at most 64 bytes.'));
    expect(sent.some(s => s.url === `${BASE}/import`)).toBe(false);
  });

  it('says the server refusal of an invalid portion', async () => {
    serve({ status: 422, body: { detail: 'Nothing was kept: portion 1: made-up problem' } });
    render(<PlanFile uid="w1908-made-up" mostBytes={16384} />);
    choose(JSON.stringify(FILE));
    await waitFor(() => expect(screen.getByTestId('plan-message').textContent).toContain('Nothing was kept: portion 1: made-up problem'));
    expect(screen.queryByTestId('plan-kept')).toBeNull();
  });
});
