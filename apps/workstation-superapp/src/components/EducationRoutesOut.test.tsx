// W1820 (P5.12 clause 8) — EDUCATION'S ROUTES OUT, rendered against the route's own answers.
//
// The Education page draws four routes out (funding and student finance, whether a qualification is regulated,
// school admissions, whether a university or college can award a degree), each the official page with its nation and
// the day it was read here. This mounts the real panel against what GET /api/v1/education/routes-out answered on a
// fresh store (EducationRoutesOut.fixture.json, captured by M10's w1720_work/capture.py), and the same answer asked
// ninety-one days after the pages were read, each then said as not recently checked; and a refused read, said.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './EducationRoutesOut.fixture.json';
import EducationRoutesOut from './EducationRoutesOut';

type Answer = { status: number; body: unknown };

function serve(a: Answer | Error) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url !== captured.url) return { ok: false, status: 599, statusText: '', json: async () => ({ detail: `the test served nothing for ${url}` }) };
    if (a instanceof Error) throw a;
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body };
  }));
}

const drawn = () => screen.getAllByTestId('education-route-out');

describe('EducationRoutesOut, the official pages with their nation and the day read, rendered', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('draws each route as its official page, its nation and the day it was read, and no figure', async () => {
    serve(captured.now);
    render(<EducationRoutesOut />);
    const routes = captured.now.body.routes;
    await waitFor(() => expect(drawn().length).toBe(routes.length));
    routes.forEach((r, i) => {
      const el = drawn()[i];
      expect(el.querySelector('p')?.textContent).toBe(r.subject);
      const link = el.querySelector('a') as HTMLAnchorElement;
      expect(link.getAttribute('href')).toBe(r.page);
      expect(link.textContent).toBe(r.what_the_page_is);
      expect(el.textContent).toContain(`for ${r.nation.join(', ')}`);
      expect(el.textContent).toContain(r.read_on);
      expect(el.textContent).toContain(r.status_said);
      expect(el.textContent).not.toMatch(/[£$€]|\bper cent\b|%/);
    });
    expect(screen.queryByTestId('education-routes-out-note')).toBeNull();
  });

  it('a route read more than ninety days ago is said as not recently checked', async () => {
    serve(captured.ninety_one_days_on);
    render(<EducationRoutesOut />);
    await waitFor(() => expect(drawn().length).toBe(captured.ninety_one_days_on.body.routes.length));
    screen.getAllByTestId('education-route-out-read').forEach(p => {
      expect(p.textContent?.startsWith('Not recently checked: ')).toBe(true);
      expect(p.textContent).toContain('so not recently checked');
    });
  });

  it('a refused read is said with its reason, and nothing is drawn in its place', async () => {
    serve({ status: 503, body: { detail: 'The register of sources could not be read.' } });
    render(<EducationRoutesOut />);
    await waitFor(() => expect(screen.getByTestId('education-routes-out-note').textContent).toContain(
      'The register of sources could not be read.'));
    expect(screen.getByTestId('education-routes-out-note').textContent).toMatch(/^The routes out could not be read \(.*\), so none is shown\.$/);
    expect(screen.queryAllByTestId('education-route-out')).toHaveLength(0);
  });
});
