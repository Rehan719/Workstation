// W1745 and W1758 (merged round M18; P4.2) - the kept-questions panel, rendered against its routes' own answers
// (KeptQuestions.fixture.json, captured by S/w1744_capture.py on a fresh root with made-up accounts and questions):
// the list, a delete that takes a row and shows the server's sentence, a refused delete said in the server's words, a
// failed read said as a failure (never an empty list), and nothing drawn with sign-in off.
// Capture (W1769; G150): KeptQuestions.fixture.json - captured again by g150_signin_capture.py; how it was first captured: W1744 (merged
// round M18; W1745 and W1758): KeptQuestions.fixture.json captured from the app's own routes on a fresh root with
// made-up accounts and questions, sign-in on by monkeypatch only, as a pytest file run after M18's guards: two Law
// questions asked, the kept rows listed, a delete of an unknown row refused and one row deleted, the list after, the
// store made unreadable and read, and the list asked for with sign-in off. Its script (w1744_capture.py) is not kept in
// the tree: it names the build machine's scratch folder as where it writes the two fixtures, which no tracked file may
// name (test_w1769's screen of a kept script: a machine's path).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './KeptQuestions.fixture.json';
import KeptQuestions from './KeptQuestions';

const C: any = captured;
//  G58 (FU-2703) - a delete waits for its words typed back through AskPerson, and sends them
function typeBackAndDelete(words: string) {
  fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: words } });
  fireEvent.click(screen.getByTestId('ask-choose-delete'));
}
type Answer = { status: number; body: any };

function serve(gets: Answer[], deletes: Answer[] = []) {
  const g = [...gets];
  const d = [...deletes];
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init && init.method) || 'GET';
    asked.push(`${method} ${url}`);
    const a = !url.startsWith('/api/v1/law/kept') ? { status: 404, body: { detail: `not served in this test: ${url}` } }
      : method === 'DELETE' ? d.shift()! : (g.length > 1 ? g.shift()! : g[0]);
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return asked;
}

describe('KeptQuestions, rendered against its routes\' own answers (made-up questions)', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('lists the person\'s own kept questions with the route\'s sentences', async () => {
    serve([C.listed]);
    render(<KeptQuestions page="law" title="What is kept of your Law questions" />);
    await waitFor(() => expect(screen.getAllByTestId('kept-row')).toHaveLength(C.listed.body.rows.length));
    expect(screen.getByTestId('kept-said').textContent).toBe(C.listed.body.said);
    expect(screen.getByTestId('kept-not-touched').textContent).toBe(C.listed.body.not_touched);
  });

  it('a delete takes the row and shows the server\'s sentence', async () => {
    const asked = serve([C.listed, C.after], [C.deleted]);
    render(<KeptQuestions page="law" title="What is kept of your Law questions" />);
    await waitFor(() => expect(screen.getAllByTestId('kept-row')).toHaveLength(C.listed.body.rows.length));
    fireEvent.click(screen.getAllByTestId('kept-delete')[0]);
    expect(asked.filter(a => a.startsWith('DELETE'))).toEqual([]);
    expect((screen.getByTestId('ask-choose-delete') as HTMLButtonElement).disabled).toBe(true);
    typeBackAndDelete('delete this question');
    await waitFor(() => expect(screen.getByTestId('kept-done').textContent).toBe(C.deleted.body.said));
    await waitFor(() => expect(screen.getAllByTestId('kept-row')).toHaveLength(C.after.body.rows.length));
    expect(asked).toContain(`DELETE /api/v1/law/kept/${C.listed.body.rows[0].id}?confirm=delete%20this%20question`);
  });

  it('a refused delete is said in the server\'s words, and the list stays', async () => {
    serve([C.listed], [C.refused]);
    render(<KeptQuestions page="law" title="What is kept of your Law questions" />);
    await waitFor(() => expect(screen.getAllByTestId('kept-row')).toHaveLength(C.listed.body.rows.length));
    fireEvent.click(screen.getAllByTestId('kept-delete')[0]);
    typeBackAndDelete('delete this question');
    await waitFor(() => expect(screen.getByTestId('kept-act-failed').textContent)
      .toBe(`Failed (HTTP 404): ${C.refused.body.detail}`));
    expect(screen.getAllByTestId('kept-row')).toHaveLength(C.listed.body.rows.length);
  });

  it('a failed read is said as a failure, never as an empty list', async () => {
    serve([C.unreadable]);
    render(<KeptQuestions page="law" title="What is kept of your Law questions" />);
    await waitFor(() => expect(screen.getByTestId('kept-read-failed').textContent).toContain(C.unreadable.body.detail));
    expect(screen.queryByTestId('kept-empty')).toBeNull();
    expect(screen.queryByTestId('kept-row')).toBeNull();
  });

  it('with sign-in off nothing is drawn', async () => {
    const asked = serve([C.signed_out]);
    render(<KeptQuestions page="law" title="What is kept of your Law questions" />);
    await waitFor(() => expect(asked).toContain('GET /api/v1/law/kept'));
    await waitFor(() => expect(screen.queryByTestId('kept-loading')).toBeNull());
    expect(screen.queryByTestId('kept-said')).toBeNull();
    expect(C.signed_out.body.rows).toEqual([]);
  });

  it('asks for "Delete all of them" by its words typed back before it deletes (G58, FU-2703)', async () => {
    const asked = serve([C.listed, C.after], [C.deleted]);
    render(<KeptQuestions page="law" title="What is kept of your Law questions" />);
    await waitFor(() => expect(screen.getAllByTestId('kept-row')).toHaveLength(C.listed.body.rows.length));
    fireEvent.click(screen.getByTestId('kept-delete-all'));
    expect(asked.filter(a => a.startsWith('DELETE'))).toEqual([]);
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: 'yes' } });
    expect((screen.getByTestId('ask-choose-delete') as HTMLButtonElement).disabled).toBe(true);
    typeBackAndDelete('delete my questions');
    await waitFor(() => expect(asked).toContain('DELETE /api/v1/law/kept?confirm=delete%20my%20questions'));
  });
});
