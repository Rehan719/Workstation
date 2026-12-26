// G160 (P17.16; FU-3064) - a page that starts a run says the run is kept, BEFORE it is started, and the two live feeds,
// which keep none, do not say it. Each page is rendered as a person first meets it (every read answered empty); the
// Factory's line is drawn once a production line is chosen, Genesis's and a project's where their run is started, so those
// three, and every page's place in the source, are held by integration_tests/test_g160_p17_completion.py.
import { render, screen } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { KEPT_DAYS, RUN_KEPT } from '../components/RunKept';
import AgentHubPanel from '../components/organism/AgentHubPanel';
import { CEOChat } from '../pages/CEOChat';
import { IntelligenceLab } from '../pages/IntelligenceLab';
import { DesignDevEngine } from '../pages/developers/DesignDevEngine';
import { DigitalReactor } from '../pages/developers/DigitalReactor';
import { VSBSpawnStudio } from '../pages/enterprise/VSBSpawnStudio';
import { AuthorshipEngine } from '../pages/synthesis/AuthorshipEngine';
import { SynthesisNexus } from '../pages/synthesis/SynthesisNexus';
import { SynthesisStudio } from '../pages/synthesis/SynthesisStudio';

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 200, headers: { 'Content-Type': 'application/json' } })));
  Element.prototype.scrollIntoView = vi.fn();
});

const show = (P: React.ComponentType) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter><P /></MemoryRouter>
  </QueryClientProvider>);

const PAGES: [string, React.ComponentType][] = [
  ['IntelligenceLab', IntelligenceLab], ['DesignDevEngine', DesignDevEngine], ['AuthorshipEngine', AuthorshipEngine],
  ['SynthesisNexus', SynthesisNexus], ['DigitalReactor', DigitalReactor], ['VSBSpawnStudio', VSBSpawnStudio],
  ['CEOChat', CEOChat], ['SynthesisStudio', SynthesisStudio],
];

describe('what a run keeps is said before it is started', () => {
  it.each(PAGES)('%s says it once', async (_name, P) => {
    show(P);
    const said = await screen.findAllByTestId('run-kept');
    expect(said).toHaveLength(1);
    expect(said[0]).toHaveTextContent(RUN_KEPT);
    expect(RUN_KEPT).toContain(`up to ${KEPT_DAYS} days`);
  });

  it('a live feed keeps no run, and says none', () => {
    show(AgentHubPanel as React.ComponentType);
    expect(screen.queryByTestId('run-kept')).toBeNull();
  });
});
