// G168 (FU-3445) - THE TEACHING CIRCLE, THE RECITATION TOOLS, WORSHIP AND THE SCIENCE TABS: each sentence a learner, a
// teacher or a researcher acts on, read where it is drawn. The routes' shapes with made-up data; no Qur'anic text, no
// real reciter and no outside address is in it, and the microphone is a stand-in that hands over a made-up take.
// Capture (W1769): ScienceGmp.g83.fixture.json - its capture script is not kept; how it was captured:
// integration_tests/test_g83_records.py::test_g83_p1025_ (G83, FU-2820) captures GET /api/v1/science/gmp/panel's
// answers with sign-in on by monkeypatch, made-up accounts and stores in the test's folder, its instants fixed, and
// compares the fixture with them on every run (G83_CAPTURE=1 writes it again).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('../components/HearYourself', () => ({
  HearYourself: ({ onTake }: { onTake?: (t: Blob | null) => void }) => {
    const b = new Blob([new Uint8Array([1, 2, 3])], { type: 'audio/webm' });
    Object.defineProperty(b, 'arrayBuffer', { value: async () => new ArrayBuffer(3) });
    return <button type="button" onClick={() => onTake?.(b)}>made-up take</button>;
  },
}));

import { AIAnswersForReview } from '../components/qep/AIAnswersForReview';
import { CircleCoursework } from '../components/qep/CircleCoursework';
import { CirclePanel } from '../components/qep/CirclePanel';
import { PracticeTake } from '../components/qep/PracticeTake';
import { ReferencePlayer } from '../components/qep/ReferencePlayer';
import { KeepForTeacher, SpotChecks } from '../components/qep/SpotChecks';
import { Worship } from '../components/qep/Worship';
import { DOSSIERS_URL, DOSSIER_URL, ScienceDossier, TYPES_URL } from '../components/science/ScienceDossier';
import { ScienceAtlas } from '../components/science/ScienceAtlas';
import { GMP_PANEL_URL, ScienceGmp } from '../components/science/ScienceGmp';
import gmp from '../components/science/ScienceGmp.g83.fixture.json';
import { NAVIGATOR_URL, PATTERNS_URL, ScienceIncrements } from '../components/science/ScienceIncrements';
import { HELD_URL, ScienceObservatory, TOPICS_URL } from '../components/science/ScienceObservatory';
import { DEVICE_FEATURES_ROUTE } from '../lib/deviceHold';
import { SCOPE_ROUTE } from '../lib/recitationScoring';
import { no, ok, serve } from './__tests__/answers';

const press = (id: string) => fireEvent.click(screen.getByTestId(id));
const LABEL: any = { label: 'made-up label: AI-generated', spot_check: 'made-up spot-check', never: 'made-up never',
  scope: { version: 1, assessed: ['a made-up rule'], not_assessed_said: 'made-up not assessed' },
  confidence: { said: 'made-up confidence', rules: [] }, sources: [{ id: 'made-up', said: 'made-up source' }] };

