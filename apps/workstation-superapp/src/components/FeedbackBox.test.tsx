// W1674 - the feedback box, with the caller's form, against what the routes answered (pages/FeedbackInbox.fixture.json,
// captured by w1674_capture.py): an AI tester in the teacher role is asked its role's questions and how much it
// mattered, its answers are sent with the words, and after sending it is shown the AI-simulated label the route
// answered with; a person in the law-reviewer role is asked theirs and shown no label.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from '../pages/FeedbackInbox.fixture.json';
import { FeedbackBox } from './FeedbackBox';

type Answer = { status: number; body: any };
const FORM = '/api/v200/contribute/feedback/form';
const FEEDBACK = '/api/v200/contribute/feedback';
const answer = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });

function serve(form: Answer, kept: Answer) {
  const sent: any[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url === FORM) return answer(form);
    if (url === FEEDBACK && init?.method === 'POST') {
      sent.push(JSON.parse(String(init.body)));
      return answer(kept);
    }
    return { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) };
  }));
  return sent;
}

const mount = () => render(<MemoryRouter initialEntries={['/education']}><FeedbackBox /></MemoryRouter>);

describe('FeedbackBox, with the role\'s form (W1674)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('asks an AI tester its role\'s questions and how much, sends the answers, and shows the label', async () => {
    const sent = serve(captured.form_tester, captured.kept_tester);
    mount();
    fireEvent.click(screen.getByRole('button', { name: 'Leave feedback' }));
    const qs = captured.form_tester.body.questions as { id: string; question: string }[];
    await waitFor(() => expect(screen.getAllByTestId(/^feedback-question-/).length).toBe(qs.length));
    for (const q of qs) expect(screen.getByLabelText(q.question)).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId('feedback-form-label').textContent).toBe(captured.form_tester.body.label));
    fireEvent.change(screen.getByLabelText('Feedback on this page (/education)'), { target: { value: 'W1674 made-up words' } });
    fireEvent.change(screen.getByLabelText(qs[0].question), { target: { value: 'W1674 made-up answer' } });
    fireEvent.change(screen.getByTestId('feedback-how-much'), { target: { value: 'it slowed me' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));
    await waitFor(() => expect(screen.getByTestId('feedback-label').textContent).toBe(captured.kept_tester.body.label));
    expect(sent).toEqual([{ text: 'W1674 made-up words', page: '/education', answers: { [qs[0].id]: 'W1674 made-up answer' },
      how_much: 'it slowed me' }]);
  });

  it('asks a person their role\'s questions and shows no label after sending', async () => {
    const sent = serve(captured.form_person, captured.kept_person);
    mount();
    fireEvent.click(screen.getByRole('button', { name: 'Leave feedback' }));
    await waitFor(() => expect(screen.getByTestId('feedback-form-role').textContent).toBe("The Law reviewer tester's form"));
    expect(screen.queryByTestId('feedback-form-label')).toBeNull();
    fireEvent.change(screen.getByLabelText('Feedback on this page (/education)'), { target: { value: 'W1674 made-up' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));
    await waitFor(() => expect(screen.getByTestId('feedback-said').textContent)
      .toBe(`Kept, with the page ${captured.kept_person.body.page}. Thank you.`));
    expect(screen.queryByTestId('feedback-label')).toBeNull();
    expect(sent).toEqual([{ text: 'W1674 made-up', page: '/education' }]);
  });
});
