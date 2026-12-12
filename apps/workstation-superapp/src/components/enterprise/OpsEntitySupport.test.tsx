// G18 (W2116 + W2117, P8.15) - the Support panel in an entity owner's Cockpit, rendered against the route's own answer
// (OpsEntitySupport.fixture.json: GET /api/v1/support/entity/{vsb_id}'s answer, agentic_core/api/support.py
// support_entity, on a fresh made-up data root with sign-in off: one made-up entity, one ticket naming it, two
// incidents of its compliance screen, a consent for one of them with the one read logged under it, and a fix offered
// to it; "empty" is the same answer with nothing recorded). Its capture script is not kept; how it was captured: the
// module's own functions on a fresh made-up data root, the route's function called and its answer dumped.
//
// Each incident is drawn with its state; the consented one says until when the platform may read it, with a way to
// withdraw; the other offers the consent; every read under a consent is listed; an offered fix can be accepted or
// declined and nothing else (it is never verified here); a refusal is said, and the panel says only that it could not
// read the entity's support when the server answers as for an unknown entity.
// Capture (W1769): OpsEntitySupport.fixture.json - its capture script is not kept; how it was captured: W2116 + W2117
// (merged round G18, P8.15): OpsEntitySupport.fixture.json is GET /api/v1/support/entity/{vsb_id}'s answer
// (agentic_core/api/support.py support_entity) on a fresh made-up data root with sign-in off: one made-up entity, one
// ticket naming it, two incidents of its compliance screen, a consent for one with the one read logged under it, and a
// fix offered; "empty" is the same answer with nothing recorded. The module's own functions were called and the
// route's answer dumped; its capture script is not kept in the tree.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OpsEntitySupport.fixture.json';
import { OpsEntitySupport, entitySupport } from './OpsEntitySupport';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const VSB = captured.panel.vsb_id;

function serve(replies: Record<string, Reply>) {
  const asked: Array<[string, string]> = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { method?: string }) => {
    const key = `${init?.method ?? 'GET'} ${url}`;
    asked.push([init?.method ?? 'GET', url]);
    const r = replies[key] ?? { status: 404, body: { detail: `not served: ${key}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return asked;
}

describe('OpsEntitySupport, the entity owner\'s Support panel', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws the entity\'s incidents, its consent and the reads under it, and the fix offered', async () => {
    serve({ [`GET ${entitySupport(VSB)}`]: ok(captured.panel) });
    render(<OpsEntitySupport vsbId={VSB} />);
    await screen.findByTestId('entity-support-basis');
    expect(screen.getByTestId('entity-support-basis').textContent).toBe(captured.panel.basis);
    const incs = screen.getAllByTestId('entity-support-incident');
    expect(incs).toHaveLength(captured.panel.incidents.length);
    const consented = captured.panel.consent.consents.find(c => c.current)!;
    for (const [i, inc] of captured.panel.incidents.entries()) {
      expect(incs[i].getAttribute('data-incident')).toBe(inc.id);
      expect(incs[i].textContent).toContain(`${inc.failure_class} on ${inc.service}: ${inc.state}`);
      if (inc.id === consented.incident) expect(incs[i].textContent).toContain(`until ${consented.expires_at}`);
      else expect(incs[i].querySelector('[data-testid="entity-support-consent"]')).not.toBeNull();
    }
    expect(screen.getAllByTestId('entity-support-read')).toHaveLength(captured.panel.consent.reads.length);
    expect(screen.getByTestId('entity-support-probes-said').textContent).toBe(captured.panel.probes_said);
    const offers = screen.getAllByTestId('entity-support-offer');
    expect(offers).toHaveLength(1);
    expect(offers[0].getAttribute('data-state')).toBe('offered');
    expect(screen.getByTestId('entity-support-accept')).toBeTruthy();
    expect(screen.queryByText(/verify/i)).toBeNull();
    //  no raw colour and no percent: palette names and tokens only
    expect(document.body.innerHTML).not.toMatch(/#[0-9a-fA-F]{3,6}\b|%/);
  });

  it('consents for one incident and withdraws it through the routes, then reads again', async () => {
    const other = captured.panel.incidents.find(i => !captured.panel.consent.consents.some(c => c.incident === i.id))!;
    const consented = captured.panel.consent.consents[0];
    const asked = serve({
      [`GET ${entitySupport(VSB)}`]: ok(captured.panel),
      [`POST ${entitySupport(VSB)}/consent`]: ok({ id: 'cns-000000000000' }),
      [`POST ${entitySupport(VSB)}/consent/${consented.id}/withdraw`]: ok({ id: consented.id }),
    });
    render(<OpsEntitySupport vsbId={VSB} />);
    await screen.findByTestId('entity-support-basis');
    fireEvent.click(screen.getByTestId('entity-support-consent'));
    await waitFor(() => expect(asked.filter(a => a[0] === 'POST')).toHaveLength(1));
    fireEvent.click(screen.getByTestId('entity-support-withdraw'));
    await waitFor(() => expect(asked.filter(a => a[0] === 'POST')).toHaveLength(2));
    expect(asked.filter(a => a[0] === 'POST').map(a => a[1])).toEqual([
      `${entitySupport(VSB)}/consent`, `${entitySupport(VSB)}/consent/${consented.id}/withdraw`]);
    expect(other).toBeTruthy();
    expect(asked.filter(a => a[0] === 'GET').length).toBeGreaterThanOrEqual(3);
  });

  it('says when nothing is recorded, and says a refusal', async () => {
    serve({
      [`GET ${entitySupport(VSB)}`]: ok(captured.empty),
      [`POST ${entitySupport(VSB)}/fixes/x/accept`]: { status: 409, body: { detail: 'refused' } },
    });
    render(<OpsEntitySupport vsbId={VSB} />);
    await screen.findByTestId('entity-support-no-incident');
    expect(screen.getByTestId('entity-support-no-read').textContent).toBe('Nobody on the platform has read your incidents.');
    expect(screen.getByTestId('entity-support-no-offer')).toBeTruthy();
  });

  it('a slow read of one entity\'s support is never drawn under the entity opened after it (review 2 of G18)', async () => {
    const OTHER = 'vsb-other000000';
    const gate: { release?: (r: Reply) => void } = {};
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const r: Reply = url === entitySupport(VSB)
        ? await new Promise<Reply>(res => { gate.release = res; })
        : ok(captured.empty);
      return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
    }));
    const { rerender } = render(<OpsEntitySupport vsbId={VSB} />);
    await waitFor(() => expect(gate.release).toBeDefined());
    rerender(<OpsEntitySupport vsbId={OTHER} />);
    await screen.findByTestId('entity-support-no-incident');
    gate.release!(ok(captured.panel));
    await new Promise(r => setTimeout(r, 50));
    expect(screen.queryAllByTestId('entity-support-incident')).toHaveLength(0);
    expect(screen.getByTestId('entity-support-no-incident')).toBeTruthy();
  });

  it('for anyone but the owner the server answers as for no entity, and the panel shows nothing of it', async () => {
    serve({ [`GET ${entitySupport(VSB)}`]: { status: 404, body: { detail: `VSB ${VSB} not found.` } } });
    const { container } = render(<OpsEntitySupport vsbId={VSB} />);
    await waitFor(() => expect(screen.getByTestId('entity-support-none').textContent).toContain('could not be read'));
    expect(container.querySelectorAll('[data-testid="entity-support-incident"], button')).toHaveLength(0);
  });
});
