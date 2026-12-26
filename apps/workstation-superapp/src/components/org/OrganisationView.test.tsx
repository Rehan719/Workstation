// W2203 (merged round R02; P9.3 clauses 4-5) - the organisation view, rendered against the route's own answers
// (OrganisationView.fixture.json, captured by scripts/round_tools/captures/w2202_capture.py on a fresh store with
// made-up accounts): every seat in a screen-reader table, a vacant seat as vacant, a person's seat by its label, each AI
// seat as AI and a platform resource with the census's own values, no assignments counted where none exist, and a
// refusal said in the server's own words with nothing drawn.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OrganisationView.fixture.json';
import { OrganisationView } from './OrganisationView';

type Reply = { status: number; body: unknown };

function serve(reply: Reply) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    return { ok: reply.status < 400, status: reply.status, statusText: '', json: async () => reply.body };
  }));
  return asked;
}

describe("OrganisationView, rendered against the organisation route's own answers", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws every seat in one table: vacant as vacant, a person by label, AI as a platform resource', async () => {
    const asked = serve({ status: 200, body: captured.owner });
    render(<OrganisationView vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('org-seats-table').querySelectorAll('tbody tr').length)
      .toBe(captured.owner.seats.length));
    expect(asked).toEqual([`/api/v1/org/${captured.vsb_id}/view`]);
    const vacant = captured.owner.seats.find(s => s.filled_by === 'vacant')!;
    const person = captured.owner.seats.find(s => s.filled_by === 'person')!;
    expect(screen.getByTestId(`org-seat-${vacant.seat_id}`).textContent).toContain('vacant');
    expect(screen.getByTestId(`org-seat-${person.seat_id}`).textContent).toContain(person.label!);
    expect(screen.getByTestId('org-seats-table').querySelector('caption')).not.toBeNull();
    expect(screen.getByTestId('org-vacancies').textContent).toContain(`${captured.owner.vacancies} of`);
    expect(screen.getByTestId('org-basis-seats').textContent).toBe(captured.owner.basis.seats);
  });

  it("labels each AI seat as AI and shows the census's registered and executable values as they are", async () => {
    serve({ status: 200, body: captured.owner });
    render(<OrganisationView vsbId={captured.vsb_id} />);
    const ai = captured.owner.ai_resources[0];
    await waitFor(() => expect(screen.getByTestId(`org-ai-${ai.seat_id}`).textContent).toContain(ai.said));
    expect(ai.said).toMatch(/^AI: .*a platform resource; not a person$/);
    const run = ai.what_it_can_run[0];
    expect(screen.getByTestId(`org-ai-${ai.seat_id}`).textContent).toContain(String(run.executable));
    expect(screen.getByTestId(`org-ai-${ai.seat_id}`).textContent).not.toContain('ran on a recorded path');
    expect(screen.getByTestId('org-basis-ai').textContent).toBe(captured.owner.basis.ai_resources);
  });

  it('says no assignments yet and lists no service identity as a seat', async () => {
    serve({ status: 200, body: captured.owner });
    render(<OrganisationView vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('org-assignments').textContent).toBe(captured.owner.assignments_by_seat));
    expect(screen.getByTestId('org-service-identities').textContent).toContain(captured.owner.basis.service_identities);
    expect(screen.getByTestId('organisation-view').textContent).not.toMatch(/score|rank/i);
  });

  it('lists each service identity in the server\'s own words, live or revoked, never as a seat (G136c)', async () => {
    serve({ status: 200, body: { ...captured.owner, service_identities: [
      { said: 'service identity: entity', kind: 'entity_service', revoked: false, seat: false, counted_as_person: false },
      { said: 'service identity: ivva', kind: 'ivva_service', revoked: true, seat: false, counted_as_person: false }] } });
    render(<OrganisationView vsbId={captured.vsb_id} />);
    const list = await waitFor(() => screen.getByTestId('org-service-identities'));
    const items = Array.from(list.querySelectorAll('li')).map(li => li.textContent);
    expect(items).toEqual(['service identity: entity', 'service identity: ivva (revoked)']);
    expect(list.textContent).not.toContain('undefined');
  });

  it("shows the holder their own seat's terms only", async () => {
    serve({ status: 200, body: captured.as_holder });
    render(<OrganisationView vsbId={captured.vsb_id} />);
    const mine = captured.as_holder.seats.find(s => s.terms)!;
    await waitFor(() => expect(screen.getByTestId(`org-seat-${mine.seat_id}`).textContent).toContain('appointed on'));
    expect(captured.as_holder.seats.filter(s => s.terms).length).toBe(1);
  });

  it("says a non-member's refusal and a held read in the server's own words and draws nothing", async () => {
    serve({ status: 404, body: { detail: captured.not_member } });
    const { unmount } = render(<OrganisationView vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('org-view-unread').textContent).toContain(captured.not_member));
    expect(screen.queryByTestId('org-seats-table')).toBeNull();
    unmount();
    serve({ status: 423, body: { detail: captured.held } });
    render(<OrganisationView vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('org-view-unread').textContent).toContain(captured.held));
  });
});
