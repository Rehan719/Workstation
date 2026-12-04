// F03 (W1972; the row W1767 found) - THE COCKPIT'S DOMAINS TAB LISTS THE GMP RECORDS THAT NAME THE ENTITY. Mounts the
// tab the Cockpit mounts against components/CockpitDomains.fixture.json (captured by
// scripts/round_tools/captures/w1767_capture.py; part 2 of W1972 carries the route's new GMP words into it). One case adds
// a made-up GMP record to the captured answer: the tab draws its id, kind and QA state in the server's words and never a
// body; the captured answer, which names none, draws no GMP row but the server's sentence.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './CockpitDomains.fixture.json';
import { CockpitDomains } from './CockpitDomains';

const VID = captured.vsb_id;

function serve(body: any) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const a = url === `/api/v1/vsb/${VID}/domains` ? { status: 200, body } : { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, json: async () => a.body } as unknown as Response;
  }));
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('the Domains tab\'s GMP records (F03, W1972)', () => {
  it('draws each GMP record that names the entity with its kind and QA state, and never a body', async () => {
    const body = JSON.parse(JSON.stringify(captured.domains.body));
    body.records.gmp = [{ record_id: 'BR-w1972-made-up', kind: 'batch_record', state: 'pending_qa', submitted_at: '2026-12-04T00:00:00Z', concerns_entity: VID }];
    serve(body);
    render(<CockpitDomains vsbId={VID} objectives={[]} domain="enterprise" />);
    await waitFor(() => expect(screen.getAllByTestId('cockpit-domains-gmp').length).toBe(1));
    expect(screen.getByTestId('cockpit-domains-gmp').textContent).toBe('GMP record: BR-w1972-made-up (batch_record) - pending_qa');
    expect(screen.getByTestId('cockpit-domains-gmp-said').textContent).toBe(captured.domains.body.records.gmp_said);
    for (const s of captured.domains.body.not_listed) expect(s.startsWith('GMP records are not listed')).toBe(false);
  });

  it('the captured answer names no GMP record: no row is drawn, and the server\'s sentence is', async () => {
    serve(captured.domains.body);
    render(<CockpitDomains vsbId={VID} objectives={[]} domain="enterprise" />);
    await waitFor(() => expect(screen.getByTestId('cockpit-domains-gmp-said').textContent).toBe(captured.domains.body.records.gmp_said));
    expect(screen.queryByTestId('cockpit-domains-gmp')).toBeNull();
    expect(captured.domains.body.records.gmp).toEqual([]);
  });
});
