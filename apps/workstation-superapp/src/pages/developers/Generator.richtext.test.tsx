// W1255 — the Generator shows prose as formatted text and code as typed.
//
// The Owner's live test of 2026-11-27 found the Generator's answer printed as raw markdown: with no model, the built-in
// rules answer with a frame of headings and lists whatever format was asked for, and the page set every artefact in a
// <pre>. Prose is rendered by components/RichText.tsx now: an artefact asked for as markdown, and whatever the built-in
// rules or a template composed. Code a model wrote in any other format is code, and stays in a <pre> as typed, so a
// "# comment" is never made a heading. The captured artefact is W1006's (Generator.fixture.json); the model-served
// answers here are that answer with its output and what served it made up.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { RichText } from '../../components/RichText';
import captured from './Generator.fixture.json';
import { Generator } from './Generator';

const PRODUCE = '/api/v1/generator/produce';
const produced = captured.produced.body as Record<string, unknown> & { output: string };

//  the text as the shared renderer shows it, read off a render of its own
const shownOf = (text: string) => {
  const r = render(<RichText text={text} />);
  const said = r.container.textContent ?? '';
  r.unmount();
  return said;
};

function serve(body: Record<string, unknown>) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url !== PRODUCE) return { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served: ${url}` }) };
    return { ok: true, status: 200, statusText: '', json: async () => body };
  }));
}

function generate() {
  render(<MemoryRouter><Generator /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText('Artefact specification'), {
    target: { value: 'W1255 made up: a script that counts the lines of a file' } });
  fireEvent.click(screen.getByRole('button', { name: /Generate/ }));
}

describe('Generator, prose rendered and code shown as typed', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('renders the built-in rules\' frame as formatted text, whatever format was asked for', async () => {
    expect([produced.format, produced.served_by]).toEqual(['python', 'native']);
    serve(produced);
    generate();
    const want = shownOf(produced.output);
    await waitFor(() => expect(screen.getByTestId('generator-artefact-text').textContent).toBe(want));
    const box = screen.getByTestId('generator-artefact-text');
    expect(within(box).getAllByRole('heading').length).toBeGreaterThan(0);
    expect(box.textContent).not.toContain('##');
    expect(screen.queryByTestId('generator-artefact-code')).toBeNull();
  });

  it('shows code a model wrote as typed, so a "# comment" stays a comment', async () => {
    const code = '# W1255 made up: count the lines\nimport sys\n\n- not a list item\nprint(len(open(sys.argv[1]).readlines()))';
    serve({ ...produced, served_by: 'ollama:w1255-local', is_external: false, output: code });
    generate();
    await waitFor(() => expect(screen.getByTestId('generator-artefact-code').textContent).toBe(code));
    expect(screen.getByTestId('generator-artefact-code').tagName).toBe('PRE');
    expect(screen.getByTestId('generator-artefact-code').querySelector('h3, h4, h5, h6, ul, li')).toBeNull();
    expect(screen.queryByTestId('generator-artefact-text')).toBeNull();
  });

  it('renders markdown a model wrote as formatted text', async () => {
    const doc = '# W1255 made up: a guide\n\n## Steps\n- open the file\n- count its lines';
    serve({ ...produced, format: 'markdown', served_by: 'ollama:w1255-local', is_external: false, output: doc });
    generate();
    const want = shownOf(doc);
    await waitFor(() => expect(screen.getByTestId('generator-artefact-text').textContent).toBe(want));
    const box = screen.getByTestId('generator-artefact-text');
    expect(within(box).getAllByRole('heading').map(h => h.textContent)).toEqual(['W1255 made up: a guide', 'Steps']);
    expect(within(box).getAllByRole('listitem')).toHaveLength(2);
    expect(screen.queryByTestId('generator-artefact-code')).toBeNull();
  });
});
