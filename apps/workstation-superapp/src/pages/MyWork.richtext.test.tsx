// W1255 — an item opened in My Work is rendered as formatted text, through the shared renderer.
//
// The Owner's live test of 2026-11-27 found items opened in My Work printed as raw markdown: the page set a saved
// output, and each prior version of it, in a <pre> as it was saved. Both are rendered by components/RichText.tsx now;
// what the person asked is shown as typed. A made-up output is saved here the way a tool saves one (saveOutput), signed
// out as shipped, and the real page is mounted over it.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it } from 'vitest';

import { RichText } from '../components/RichText';
import { saveOutput, signInNow } from '../lib/outputHistory';   // W1690 - a save names its sign-in
import { MyWork } from './MyWork';

const TITLE = 'W1255 made up: a plan for a tool library';
const ASKED = 'W1255 made up: ## my own words, as I typed them';
const OUTPUT = '## Aims\n- lend tools for a week\n- track who has each one\n\n## First steps\nOpen on **Saturdays**.';
const PRIOR = '## Aims\n- lend tools';

//  the text as the shared renderer shows it, read off a render of its own
const shownOf = (text: string) => {
  const r = render(<RichText text={text} />);
  const said = r.container.textContent ?? '';
  r.unmount();
  return said;
};

describe('MyWork, an opened item rendered as formatted text', () => {
  beforeEach(() => {
    localStorage.clear();
    saveOutput({ kind: 'domain-tool', title: TITLE, domain: 'education', endpoint: '/api/v1/education/lesson-plan',
                 input: ASKED, output: OUTPUT, provenance: { served_by: 'native', is_external: false },
                 versions: [{ output: PRIOR, refinedAt: 1764201600000 }], refineCount: 1 }, signInNow());
  });

  it('renders the saved output and a prior version with no markdown marker left, and what was asked as typed', async () => {
    render(<MemoryRouter><MyWork /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText(TITLE).textContent).toBe(TITLE));
    fireEvent.click(screen.getByText(TITLE));
    const want = shownOf(OUTPUT);
    await waitFor(() => expect(screen.getByTestId('mywork-output').textContent).toBe(want));
    const box = screen.getByTestId('mywork-output');
    expect(within(box).getAllByRole('heading').map(h => h.textContent)).toEqual(['Aims', 'First steps']);
    expect(within(box).getAllByRole('listitem')).toHaveLength(2);
    expect(box.querySelector('strong')?.textContent).toBe('Saturdays');
    expect(box.textContent).not.toContain('##');
    expect(screen.getByText(`Asked: ${ASKED}`).querySelector('h3, h4, h5, h6')).toBeNull();
    //  a prior version, opened, is rendered the same way
    fireEvent.click(screen.getByRole('button', { name: /^v0 · / }));
    const prior = shownOf(PRIOR);
    await waitFor(() => expect(screen.getByTestId('mywork-version-output').textContent).toBe(prior));
    expect(within(screen.getByTestId('mywork-version-output')).getAllByRole('heading').map(h => h.textContent)).toEqual(['Aims']);
  });
});
