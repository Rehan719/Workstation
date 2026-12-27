// W1255 — a domain tool's answer is rendered as formatted text, and an answer that held no text field as its JSON.
//
// The Owner's live test of 2026-11-27 found the answers of /science, /education, /employment, /care and the Law page's
// Analyse printed as raw markdown ("## ", "- ", "_..._"): every one of those forms is a DomainTool, which set the answer
// in a <pre> as it came. It is rendered by components/RichText.tsx now. The one exception is an answer that held no
// text field: the form shows the server's whole answer as JSON, which is data and stays in a <pre> as typed. The
// answers here are made up; the reads around the form are served as DomainTool.test.tsx serves them.
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './DomainTool.fixture.json';
import { DomainTool } from './DomainTool';
import { RichText } from './RichText';
import { setSendState } from '../lib/sendOutside';

const ENDPOINT = '/api/v1/science/hypothesis';

//  the text as the shared renderer shows it, read off a render of its own
const shownOf = (text: string) => {
  const r = render(<RichText text={text} />);
  const said = r.container.textContent ?? '';
  r.unmount();
  return said;
};

function serve(answer: Record<string, unknown>) {
  vi.spyOn(axios, 'post').mockResolvedValue({ status: 200, data: answer } as never);
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = (status: number, body: unknown) => ({ ok: status < 400, status, statusText: '', json: async () => body });
    if (url.startsWith('/api/v1/review-options?endpoint=')) return r(captured.care.status, captured.care.body);
    if (url === '/api/v1/native-ai/status') return r(200, captured.status);
    return r(200, {});
  }));
}

function ask(question: string) {
  render(
    <MemoryRouter>
      <DomainTool title="A tool" description="what it does" endpoint={ENDPOINT} resultKey="hypotheses"
        fields={[{ name: 'question', label: 'Question', type: 'textarea' }]} />
    </MemoryRouter>,
  );
  fireEvent.change(screen.getByLabelText('Question'), { target: { value: question } });
  fireEvent.click(screen.getByRole('button', { name: /Generate/ }));
}

describe('DomainTool, the answer rendered as formatted text', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('renders the answer\'s headings, list items, bold and italics, with no markdown marker left', async () => {
    const said = '_W1255 made up: a frame, not an analysis._\n\n## Hypotheses\n- **H1:** the seeds sprout sooner\n- **H2:** they do not\n\n## Next steps\n- test it';
    serve({ hypotheses: said, ai_provenance: { served_by: 'native', is_external: false } });
    ask('W1255 made up: ## do seeds sprout sooner in warm soil?');
    const want = shownOf(said);
    await waitFor(() => expect(screen.getByTestId('tool-result-text').textContent).toBe(want));
    //  moved on purpose 2026-12-05: W1975 (F05) - a floor-served answer is folded behind its toggle; opened to read it
    fireEvent.click(screen.getByTestId('no-model-fold-toggle'));
    const box = screen.getByTestId('tool-result-text');
    expect(within(box).getAllByRole('heading').map(h => h.textContent)).toEqual(['Hypotheses', 'Next steps']);
    expect(within(box).getAllByRole('listitem')).toHaveLength(3);
    expect([...box.querySelectorAll('strong')].map(s => s.textContent)).toEqual(['H1:', 'H2:']);
    expect(box.querySelector('em')?.textContent).toBe('W1255 made up: a frame, not an analysis.');
    expect(box.textContent).not.toContain('##');
    expect(box.textContent).not.toContain('**');
    expect(screen.queryByTestId('tool-result-json')).toBeNull();
  });

  it('G181: a request kept on the platform says so, with why, and one with nothing to say adds no line', async () => {
    const why = 'kept on the platform: what it sends speaks of a person (she)';
    serve({ hypotheses: 'Made up.', ai_provenance: { served_by: 'native', is_external: false, kept_on_platform: why } });
    ask('G181 made up: a question');
    await waitFor(() => expect(screen.getByTestId('tool-result-text')).toBeTruthy());
    expect(screen.queryByTestId('domain-kept-on-platform')).toBeNull();          // FU-3774: the outside switch is off
    act(() => setSendState({ on: true }));
    //  and in plain words: the word it was found by ("she") is the person's own, and is not shown
    expect(screen.getByTestId('domain-kept-on-platform').textContent).toBe('Not sent to an outside AI model: it speaks of a person.');
    act(() => setSendState(null));
  });

  it('shows an answer that held no text field as the server\'s JSON, as typed', async () => {
    const answer = { something_else: '## W1255 made up: not a heading', count: 2, ai_provenance: { served_by: 'native', is_external: false } };
    serve(answer);
    ask('W1255 made up: a question the route answers with no text field');
    await waitFor(() => expect(screen.getByTestId('tool-result-json').textContent?.trim()).toBe(JSON.stringify(answer, null, 2)));
    const pre = screen.getByTestId('tool-result-json');
    expect(pre.tagName).toBe('PRE');
    expect(pre.querySelector('h3, h4, h5, h6, ul, li, strong')).toBeNull();
    expect(screen.queryByTestId('tool-result-text')).toBeNull();
  });
});
