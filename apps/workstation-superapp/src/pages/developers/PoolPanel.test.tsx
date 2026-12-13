// W2507, W2508 (O04, P12.7 clause 2, P12.8 clause 5; merged round G20) - THE POOL PANEL, RENDERED. It is drawn for a
// review account and the administrator and for nobody else (asking nothing then); from a captured /pool answer
// (PoolPanel.fixture.json) it says, in words, installed / not installed / not read (never "not installed" for a slot
// that was not read), the licence named against the licence read, the role, quantisation and parameter size, and the
// latest environment run with its set version; it says it promotes nothing and offers no button that would. The
// session and the server's answer are stand-ins: no request leaves the test.
// Capture (W1769): PoolPanel.fixture.json - its capture script is not kept; how it was captured: W2507 (merged round
// G20): PoolPanel.fixture.json captured from agentic_core/api/native_ai.py's model_pool answer (pool.pool with the
// route's _level_statement) over a made-up runtime list and one made-up kept environment run of slot 1 (synthetic).
// Its capture script is not kept in the tree.
import { render, screen } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

let who: any = null;
vi.mock('../../lib/useIdentity', () => ({ useIdentity: () => who }));

import captured from './PoolPanel.fixture.json';
import { PoolPanel } from './PoolPanel';

function serve(ok = true) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    const body = ok && url === '/api/v1/native-ai/pool' ? captured.pool : { detail: 'administrator only' };
    return { ok: ok && body === captured.pool, status: ok ? 200 : 403, statusText: ok ? 'OK' : 'Forbidden',
             json: async () => body, text: async () => JSON.stringify(body),
             headers: new Headers({ 'content-type': 'application/json' }) } as unknown as Response;
  }));
  return asked;
}

describe('the pool panel (W2507, W2508; P12.7 clause 2, P12.8 clause 5)', () => {
  afterEach(() => { vi.unstubAllGlobals(); who = null; });

  for (const [label, session] of [
    ['a review account', { mode: 'authenticated', username: 'rev', role: 'user', review: true }],
    ['the administrator', { mode: 'authenticated', username: 'adm', role: 'admin' }],
  ] as const) {
    it(`W2507 is drawn for ${label}, every slot in words`, async () => {
      who = session;
      const asked = serve();
      render(<PoolPanel />);
      expect(screen.getByTestId('pool-panel')).toBeTruthy();
      const first = captured.pool.slots[0];
      const one = await screen.findByTestId(`pool-slot-${first.slot}`);
      const text = one.textContent ?? '';
      expect(text).toContain(`${first.slot} · ${first.role} · installed`);
      expect(text).toContain(`licence named ${first.licence_named}; licence read: ${first.licence_family}`);
      expect(text).toContain(`quantisation ${first.quantisation} · parameter size ${first.parameter_size}`);
      expect(text).toContain(`latest environment run ${first.latest_environment_run!.run_id}: 11 of 12 passed (12 cases), set version 1, the set calibrated`);
      //  a slot that was not read is "not read", never "not installed"
      const second = captured.pool.slots[1];
      expect(second.installed).toBeNull();
      const two = screen.getByTestId(`pool-slot-${second.slot}`).textContent ?? '';
      expect(two).toContain('· not read');
      expect(two).not.toContain('not installed');
      expect(two).toContain(second.latest_environment_run_basis);
      //  G20 review 2 - each reason is said once, as a sentence: never the same words twice in a slot's reasons
      for (const s of captured.pool.slots) {
        const reasons = screen.getByTestId(`pool-slot-reasons-${s.slot}`).textContent ?? '';
        const base = s.installed_basis.replace(/\.$/, '');
        expect(reasons.split(base.slice(1)).length - 1).toBe(1);
        expect(reasons).not.toMatch(/\. [a-z]/);
      }
      expect(screen.getByTestId('pool-promotion').textContent).toContain('This panel promotes nothing.');
      expect(screen.queryByRole('button')).toBeNull();
      expect(asked).toEqual(['/api/v1/native-ai/pool']);
    });
  }

  it('W2507 says a refused read by its reason, and draws no slot', async () => {
    who = { mode: 'authenticated', username: 'adm', role: 'admin' };
    serve(false);
    render(<PoolPanel />);
    const said = await screen.findByRole('status');
    expect(said.textContent).toMatch(/^The pool could not be read: /);
    expect(screen.queryByTestId(`pool-slot-${captured.pool.slots[0].slot}`)).toBeNull();
  });

  for (const [label, session] of [
    ['a signed-in person who is neither', { mode: 'authenticated', username: 'p', role: 'user' }],
    ['sign-in off', { mode: 'auth-off' }],
    ['a session not yet known', null],
    ['a signed-out visitor', { mode: 'anonymous' }],
  ] as const) {
    it(`W2507 draws nothing and asks nothing for ${label}`, async () => {
      who = session;
      const asked = serve();
      const { container } = render(<PoolPanel />);
      expect(container.textContent).toBe('');
      expect(asked).toEqual([]);
    });
  }
});
