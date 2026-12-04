// W1768 (merged round M31, P5.1) - the Cockpit's Domains tab draws the route's answer (server text only: every Domain
// and the Quran platform with the price catalogue's own sentence, each tool's tier, the records that concern the
// entity), and the Instrument Cell answers an objective in two clicks: "What would deliver this?" proposes and runs
// nothing; "Run it" composes, runs and has the cell read the run. Mounts the tab the Cockpit mounts
// (components/CockpitDomains.tsx) against components/CockpitDomains.fixture.json, captured by
// scripts/round_tools/captures/w1767_capture.py.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from '../../components/CockpitDomains.fixture.json';
import { CockpitDomains } from '../../components/CockpitDomains';

type Answer = { status: number; body: any };
const VID = captured.vsb_id;
const OBJ = captured.objective;

function serve(domains: Answer = captured.domains) {
  const calls: { method: string; url: string; body?: any }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    calls.push({ method, url, body });
    let a: Answer;
    if (method === 'GET' && url === `/api/v1/vsb/${VID}/domains`) a = domains;
    else if (url === '/api/v1/resources/cell/propose') a = body?.required_capabilities ? captured.propose_stated : captured.propose_open;
    else if (url === '/api/v1/resources/compose') a = captured.composition;
    else if (url.endsWith('/run')) a = captured.run;
    else if (url === '/api/v1/resources/cell/verify') a = captured.verify;
    else a = { status: 404, body: { detail: `not served here: ${method} ${url}` } };
    return { ok: a.status < 400, status: a.status, json: async () => a.body } as unknown as Response;
  }));
  return calls;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('the Cockpit\'s Domains tab, against the routes\' own answers', () => {
  it('draws every Domain and the Quran platform with the catalogue\'s sentence, and each tool with its tier', async () => {
    serve();
    render(<CockpitDomains vsbId={VID} objectives={[OBJ]} domain="enterprise" />);
    await waitFor(() => expect(screen.getByTestId('cockpit-domains-basis').textContent).toBe(captured.domains.body.basis));
    for (const d of captured.domains.body.domains) {
      const card = screen.getByTestId(`cockpit-domain-${d.domain}`);
      expect(card.textContent).toContain(d.label);
      expect(card.textContent).toContain(d.price_said);
      for (const t of d.tools) expect(card.textContent).toContain(`${t.tool} — ${t.tier_label}`);
      expect(card.querySelector('a')?.getAttribute('href')).toBe(d.page);
    }
    expect(screen.getByTestId('cockpit-domain-qep').textContent).toContain(captured.domains.body.qep.price_said);
    expect(screen.getByTestId('cockpit-domains-records').textContent).toContain(captured.domains.body.records.said);
    for (const s of captured.domains.body.not_listed) expect(screen.getByTestId('cockpit-domains-records').textContent).toContain(s);
  });

  it('"What would deliver this?" proposes and runs nothing; "Run it" is the second click', async () => {
    const calls = serve();
    render(<CockpitDomains vsbId={VID} objectives={[OBJ]} domain="enterprise" />);
    await waitFor(() => expect(screen.getByTestId(`domains-cell-ask-0`).textContent).toBe('What would deliver this?'));
    fireEvent.click(screen.getByTestId(`domains-cell-ask-0`));
    await waitFor(() => expect(screen.getByTestId(`domains-cell-proposal-0`).textContent)
      .toContain(captured.propose_stated.body.what_this_is));
    const posted = () => calls.filter(c => c.method === 'POST').map(c => c.url);
    expect(posted()).toEqual(['/api/v1/resources/cell/propose', '/api/v1/resources/cell/propose']);
    expect(calls.filter(c => c.method === 'POST')[0].body).toEqual({ objective: OBJ });
    fireEvent.click(screen.getByTestId(`domains-cell-run-0`));
    await waitFor(() => expect(screen.getByTestId(`domains-cell-ran-0`).textContent)
      .toContain(`Ran as ${captured.verify.body.run_id}`));
    expect(posted().slice(2)).toEqual(['/api/v1/resources/compose',
      `/api/v1/resources/compositions/${captured.composition.body.id}/run`, '/api/v1/resources/cell/verify']);
  });

  it('a refused read is said in the server\'s words', async () => {
    serve({ status: 423, body: { detail: 'the hold\'s own sentence, as the server gives it' } });
    render(<CockpitDomains vsbId={VID} />);
    await waitFor(() => expect(screen.getByTestId('cockpit-domains-unread').textContent)
      .toBe('the hold\'s own sentence, as the server gives it'));
  });
});