describe('G168 the circle and the recitation tools say what was refused and what is not there', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); });

  it('G168 a circle that was closed says so, and a scholar with no kept answer is told none is kept', async () => {
    serve({ 'GET /api/v1/qep/circle': ok({ as: 'learner', basis: 'made-up', circle: null, assignments: [], shares: [], closed: { said: 'made-up: your circle was closed on 2026-12-01' } }),
      'GET /api/v1/qep/notes': ok({ notes: [] }), 'GET /api/v1/qep/ask-scholar-ai/answers': ok({ answers: [], as_scholar: true, basis: 'made-up basis' }) });
    render(<><CirclePanel signedIn onPractise={() => undefined} /><AIAnswersForReview chosen="made-up" chosenName="Made-up Scholar" /></>);
    await waitFor(() => expect(screen.getByTestId('qep-circle-closed').textContent).toBe('made-up: your circle was closed on 2026-12-01'));
    await waitFor(() => expect(screen.getByTestId('scholar-ai-answers-none').textContent).toBe('No AI answer is kept.'));
  });

  it('G168 an announcement the server refuses is said, and a spot-check result that could not be removed or kept is said', async () => {
    serve({ 'GET /api/v1/qep/circle/coursework': ok({ as: 'educator', circle: 'c-1', lesson_assignments: [], announcements: [], feedback: [],
      feedback_basis: 'made-up', basis: 'made-up' }), 'POST /api/v1/qep/circle/announcements': no('made-up: an announcement needs words', 422),
      'GET /api/v1/qep/circle/kept-results': ok({ as: 'learner', says: {}, basis: 'made-up basis', ai_label: LABEL, kept_results: [{ id: 'k-1',
        verse: '1:2', made_on: '2026-12-01', kept_on: '2026-12-02', findings: [], spot_check: null, said: 'made-up: not looked at' },
        { id: 'k-2', verse: '1:3', made_on: '2026-12-01', kept_on: '2026-12-02', findings: [], assessed_said: 'made-up: two rules were assessed', spot_check: null, said: 'made-up' }] }),
      'DELETE /api/v1/qep/circle/kept-results/k-1': no('made-up: it was removed already'),
      'POST /api/v1/qep/circle/kept-results': no('made-up: you are in no circle') });
    render(<><CircleCoursework learners={[]} shares={[]} /><SpotChecks />
      <KeepForTeacher offered={{ verse: '1:2', made_on: '2026-12-01', scope_version: 1, findings: [], seal: 'made-up', consent_said: 'made-up consent' }} /></>);
    fireEvent.click(await screen.findByTestId('qep-announce'));
    await waitFor(() => expect(screen.getByTestId('qep-coursework-msg').textContent).toBe('made-up: an announcement needs words'));
    //  joined with G167: a kept result says which rules were assessed, and that none was when the answer did not say
    await waitFor(() => expect(screen.getAllByTestId('qep-kept-assessed').map(e => e.textContent)).toEqual(
      ['Not assessed: the answer did not say which rules were assessed.', 'made-up: two rules were assessed']));
    fireEvent.click(screen.getAllByTestId('qep-kept-remove')[0]);
    await waitFor(() => expect(screen.getByTestId('qep-spot-msg').textContent).toBe('made-up: it was removed already'));
    press('recitation-keep-consent');
    press('recitation-keep-send');
    await waitFor(() => expect(screen.getByTestId('recitation-keep-msg').textContent).toBe('made-up: you are in no circle'));
  });

  it('G168 a practice take says no model is installed, and a refused take is said to be not assessed', async () => {
    vi.stubGlobal('OfflineAudioContext', class { destination = {}; async decodeAudioData() { return { duration: 0.5 }; }
      createBufferSource() { return { buffer: null, connect() {}, start() {} }; } async startRendering() { return { getChannelData: () => new Float32Array(8) }; } });
    serve({ [`GET ${DEVICE_FEATURES_ROUTE}`]: ok({ hold: 'H00', open: true, said: 'made-up' }),
      [`GET ${SCOPE_ROUTE}`]: ok({ hold: 'H00', open: true, said: 'made-up', model: { installed: false, said: 'made-up: no acoustic model is installed' } }),
      'POST /api/v1/qep/circle/events/ev-1/practice/1/2': no('made-up: no model is installed', 503) });
    render(<PracticeTake eventId="ev-1" label={LABEL} />);
    await waitFor(() => expect(screen.getByTestId('qep-practice-model').textContent).toBe('made-up: no acoustic model is installed'));
    fireEvent.change(screen.getByTestId('qep-practice-verse'), { target: { value: '1:2' } });
    fireEvent.click(screen.getByText('made-up take'));
    press('qep-practice-send');
    await waitFor(() => expect(screen.getByTestId('qep-practice-refusal').textContent).toContain('made-up: no model is installed'));
    expect(screen.queryByTestId('qep-practice-result')).toBeNull();
  });

  it('G168 a recitation with no timing for the verse says it cannot be played by itself', async () => {
    serve({ 'GET /api/v1/qep/recitation/reciters': ok({ reciters: [{ id: 7, name: 'Made-up reciter' }] }),
      'GET /api/v1/qep/recitation/audio/1': ok({ audio_url: null, verses: [], play_notice: 'made-up' }) });
    render(<ReferencePlayer verseRef="1:2" />);
    fireEvent.click(await screen.findByText('Listen to a reference recitation'));
    await waitFor(() => expect(screen.getByTestId('listen-no-timing').textContent).toBe(
      'The publisher gives no timing for 1:2, so this verse cannot be played by itself.'));
  });

  it('G168 the deeds log says what it never does, a refused entry is said, and a reminder is said at its time', async () => {
    serve({ 'GET /api/v1/qep/worship/prayer-times': ok({ methods: [{ method_id: 'mwl', name: 'Muslim World League', fajr_angle: 18, isha_angle: 17, isha_minutes: null }],
      asr_rules: [{ rule_id: 'standard', name: 'made-up standard rule', factor: 1 }], calculated: 'made-up', reminders: 'made-up reminders', not_calculable: 'made-up',
      choice: 'made-up', confirmed: 'made-up' }), 'GET /api/v1/qep/worship/deeds': ok({ deeds: [], never: 'made-up: never scored, never shown to anyone', kept_here: true, sign_in: null }),
      'GET /api/v1/qep/worship/duas': ok({ topics: [], ayat: [], said: 's', quoted: 'q', duas: [], duas_said: 'd' }), 'GET /api/v1/qep/worship/guidance': ok({ topics: [], texts: [], said: 'g' }),
      'POST /api/v1/qep/worship/deeds': no('made-up: a day in the future is not kept', 422) });
    render(<Worship signedIn />);
    await waitFor(() => expect(screen.getByTestId('worship-deeds-never').textContent).toBe('made-up: never scored, never shown to anyone'));
    fireEvent.change(screen.getByTestId('deed-day'), { target: { value: '2026-12-14' } });
    fireEvent.change(screen.getByTestId('deed-words'), { target: { value: 'made-up deed' } });
    press('deed-keep');
    await waitFor(() => expect(screen.getByTestId('worship-msg').textContent).toBe('made-up: a day in the future is not kept'));
    for (const [k, v] of [['method', 'mwl'], ['lat', '21.4225'], ['lng', '39.8262'], ['offset', '3']]) fireEvent.change(screen.getByTestId(`worship-${k}`), { target: { value: v } });
    press('worship-calculate');
    await waitFor(() => expect(screen.getByTestId('worship-time-dhuhr').textContent).toMatch(/\d\d:\d\d$/));
    const at = screen.getByTestId('worship-time-dhuhr').textContent!.slice(-5).split(':').map(Number);
    const now = new Date();
    now.setHours(at[0], at[1], 5, 0);
    vi.useFakeTimers({ toFake: ['Date'], now });
    press('worship-remind');
    await waitFor(() => expect(screen.getByTestId('worship-reminder').textContent).toContain('It is the time of Dhuhr'));
  });
});

