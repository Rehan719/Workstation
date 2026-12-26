// W2014 (P7.12 clause 2) - the commission trace, rendered against the routes' own answers (CommissionTrace.fixture.json,
// captured by scripts/round_tools/captures/w2014_capture.py on a fresh store, sign-in off: two platform commissions, one
// with a Change Control record, a job of its own, a sandbox result and a package; one with nothing behind it).
// Each part says its label as the route gave it (measured, or not available with the server's why); "landed" is never
// shown as done; a session that is not an administrator's is shown nothing and reads no commission.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './CommissionTrace.fixture.json';
import { COMMISSIONS, CommissionTrace, draftsUrl, entityJobUrl, traceUrl } from './CommissionTrace';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const ME = '/api/v1/auth/me';
const one = captured.trace.trace.commission_id;
const two = captured.trace_bare.trace.commission_id;

function serve(me: Reply = ok({ auth_enabled: false })) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    const base: Record<string, Reply> = {
      [ME]: me, [COMMISSIONS]: ok(captured.list), [traceUrl(one)]: ok(captured.trace), [traceUrl(two)]: ok(captured.trace_bare),
    };
    const r = base[url] ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return asked;
}

const text = (id: string) => screen.getByTestId(id).textContent ?? '';

describe('CommissionTrace, rendered against the commission routes\' own answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('W2014 each part of the chain carries its label, and landed is the chain\'s, never done here', async () => {
    serve();
    render(<CommissionTrace />);
    await waitFor(() => screen.getByTestId(`commission-trace-open-${one}`));
    fireEvent.click(screen.getByTestId(`commission-trace-open-${one}`));
    await waitFor(() => screen.getByTestId('commission-trace-chain'));
    expect(text('commission-trace-change_control')).toContain('HIGH');
    expect(text('commission-trace-change_control')).toContain('measured');
    expect(text('commission-trace-jobs')).toContain('loop_sandbox_build');
    expect(text('commission-trace-sandbox_and_verifier')).toContain('measured');
    expect(text('commission-trace-package')).toContain('W2950');
    expect(text('commission-trace-reviewer')).toContain('counts as a review: false');
    expect(text('commission-trace-landed')).toContain('not available: not known to the product');
    expect(text('commission-trace-rows')).toContain('not in the register');
  });

  it('W2014 a commission with nothing behind it says not available with why, never a zero', async () => {
    serve();
    render(<CommissionTrace />);
    await waitFor(() => screen.getByTestId(`commission-trace-open-${two}`));
    fireEvent.click(screen.getByTestId(`commission-trace-open-${two}`));
    await waitFor(() => screen.getByTestId('commission-trace-chain'));
    expect(text('commission-trace-change_control')).toContain('not available: no Change Control record is named');
    expect(text('commission-trace-package')).toContain('not available: no package is written');
    expect(text('commission-trace-verification')).toContain('not available: no verify run is named yet');
  });

  it('W2014 a session that is not an administrator\'s is shown nothing and reads no commission', async () => {
    const asked = serve(ok({ auth_enabled: true, username: 'made-up', role: 'user' }));
    const { container } = render(<CommissionTrace />);
    await waitFor(() => expect(asked).toContain(ME));
    expect(container.textContent).toBe('');
    expect(asked.filter(u => u.startsWith(COMMISSIONS))).toEqual([]);
  });

  it('FU-2944 the founder starts an authorised commission\'s job and reads the delivered draft, labelled', async () => {
    const asked: { url: string; method: string; body?: string }[] = [];
    const cid = 'cm-aaaaaaaaaaaa';
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      asked.push({ url, method: init?.method ?? 'GET', body: init?.body as string | undefined });
      const r: Reply = url === COMMISSIONS ? ok({ commissions: [{ id: cid, scope: 'vsb-a', state: 'authorised', need: { what: 'a made-up plan note' } }] })
        : url === draftsUrl('vsb-a') ? ok({ drafts: [{ commission_id: 'cm-bbbbbbbbbbbb', state: 'delivered', what: 'made-up',
          draft: { text: 'A made-up draft.', label: 'a draft composed on the native floor', at: '2026-12-22T00:00:00Z', evidence_level: 'behaviour' } }] })
        : url === entityJobUrl(cid) ? ok({ job: { id: 'job-aaaa', kind: 'entity.commission' }, said: 'runs only while the switch is on' })
        : { status: 404, body: { detail: 'not served' } };
      return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
    }));
    render(<CommissionTrace entity="vsb-a" />);
    const draft = await screen.findByTestId('commission-draft-cm-bbbbbbbbbbbb');
    expect(draft.textContent).toContain('a draft composed on the native floor');
    expect(draft.textContent).toContain('level: behaviour');
    fireEvent.click(screen.getByTestId(`commission-start-job-${cid}`));
    await waitFor(() => expect(text('commission-start-said')).toContain('job-aaaa'));
    const post = asked.find(a => a.method === 'POST')!;
    expect(post.url).toBe(entityJobUrl(cid));
    expect(JSON.parse(post.body!)).toEqual({ from_state: 'authorised' });
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('commission-start-said').textContent).toBe('Started: job job-aaaa is queued. runs only while the switch is on'));
  });
});
