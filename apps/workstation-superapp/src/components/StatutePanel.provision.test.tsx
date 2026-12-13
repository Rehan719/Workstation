// G12 (F06's last part, FU-2171) - THE PROVISION, DRAWN AS THE ROUTE ANSWERS IT. W724's and W1970's scans read the
// panel's source for what it draws once a provision is read; until now no rendered test read one. The real panel is
// mounted and asks GET /api/v1/law/statute/ukpga/2099/1/section/7, answered as the route answered it on a fresh store
// with the publisher replaced by the made-up provision of integration_tests/fixtures/statute_sample_a.xml (it is not
// law and quotes none): StatutePanel.provision.fixture.json, captured by scripts/round_tools/captures/
// g12_statute_capture.py (as it is; with closing words after its limbs; with a list before a part's words). No model
// is asked: the capture replaced the route's model call with one that fails.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './StatutePanel.provision.fixture.json';
import StatutePanel from './StatutePanel';

type Answer = { status: number; body: any };

function serve(a: Answer) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = url === captured.url ? a : { status: 599, body: { detail: `the test served nothing for ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
}

function ask() {
  const a = captured.ask;
  fireEvent.change(screen.getByLabelText('Kind of legislation'), { target: { value: a.kind } });
  fireEvent.change(screen.getByLabelText('Year'), { target: { value: a.year } });
  fireEvent.change(screen.getByLabelText('Number'), { target: { value: a.number } });
  fireEvent.change(screen.getByLabelText('Section'), { target: { value: a.section } });
  fireEvent.click(screen.getByRole('button', { name: 'Read it' }));
}

describe('StatutePanel, a provision drawn word for word with what travels with it', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

  it('draws each part\'s words as the publisher sent them, with the publisher, the address, the licence and the checks', async () => {
    const a = captured.answers.provision as Answer;
    serve(a);
    render(<StatutePanel />);
    ask();
    await waitFor(() => expect(screen.getByTestId('law-statute-text')).toBeInTheDocument());
    const text = screen.getByTestId('law-statute-text').textContent ?? '';
    for (const p of a.body.parts) if (p.text) expect(text).toContain(p.text);
    expect(text).toContain('(1) WORDS-ONE');                                // a part's number, then its words
    const source = screen.getByTestId('law-statute-source').textContent ?? '';
    for (const said of [a.body.publisher, a.body.address, a.body.licence]) expect(source).toContain(said);
    expect(screen.getByTestId('law-statute-changes').textContent).toContain(a.body.changes_basis);
    expect(screen.getByTestId('law-statute-fidelity').textContent).toBe(a.body.fidelity.basis);
    expect(text + source).not.toMatch(/served by|model/i);                  // the publisher's text, never a model's
  });

  it('closing words after the limbs come last with no "()", and a line set out as a list says so', async () => {
    serve(captured.answers.closing as Answer);
    const view = render(<StatutePanel />);
    ask();
    await waitFor(() => expect(screen.getByTestId('law-statute-text').textContent).toContain('G12-CLOSING words.'));
    const lines = Array.from(screen.getByTestId('law-statute-text').querySelectorAll('li, p')).map(e => e.textContent ?? '');
    const closing = lines.find(l => l.includes('G12-CLOSING'))!;
    expect(closing).not.toContain('()');
    const whole = screen.getByTestId('law-statute-text').textContent ?? '';
    expect(whole.indexOf('WORDS-B')).toBeLessThan(whole.indexOf('G12-CLOSING'));
    view.unmount();
    serve(captured.answers.listed as Answer);
    render(<StatutePanel />);
    ask();
    await waitFor(() => expect(screen.getByTestId('law-statute-text').textContent).toContain('G12-LISTED one'));
    expect(within(screen.getByTestId('law-statute-text')).getByText(/this line holds words the publisher sets out in a list/))
      .toBeInTheDocument();
  });
});
