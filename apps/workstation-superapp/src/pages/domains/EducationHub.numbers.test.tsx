// W1256 - the Education hub's numbers are number fields, checked on the page, and a field the server refuses is said
// by the name the form gives it.
//
// On the live site a duration that was not a number reached the lesson-plan route, and the page showed its field check
// as it came: "duration_minutes: Input should be a valid integer, unable to parse string as an integer". The
// duration, the course length and the number of objectives are now number fields with the range the education route
// works in (education.py clamps them to 20-180 minutes, 4-52 weeks and 3-10 objectives), a value outside it is said
// before anything is sent, and a 422 is said as a sentence naming the field. This mounts the real hub against its
// reads (EducationHub.fixture.json, W1004's capture) and the lesson-plan route's own 422 for a duration it could not
// read (EducationHub.fieldcheck.fixture.json, captured by w1256's capture.py).
// Capture (W1769): EducationHub.fieldcheck.fixture.json - its capture script is not kept; how it was captured: W1256:
// the education router's answer to POST /api/v1/education/lesson-plan with a duration that is not a whole number, and
// with none, on a fresh temporary data root (the fixture's _captured_by); the script was not kept.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import captured from './EducationHub.fixture.json';
import refused from './EducationHub.fieldcheck.fixture.json';
import { EducationHub } from './EducationHub';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const axiosRefusal = (status: number, data: unknown) =>
  Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });

function serve() {
  const reads: Record<string, Reply> = {
    '/api/v1/education/frameworks': ok(captured.frameworks), '/api/v1/education/tools': ok(captured.tools),
    '/api/v1/native-ai/status': ok(captured.serving),
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = reads[url] ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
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

const AGAIN = 'Nothing was sent: change it and press Generate lesson plan again.';
const press = () => fireEvent.click(screen.getByRole('button', { name: /Generate lesson plan/ }));
const said = () => screen.getByTestId('tool-error').textContent;

describe('EducationHub, numbers checked on the page and a refused field named', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('the lesson\'s duration is a number field in the route\'s range, and a duration outside it is said before anything is sent', async () => {
    serve();
    const post = vi.spyOn(axios, 'post');
    mount();
    const d = screen.getByLabelText('Duration (minutes)') as HTMLInputElement;
    expect([d.type, d.min, d.max, d.value]).toEqual(['number', '20', '180', '60']);
    fireEvent.change(screen.getByLabelText('Topic'), { target: { value: 'W1256 made up: photosynthesis' } });

    //  a number field holds nothing when what was typed is not a number
    fireEvent.change(d, { target: { value: '' } });
    press();
    await waitFor(() => expect(said()).toBe(`“Duration (minutes)” needs a whole number from 20 to 180. ${AGAIN}`));
    fireEvent.change(d, { target: { value: '45.5' } });
    press();
    await waitFor(() => expect(said()).toBe(`“Duration (minutes)” needs a whole number from 20 to 180, and “45.5” is not one. ${AGAIN}`));
    fireEvent.change(d, { target: { value: '500' } });
    press();
    await waitFor(() => expect(said()).toBe(`“Duration (minutes)” needs a whole number from 20 to 180, and 500 is outside that. ${AGAIN}`));
    expect(post).not.toHaveBeenCalled();
  });

  it('sends a whole number as a number, and says the route\'s own field check as a sentence naming the field', async () => {
    serve();
    const post = vi.spyOn(axios, 'post').mockRejectedValue(
      axiosRefusal(refused.lesson_plan_not_a_number.status, refused.lesson_plan_not_a_number.body));
    mount();
    fireEvent.change(screen.getByLabelText('Topic'), { target: { value: 'W1256 made up: photosynthesis' } });
    fireEvent.change(screen.getByLabelText('Duration (minutes)'), { target: { value: '45' } });
    press();
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    expect((post.mock.calls[0][1] as Record<string, unknown>).duration_minutes).toBe(45);
    await waitFor(() => expect(said()).toBe(
      'The form was not accepted: “Duration (minutes)” needs a whole number. Change it and press Generate lesson plan again.'));
    expect(said()).not.toContain('duration_minutes');
    expect(said()).not.toContain('Input should be');
  });

  it('names a field the form does not show in words, keeps the server\'s words for a check with no plain reading, and says any other refusal as before', async () => {
    serve();
    const post = vi.spyOn(axios, 'post')
      .mockRejectedValueOnce(axiosRefusal(422, { detail: [
        { type: 'missing', loc: ['body', 'class_size'], msg: 'Field required' },
        { type: 'w1256_made_up', loc: ['body', 'topic'], msg: 'W1256 made up: a check with no plain reading' },
      ] }))
      .mockRejectedValueOnce(axiosRefusal(422, { detail: 'W1256 made up: a sentence the route wrote' }));
    mount();
    fireEvent.change(screen.getByLabelText('Topic'), { target: { value: 'W1256 made up: photosynthesis' } });
    press();
    await waitFor(() => expect(said()).toBe('The form was not accepted: “class size” needs to be filled in; “Topic” was '
      + 'not accepted (the server said: W1256 made up: a check with no plain reading). Change them and press Generate '
      + 'lesson plan again.'));
    press();
    await waitFor(() => expect(said()).toBe('W1256 made up: a sentence the route wrote'));
    expect(post).toHaveBeenCalledTimes(2);
  });

  it('gives each tab its own form: what was typed on one is not carried to the next', async () => {
    serve();
    mount();
    fireEvent.change(screen.getByLabelText('Subject'), { target: { value: 'W1256 made up: a subject for lessons' } });
    fireEvent.click(screen.getByRole('button', { name: 'Curriculum' }));
    await waitFor(() => expect((screen.getByLabelText('Subject') as HTMLInputElement).value).toBe('Introduction to Machine Learning'));
    const weeks = screen.getByLabelText('Duration (weeks)') as HTMLInputElement;
    expect([weeks.type, weeks.min, weeks.max, weeks.value]).toEqual(['number', '4', '52', '12']);
    const objectives = screen.getByLabelText('Learning objectives') as HTMLInputElement;
    expect([objectives.type, objectives.min, objectives.max, objectives.value]).toEqual(['number', '3', '10', '6']);
    fireEvent.click(screen.getByRole('button', { name: 'Lessons' }));
    await waitFor(() => expect((screen.getByLabelText('Subject') as HTMLInputElement).value).toBe('Biology'));
  });
});
