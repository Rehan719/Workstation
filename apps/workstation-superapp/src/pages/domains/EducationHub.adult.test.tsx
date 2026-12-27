// W1261 (the Owner's ruling 4 of 2026-11-27) — the Education forms' confirmation that the learners are adults, rendered.
//
// Education may use an external AI model only when the person confirms that the learners are adults and that no child's
// details were entered. Each Education form shows that confirmation before it is sent: unticked when the form opens,
// sent with one request only (as JSON true when ticked, false when not), unticked again as that request goes, and
// unticked when the person moves to another form. Nothing of it is kept. The route's answer says whether the request
// could leave and why, and the form prints that sentence. This mounts the real hub against its reads' captured answers
// (EducationHub.fixture.json) and answers each form's POST itself.
//
// CHANGED ON PURPOSE by the Owner's ruling of 27 December 2026 ("Yes, tick each request"): the confirmation is part of the
// one tick box a request needs (components/SendOutside.tsx), shown only when an outside AI is turned on and a tick could
// send something. These tests say so to the page (setSendState), as the server would; the last says what is shown without.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import { ADULT_LEARNERS_CONFIRMATION } from '../../components/AdultLearnersConfirm';
import { setSendState } from '../../lib/sendOutside';
import captured from './EducationHub.fixture.json';
import { EducationHub } from './EducationHub';
//  AdultLearnersConfirm builds its ids from the testId the page passes ('adult-learners'), so they are built here too
const ADULT = 'adult-learners';

const KEPT_IN = 'Answered on this platform only. Education material may carry children\'s data, so this request is not sent '
  + `to an external AI model unless you tick "${ADULT_LEARNERS_CONFIRMATION}" before you send it, and only when that is true.`;

const DOORS = ['lesson-plan', 'curriculum', 'assessment', 'feedback'].map(x => `POST /api/v1/education/${x}`);

function serve(possible = true) {
  setSendState(possible ? { possible, to: 'anthropic', doors: DOORS } : null);
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const body = url === '/api/v1/education/frameworks' ? captured.frameworks
      : url === '/api/v1/education/tools' ? captured.tools
      : url === '/api/v1/native-ai/status' ? captured.serving : {};
    return { ok: true, status: 200, statusText: '', json: async () => body };
  }));
  // the form's POST is axios's: answered with what the route says when nothing may leave
  return vi.spyOn(axios, 'post').mockResolvedValue({ data: {
    lesson_plan: 'w1261 plan', curriculum: 'w1261 curriculum', ai_provenance: { served_by: 'native' },
    external_ai: { data_class: null, may_leave: false, adult_learners_confirmed: false, said: KEPT_IN, basis: 'w1261' },
  } } as never);
}

function mount() {
  render(
    <MemoryRouter>
      <AdaptiveUIProvider>
        <EducationHub />
      </AdaptiveUIProvider>
    </MemoryRouter>,
  );
}

const box = () => screen.getByRole('checkbox', { name: (n: string) => n.includes(ADULT_LEARNERS_CONFIRMATION) }) as HTMLInputElement;
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const sent = (post: any, i: number) => post.mock.calls[i][1] as Record<string, unknown>;

describe('the Education forms\' confirmation that the learners are adults, rendered', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    setSendState(null);
  });

  it('is unticked when a form opens, sent with one request only, and unticked again as that request goes', async () => {
    const post = serve();
    mount();
    expect(box().checked).toBe(false);
    expect(screen.getByTestId(`${ADULT}-said`).textContent).toContain('Not ticked, so this request is answered on this platform only');
    fireEvent.change(screen.getByLabelText('Topic'), { target: { value: 'w1261 photosynthesis' } });
    fireEvent.click(box());
    expect(box().checked).toBe(true);
    expect(screen.getByTestId(`${ADULT}-said`).textContent).toContain('Ticked for this request only');
    //  G181: after the tick a request may leave, so what the platform does not recognise is said there too
    expect(screen.getByTestId(`${ADULT}-said`).textContent).toContain('It does not recognise everything');
    fireEvent.click(screen.getByText('Generate lesson plan'));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    expect(post.mock.calls[0][0]).toBe('/api/v1/education/lesson-plan');
    expect(sent(post, 0).adult_learners_confirmed).toBe(true);
    await waitFor(() => expect(box().checked).toBe(false));
    //  the next request asks again: sent unticked, it says false, and the route's sentence is printed with the answer
    fireEvent.click(screen.getByText('Generate lesson plan'));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(2));
    expect(sent(post, 1).adult_learners_confirmed).toBe(false);
    await waitFor(() => expect(screen.getByTestId('domain-external-ai').textContent).toBe(KEPT_IN));
  });

  it('is unticked again when the person moves to another form, and each form shows it', async () => {
    const post = serve();
    mount();
    fireEvent.click(box());
    expect(box().checked).toBe(true);
    for (const tab of ['Curriculum', 'Assessment', 'Marking', 'Lessons']) {
      fireEvent.click(screen.getByRole('button', { name: tab }));
      await waitFor(() => expect(box().checked).toBe(false));
      expect(screen.getAllByRole('checkbox', { name: (n: string) => n.includes(ADULT_LEARNERS_CONFIRMATION) })).toHaveLength(1);
    }
    fireEvent.click(screen.getByRole('button', { name: 'Curriculum' }));
    fireEvent.click(screen.getByText('Design curriculum'));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    expect(post.mock.calls[0][0]).toBe('/api/v1/education/curriculum');
    expect(sent(post, 0).adult_learners_confirmed).toBe(false);
  });
  it('is not shown when no send is possible, and the form then says the learners are not confirmed', async () => {
    const post = serve(false);
    mount();
    expect(screen.queryAllByRole('checkbox', { name: (n: string) => n.includes(ADULT_LEARNERS_CONFIRMATION) })).toHaveLength(0);
    fireEvent.change(screen.getByLabelText('Topic'), { target: { value: 'w1261 photosynthesis' } });
    fireEvent.click(screen.getByText('Generate lesson plan'));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    expect(sent(post, 0).adult_learners_confirmed).toBe(false);
  });
});
