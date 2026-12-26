// W953 (P5.20 clause 6) — the one page of where help is, rendered against the route's own answer
// (WhereHelpIs.fixture.json is written from agentic_core/api/where_help.page() by the round that built it, and the
// suite holds it equal to what GET /api/v1/support/where-help-is returns).
import { render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './WhereHelpIs.fixture.json';
import { WhereHelpIs } from './WhereHelpIs';

//  W1163 - a place's row as the panel says it: for whom, and when the page that says so was read and how
const listing = (xs: string[]) => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`);

type Reply = { status: number; body: unknown };

function serve(reply: Reply) {
  const urls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    urls.push(url);
    return { ok: reply.status < 400, status: reply.status, statusText: '', json: async () => reply.body };
  }));
  return urls;
}

describe("WhereHelpIs, rendered against the route's own answer", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('says how to find a qualified scholar, in the server\'s words, and names none', async () => {
    const urls = serve({ status: 200, body: captured.page });
    render(<WhereHelpIs />);
    const scholar = await screen.findByTestId('where-help-scholar');
    const s = captured.page.a_qualified_scholar;
    expect(scholar.textContent).toContain(s.heading);
    for (const step of s.steps) expect(scholar.textContent).toContain(step);
    expect(screen.getByTestId('where-help-scholar-none').textContent).toBe(s.names_none_because);
    expect(screen.getByTestId('where-help-scholar-platform').textContent).toBe(s.this_platform);
    expect(scholar.querySelectorAll('a').length).toBe(0);
    expect(urls).toEqual(['/api/v1/support/where-help-is']);
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('urgent-here').textContent).toBe('For a time limit, the time-limit tool on the Law page works out the date from a dated rule, or says that a limit may still apply and where to ask today.'));
  });

  it('links each place of legal help to its own page, with our one line, and copies nothing', async () => {
    serve({ status: 200, body: captured.page });
    render(<WhereHelpIs />);
    const rows = await screen.findAllByTestId('where-help-legal-entry');
    expect(rows.length).toBe(captured.page.regulated_and_free_help.length);
    captured.page.regulated_and_free_help.forEach((e, i) => {
      const a = rows[i].querySelector('a')!;
      expect(a.getAttribute('href')).toBe(e.link);
      expect(a.getAttribute('rel')).toBe('noreferrer');
      expect(a.textContent).toBe(e.name);
      expect(rows[i].querySelector('span')!.textContent).toBe(`${e.name} — ${e.for_what}`);
      expect(rows[i].querySelector('[data-testid="where-help-legal-checked"]')!.textContent).toBe(
        `For ${listing(e.nations)}: ${e.checked}, ${e.how_read}.`);
    });
  });

  it('says how to complain and what this platform is not, in the server\'s words', async () => {
    serve({ status: 200, body: captured.page });
    render(<WhereHelpIs />);
    await waitFor(() => expect(screen.getByTestId('where-help-complain').textContent).toBe(captured.page.to_complain));
    const not = screen.getByTestId('where-help-not');
    expect(Array.from(not.querySelectorAll('li')).map(li => li.textContent)).toEqual(captured.page.this_platform_is_not);
    expect(screen.getByTestId('where-help-basis').textContent).toBe(captured.page.basis);
  });

  it('the urgent routes come before anything else, each step in the words of its page', async () => {
    serve({ status: 200, body: captured.page });
    render(<WhereHelpIs />);
    const box = await screen.findByTestId('where-help-urgent');
    //  W1976 part 3 (test_w1166's scan): the urgent routes are their own section, named as a person hears it
    expect(within(box).getByTestId('urgent-routes').getAttribute('aria-label')).toBe('If it is urgent');
    expect(box.compareDocumentPosition(screen.getByTestId('where-help-scholar')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    const u = captured.page.urgent;
    expect(within(box).queryAllByTestId('urgent-situation').map(e => e.textContent)).toEqual(u.map(r => r.situation));
    expect(within(box).queryAllByTestId('urgent-step').map(e => e.textContent)).toEqual(u.flatMap(r => r.steps));
    expect(within(box).queryAllByTestId('urgent-place').map(e => e.textContent)).toEqual(u.flatMap(r => r.places.map(p =>
      `${p.nation}: ${p.name}${p.number ? `, ${p.number}` : ''} (${p.own_site})`)));
    expect(within(box).queryAllByTestId('urgent-read').map(e => e.textContent)).toEqual(u.map(r =>
      `Read: ${r.sources.map(s => (s.read ? `${s.name}, ${s.checked}` : s.checked)).join('; ')}.`));
    expect(within(box).getByTestId('urgent-basis').textContent).toBe(captured.page.urgent_basis);
    expect(within(box).getByRole('link', { name: /^England: Refuge’s National Domestic Abuse Helpline, 0808 2000 247/ })
      .getAttribute('href')).toBe('https://www.nationaldahelpline.org.uk/');
  });

  it('a place whose page was read more than ninety days ago is said as not recently checked', async () => {
    const stale = captured.page_stale.regulated_and_free_help;
    serve({ status: 200, body: captured.page_stale });
    render(<WhereHelpIs />);
    await waitFor(() => expect(screen.getAllByTestId('where-help-legal-checked').map(s => s.textContent)).toEqual(
      stale.map(e => `For ${listing(e.nations)}: ${e.checked}, ${e.how_read}.`)));
    expect(stale.every(e => e.checked.startsWith('NOT RECENTLY CHECKED') && !e.recently_checked)).toBe(true);
  });

  //  W1167b - an answer without the urgent routes (one drawn before they were served, or a partial one) says so in
  //  their place, with the line to call 999, and the rest of the page is drawn
  it('an answer that carries no urgent routes says so in their place, and the rest of the page is drawn', async () => {
    serve({ status: 200, body: { ...captured.page, urgent: undefined } });
    render(<WhereHelpIs />);
    await waitFor(() => expect(screen.getByTestId('urgent-missing').textContent).toBe(
      'This answer carried no urgent routes. If you are in immediate danger, call 999.'));
    expect(screen.queryAllByTestId('urgent-route')).toHaveLength(0);
    expect(screen.getByTestId('where-help-scholar').textContent).toContain(captured.page.a_qualified_scholar.heading);
    expect(screen.getByTestId('where-help-complain').textContent).toBe(captured.page.to_complain);
  });

  it('an empty list of urgent routes is said the same way, never drawn as if there were no route', async () => {
    serve({ status: 200, body: { ...captured.page, urgent: [] } });
    render(<WhereHelpIs />);
    await waitFor(() => expect(screen.getByTestId('urgent-missing').textContent).toBe(
      'This answer carried no urgent routes. If you are in immediate danger, call 999.'));
    expect(screen.queryAllByTestId('urgent-route')).toHaveLength(0);
  });

  it('a failed read is said in the server\'s words, and nothing is drawn as if there were no help', async () => {
    serve({ status: 503, body: { detail: captured.refusal_detail } });
    render(<WhereHelpIs />);
    const said = await screen.findByTestId('where-help-refusal');
    expect(said.textContent).toContain('Where help is could not be read');
    expect(said.textContent).toContain(captured.refusal_detail);
    expect(screen.queryByTestId('where-help-scholar')).toBeNull();
    expect(screen.queryByTestId('where-help-legal')).toBeNull();
  });
});
