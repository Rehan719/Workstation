// W2207 (merged round R04; P9.7) - the meetings panel, rendered against answers shaped as agentic_core/org/meetings.py
// shows them: each participant marked person or AI; the AI draft labelled a draft until a person adopts it; a proposed
// decision shown by its change record's state (or "not filed" in Change Control's words), never as "decided"; actions
// are assignments (FU-2275, G17); the organiser's counts and no list of who joined when.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Meetings } from './Meetings';

const LABEL = 'AI draft from typed notes: not minutes until a person adopts them';
const M = {
  meeting_id: 'mt-aaaaaaaaaaaa', title: 'Budget', kind: 'ordinary', starts_at: '2026-12-20T10:00Z', minutes_length: 60,
  state: 'scheduled', organiser_label: "the entity's owner", you_organise: true, note_taker_label: 'P (Finance lead)',
  you_take_notes: false, your_rsvp: 'going', you_joined: false, channel_id: 'ch-aaaaaaaaaaaa',
  participants: [{ kind: 'person', label: "the entity's owner", role: 'organiser' }, { kind: 'person', label: 'P (Finance lead)', role: 'note-taker' },
    { kind: 'AI', label: "the platform's own engine (an AI)", role: 'drafts minutes from the typed notes only; adopts nothing' }],
  agenda: [{ item_id: 'it-aaaaaaaaaaaa', title: 'The budget', owner_seat: null,
    links: [{ kind: 'cca', id: null, opens: false, title: 'a link you cannot open' }],
    notes: { version: 2, text: 'Agreed to look again.' },
    decisions: [{ title: 'Raise the cap', proposer_label: "the entity's owner", change: { cca_id: 'cca-0123456789', status: 'submitted', impact_tier: 'HIGH' }, not_filed: null },
      { title: 'A reserved title', proposer_label: "the entity's owner", change: null, not_filed: 'not filed: the title is reserved' }] }],
  drafts: [{ draft_id: 'dr-aaaaaaaaaaaa', text: 'Draft: the budget was discussed.', label: LABEL }],
  minutes: null, actions: 'An action on an agenda item is an assignment (W2208): made by the organiser with the item\'s owner seat responsible, checked by a named person against its criterion.',
  counts: { going: 2, not_going: 0, joined: 1 },
};

describe('the meetings panel (W2207)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W2207 marks person and AI, labels the draft, shows decisions by their record, and no attendance list', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: '', json: async () => ({ meetings: [M], draft_label: LABEL }) }) as unknown as Response));
    render(<Meetings vsbId="vsb-a" />);
    fireEvent.click(await screen.findByRole('button', { name: /Budget/ }));
    expect(screen.getByText(/^AI: the platform's own engine/)).toBeTruthy();
    expect(screen.getAllByText(/^Person:/).length).toBe(2);
    expect(screen.getByText(LABEL)).toBeTruthy();
    expect(screen.getByText(/change record cca-0123456789: submitted/)).toBeTruthy();
    expect(screen.getByText(/not filed: the title is reserved/)).toBeTruthy();
    expect(screen.getByText('a link you cannot open')).toBeTruthy();
    //  CHANGED ON PURPOSE (G17, FU-2275): an action is an assignment now; with no owner seat on the item it cannot be given
    expect((screen.getByRole('button', { name: /Add an action/ }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByText(/Going 2 · not going 0 · joined 1/)).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/decided|joined at/i);
  });

  it('W2207 says a refusal in the server\'s words', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, statusText: '', json: async () => ({ detail: 'Nothing of that id is open to you for this, so nothing was read or changed.' }) }) as unknown as Response));
    render(<Meetings vsbId="vsb-b" />);
    //  after R04 (2026-12-06): wait for what the alert says, not only for the alert (test_w1014)
    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('Nothing of that id is open to you'));
  });
});