describe('G168 the science tabs name what they withheld or did not draw', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('G168 an atlas edge not drawn and a dossier sentence withheld are listed with the reason', async () => {
    const part = { said: 'made-up part', suggestions: [] };
    serve({ [`GET ${TYPES_URL}`]: ok({ types: [{ id: 't', name: 'Made-up type', focus: 'x' }], parts: ['landscape'], translation_said: 'made-up' }),
      [`GET ${DOSSIERS_URL}`]: ok({ dossiers: [{ id: 'dos-1', title: 'A made-up dossier', type: 't', versions: 1 }] }),
      [`GET ${DOSSIER_URL}/dos-1`]: ok({ id: 'dos-1', title: 'A made-up dossier', type_name: 'Made-up type', versions: [{ version: 1, evidence_cutoff: '2026-12-01',
        what_this_is: 'made-up', source_ids: [], parts: { executive_summary: { sentences: [], withheld: [{ sentence: 'x', why: 'made-up: no source supports it' }], said: 's' },
          landscape: { by_year: {}, said: 's' }, rd_opportunities: part, translation: [] } }] }) },
    ok({ scope: 'collection', id: 'col-1', nodes: [], edges: [], table: [], refused: [{ record: 'rec-1', why: 'made-up: its source is not held' }], citations: 'made-up', what_this_is: 'made-up' }));
    render(<><ScienceAtlas /><ScienceDossier /></>);
    fireEvent.change(screen.getByLabelText('Its id'), { target: { value: 'col-1' } });
    fireEvent.click(screen.getByText('Draw'));
    await waitFor(() => expect(screen.getByTestId('atlas-refused').textContent).toBe('not drawn: rec-1: made-up: its source is not held'));
    fireEvent.click(await screen.findByTestId('dossier-listed'));
    await waitFor(() => expect(screen.getByTestId('dossier-withheld').textContent).toBe('Withheld: made-up: no source supports it'));
  });

  it('G168 a scale withheld, a provider held back and a proposal waiting for the person are said', async () => {
    serve({ [`GET ${NAVIGATOR_URL}`]: ok({ groups: {}, withheld: [{ id: 'q', quantity: 'made-up length', why: 'made-up: its source gives no licence' }], no_continuity: 'made-up', axis: 'made-up' }),
      [`GET ${PATTERNS_URL}`]: ok({ cases: [], later_increments_not_built: [], said: 'made-up' }),
      [`GET ${HELD_URL}`]: ok({ providers: { made: { admitted: false, why: 'made-up: no copy is held', files: [] } }, never: 'made-up never' }),
      [`GET ${TOPICS_URL}`]: ok({ cadences: [], scheduled_runs_on: false, scheduled_said: 'made-up', never: 'made-up', topics: [{ id: 't-1', title: 'A made-up topic', question: 'q',
        terms: [], providers: [], cadence: 'by hand', last_run_at: null, runs: [{ at: '2026-12-01', by: 'made-up', said: 's', first: true, notice: 'made-up', new: [], preprint_links: [],
          status_changes: [], registration_changes: [], proposal: { review: 'rev-1', proposal_id: 'p-1', said: 'made-up: a new version of your review is proposed' } }] }] }) });
    render(<><ScienceIncrements /><ScienceObservatory /></>);
    await waitFor(() => expect(screen.getByTestId('scale-withheld').textContent).toBe('made-up length: made-up: its source gives no licence'));
    await waitFor(() => expect(screen.getByTestId('held-providers').textContent).toContain('made: made-up: no copy is held'));
    const p = await screen.findByTestId('observatory-proposal');
    expect(p.textContent).toContain('made-up: a new version of your review is proposed');
    expect(p.querySelectorAll('button')).toHaveLength(2);
  });

  it('G168 with nobody on the roster, the GMP panel says no record is released', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    const open: any = Object.values(gmp).find((v: any) => v && typeof v === 'object' && 'roster' in v);
    serve({ [`GET ${GMP_PANEL_URL}`]: ok({ ...open, engaged: false, roster: [] }) });
    render(<ScienceGmp />);
    await waitFor(() => expect(screen.getByTestId('science-gmp-none-engaged').textContent).toBe('No QA signatory is on the roster, so no record is released.'));
  });
});
