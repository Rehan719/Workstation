// W1728 and W1813 (P5.21 clauses 1, 2 and 4) - the children's approval pack draws its own sections whole: each tool's
// receives and retains (W1728) and a link to its screen, held behind the gate (W1813), and each learner text in the
// pack, its key, its state and its words, not only their count (W1813). Rendered against the pack's route as the
// scholar read it (ChildrenApprovalPack.fixture.json, pack_1813, captured by w1728_capture.py with one learner text;
// the pack's own words replaced by made-up ones, the structure, the fingerprint and the screens' addresses as the
// route answered them; nothing in it is approved).
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ChildrenApprovalPack.fixture.json';
import { ChildrenApprovalPack } from './ChildrenApprovalPack';

const PACK = '/api/v1/scholar-review/pack';
const P = captured.pack_1813.body;
const ROSTER: [string, { name: string }][] = [['w1813-made-up-scholar', { name: 'W1813 made-up scholar' }]];

function serve(body: unknown) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => (url === PACK
    ? { ok: true, status: 200, statusText: '', json: async () => body }
    : { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served here: ${url}` }) }) as unknown as Response));
}

describe('ChildrenApprovalPack draws its own sections whole (W1728, W1813)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('says what each tool receives and retains, and links each tool to its held screen', async () => {
    serve(P);
    render(<ChildrenApprovalPack roster={ROSTER} chosen="" />);
    await waitFor(() => expect(screen.getAllByTestId('pack-tool')).toHaveLength(P.sections.tools.length));
    expect(screen.getAllByTestId('pack-tool-receives').map(p => p.textContent)).toEqual(
      P.sections.tools.map(t => `What it receives: ${t.receives}`));
    expect(screen.getAllByTestId('pack-tool-retains').map(p => p.textContent)).toEqual(
      P.sections.tools.map(t => `What it retains: ${t.retains}`));
    expect(screen.getAllByTestId('pack-tool-screen').map(b => b.textContent)).toEqual(
      P.sections.tools.map(t => `Its screen, held until the gate opens: ${t.screen}`));
    expect(P.sections.tools.every(t => t.screen.startsWith('/children/'))).toBe(true);
    // W1976 (F06) - each tool's own questions, as the pack holds them
    await waitFor(() => expect(screen.getAllByTestId('pack-tool-questions')[0].textContent).toContain('W1813 made up: question 1 of tool 5'));
  });

  it('draws each learner text in the pack, with its key and state, not only their count', async () => {
    serve(P);
    render(<ChildrenApprovalPack roster={ROSTER} chosen="" />);
    await waitFor(() => expect(screen.getAllByTestId('pack-learner-text')).toHaveLength(P.sections.learner_content.length));
    expect(P.sections.learner_content.length).toBeGreaterThan(0);
    for (const i of P.sections.learner_content) {
      expect(screen.getByText(i.body)).toBeTruthy();
      expect(screen.getByText(`${i.content_key} (${i.surface}) — ${String(i.state).replace(/_/g, ' ')}`)).toBeTruthy();
    }
    expect(screen.queryByTestId('pack-learner-none')).toBeNull();
  });

  it('says a pack with no learner text as one with none, and a withheld one as withheld', async () => {
    serve({ ...P, sections: { ...P.sections, learner_content: [] }, counts: { ...P.counts, learner_content: 0 } });
    const view = render(<ChildrenApprovalPack roster={ROSTER} chosen="" />);
    await waitFor(() => expect(screen.getByTestId('pack-learner-none').textContent).toBe('None is in the review store yet.'));
    view.unmount();
    serve({ ...P, sections: { ...P.sections, learner_content: [] }, learner_content_withheld: 2,
            learner_content_basis: 'w1813 made up: why they are withheld' });
    render(<ChildrenApprovalPack roster={ROSTER} chosen="" />);
    await waitFor(() => expect(screen.getByTestId('pack-learner-none').textContent).toBe('2 learner texts, withheld from you.'));
    expect(screen.queryAllByTestId('pack-learner-text')).toHaveLength(0);
  });
});
