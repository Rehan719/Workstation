// W2105 (P8.6; merged round A03) - the "Today" panel on the Operations page, rendered against the brief route's answer
// (OpsToday.fixture.json: a brief with every section, shaped as agentic_core/ops/brief.py build() writes it - its lines
// {text, record_kind, record_id, link}, one line refused "record not found", one section not built yet - and the
// route's 404 when no brief is written). Each section is drawn from the fixture; a line with a link is a link; a refused
// line shows no text; there is no control but links; a session that is not an administrator's reads nothing.
//
// Capture (W1769): OpsToday.fixture.json - its capture script is not kept; how it was captured: Written by hand by
// W2104 (merged round A03) in the shape agentic_core/ops/brief.py build() returns: eight sections, each line {text,
// record_kind, record_id, link}, one line refused "record not found" with no text and one section not built yet; and
// the 404 detail GET /api/v1/ops/brief/latest answers while no brief is written (agentic_core/api/ops.py NO_BRIEF).
// test_w2105_ L6 holds the fixture to the module's sections and line shape.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OpsToday.fixture.json';
import { BRIEF_LATEST, OpsToday, SECTION_ORDER } from './OpsToday';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const ME = '/api/v1/auth/me';

function serve(me: Reply, brief: Reply) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    const r = url === ME ? me : url === BRIEF_LATEST ? brief : { status: 404, body: { detail: `not served: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return asked;
}

describe('OpsToday, the morning brief\'s panel', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('draws every section of the brief from its lines, each line a link to its record or its record named', async () => {
    serve(ok({ auth_enabled: false }), ok(captured.latest));
    const { container } = render(<OpsToday />);
    await screen.findByTestId('ops-today-what_broke');
    for (const k of SECTION_ORDER) {
      const sec = (captured.latest.sections as Record<string, { title: string; lines: unknown[]; said?: string | null }>)[k];
      const box = screen.getByTestId(`ops-today-${k}`);
      expect(box.textContent).toContain(sec.title);
      if (sec.said) expect(box.textContent).toContain(sec.said);
    }
    const lines = screen.getAllByTestId('ops-today-line');
    const sections = captured.latest.sections as Record<string, { lines: Array<Record<string, unknown>> }>;
    const kept = Object.values(sections).flatMap(s => s.lines).filter(l => !('refused' in l));
    expect(lines).toHaveLength(kept.length);
    for (const [i, l] of kept.entries()) {
      const line = l as { text: string; link: string | null; record_kind: string; record_id: string };
      expect(lines[i].getAttribute('data-record')).toBe(`${line.record_kind}:${line.record_id}`);
      expect(lines[i].textContent).toContain(line.text);
      const a = lines[i].querySelector('a');
      if (line.link) expect(a?.getAttribute('href')).toBe(line.link);
      else expect(a).toBeNull();
    }
    //  a refused line keeps no text: only that its record was not found
    const refused = screen.getAllByTestId('ops-today-refused');
    expect(refused).toHaveLength(1);
    expect(refused[0].textContent).toBe('record not found (ats_mode ats)');
    //  links only: no button, no input, no element with a click handler but an anchor
    expect(container.querySelectorAll('button, input, select, textarea, [onclick], [role="button"]')).toHaveLength(0);
    //  no percent and no traffic light
    expect(container.textContent).not.toMatch(/%/);
  });

  it('says when no brief is written, in the server\'s words', async () => {
    serve(ok({ auth_enabled: false }), { status: 404, body: captured.none });
    render(<OpsToday />);
    await waitFor(() => expect(screen.getByTestId('ops-today-none').textContent).toContain(captured.none.detail));
  });

  it('a session that is not an administrator\'s is shown nothing and reads no brief', async () => {
    const asked = serve(ok({ user: { username: 'made-up-user', role: 'user' } }), ok(captured.latest));
    const { container } = render(<OpsToday />);
    await waitFor(() => expect(asked).toContain(ME));
    expect(container.textContent).toBe('');
    expect(asked).not.toContain(BRIEF_LATEST);
  });
});
