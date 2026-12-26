// G150 (FU-2171, FU-399) - what a person deciding a change, or reading what a thing rests on before they use it, sees:
// the Change Control cards and a changed record, the cockpit's unread ledger, and the sentences that say what a page
// does not do. Rendered against the routes' own answers (Seen.g150.fixture.json, captured by g150_seen_capture.py on a
// fresh store; and each page's own captured fixture). Each claim was held only by a scan of the page's source.
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ApplicationStudio } from '../components/employment/ApplicationStudio';
import career from '../components/employment/ApplicationStudio.fixture.json';
import qepRead from '../components/QEPStudio.fixture.json';
import intelligence from '../components/qep/QEPIntelligence.fixture.json';
import QEPIntelligence from '../components/qep/QEPIntelligence';
import { BTOCatalog } from './BTOCatalog';
import made from './Deliverables.fixture.json';
import { Deliverables } from './Deliverables';
import twins from './developers/DigitalTwins.fixture.json';
import { DigitalTwins } from './developers/DigitalTwins';
import { ChangeControlAgency } from './enterprise/ChangeControlAgency';
import cockpitRead from './enterprise/VSBCockpit.fee.fixture.json';
import { VSBCockpit } from './enterprise/VSBCockpit';
import spawned from './enterprise/VSBSpawnStudio.fixture.json';
import { VSBSpawnStudio } from './enterprise/VSBSpawnStudio';
import captured from './Seen.g150.fixture.json';
import { SynthesisStudio } from './synthesis/SynthesisStudio';
import transformation from './TransformationDashboard.fixture.json';
import { TransformationDashboard } from './TransformationDashboard';

vi.mock('../components/QEPStudio', () => ({ QEPStudio: () => <p>studio stand-in</p> }));
vi.mock('../components/QepDonorStatement', () => ({ default: () => <p>donor statement stand-in</p> }));
vi.mock('../components/QepBooks', () => ({ default: () => <p>qep books stand-in</p> }));
vi.mock('../components/QepGovernance', () => ({ default: () => <p>qep governance stand-in</p> }));
vi.mock('../components/qep/ScholarReviewPanel', () => ({ default: () => <p>scholar review stand-in</p> }));

import { QEPReligionHub } from './domains/QEPReligionHub';

type Answer = { status: number; body: any };
const c = captured as any;
const refusal = (status: number, data: unknown) =>
  Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });

function serve(table: Record<string, Answer>) {
  const answer = (url: string) => table[url] ?? { status: 404, body: { detail: `not served here: ${url}` } };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const a = answer(url);
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  vi.spyOn(axios, 'get').mockImplementation(async (url: string, config?: any) => {
    const a = answer(config?.params ? `${url}?${new URLSearchParams(config.params).toString()}` : url);
    if (a.status >= 400 && !config?.validateStatus) throw refusal(a.status, a.body);
    return { status: a.status, data: a.body };
  });
  return vi.spyOn(axios, 'post').mockImplementation(async (url: string) => { throw refusal(404, { detail: `not served here: ${url}` }); });
}
const at = (page: React.ReactElement, where = '/') => render(<MemoryRouter initialEntries={[where]}>{page}</MemoryRouter>);

describe('what a person deciding, or about to rely on something, sees (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

  const records = Object.fromEntries(Object.entries(c.cca.records).map(([id, a]) => [`/api/v1/cca/${id}`, a as Answer]));
  const row = (id: string) => c.cca.queue.body.changes.find((x: any) => x.cca_id === id);

  it('a change the delivery-method gate kept from being approved says so on its card, with the reason from its record', async () => {
    serve({ '/api/v1/cca': c.cca.queue, ...records });
    render(<ChangeControlAgency />);
    const said = await screen.findAllByTestId('cca-method-withheld');
    expect(said).toHaveLength(1);
    expect(said[0].textContent).toContain(`Automatic approval withheld · ${row(c.cca.withheld).auto_approval_withheld}`);
    expect(row(c.cca.gated).auto_approval_withheld).toBeNull();
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('cca-hold-amount').textContent).toBe('40 WST (virtual)'));
  });

  it('a change a review approved says it waits for the Board, and is not offered as approved', async () => {
    serve({ '/api/v1/cca': c.cca.queue, ...records });
    render(<ChangeControlAgency />);
    fireEvent.click((await screen.findByText(row(c.cca.waits).title)).closest('div.cursor-pointer') as HTMLElement);
    const a = await screen.findAllByTestId('cca-awaiting-ratification', {}, { timeout: 4000 });
    expect(a.map(x => x.textContent!.trim())).toEqual(['approved by review — awaiting Board ratification (ratify or refuse it on the Board page)']);
    expect(a[0].getAttribute('href')).toBe('/ceo?tab=board');
    const card = (screen.getByText(row(c.cca.waits).title).closest('div.cursor-pointer') as HTMLElement).parentElement!;
    expect(within(card).getByTestId('cca-awaiting-ratification')).toBe(a[0]);
    expect(within(card).queryByRole('button', { name: /Implement/ })).toBeNull();
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('cca-decision-source').textContent).toBe('decided by: the reviewing model’s decision marker — approved by a review, awaiting Board ratification'));
  });

  it('G164 review 2: a change the customer\'s representative said yes to is never said to be a review\'s', async () => {
    const queue = JSON.parse(JSON.stringify(c.cca.queue));
    queue.body.changes.find((x: any) => x.cca_id === c.cca.waits).decision_source = 'mandate_representative';
    serve({ '/api/v1/cca': queue, ...records });
    render(<ChangeControlAgency />);
    fireEvent.click((await screen.findByText(row(c.cca.waits).title)).closest('div.cursor-pointer') as HTMLElement);
    const a = await screen.findAllByTestId('cca-awaiting-ratification', {}, { timeout: 4000 });
    expect(a[0].textContent).toContain('the customer\u2019s representative said yes; both must agree');
    expect(a[0].textContent).not.toContain('approved by review');
  });

  it('a delivery stage says which of its outcomes occurred, in the run\'s own words', async () => {
    const f = transformation as any;
    const ok = (body: unknown) => ({ status: 200, body });
    const T = '/api/v1/transformation';
    serve({ [T]: ok(f.picture), [`${T}/orchestrate/runs`]: ok(f.runs), [`${T}/orchestrate`]: ok(f.orchestrate), '/api/v1/plan/followups': ok(f.followups) });
    at(<TransformationDashboard />);
    await screen.findByText(f.picture.vision_summary);
    fireEvent.click(screen.getByRole('button', { name: /Orchestrate/ }));
    const stages = f.orchestrate.cascade.filter((x: any) => x.checks === 'delivery' && x.basis);
    await waitFor(() => expect(screen.getAllByTestId('cascade-delivery-basis').map(e => e.textContent)).toEqual(stages.map((x: any) => x.basis)));
    expect(stages.length).toBeGreaterThan(0);
  });

  it('a pre-validation no twin model made says what method gave the verdict, in the record\'s words', async () => {
    serve({ '/api/v1/cca': c.cca.queue, ...records });
    render(<ChangeControlAgency />);
    fireEvent.click((await screen.findByText(row(c.cca.gated).title)).closest('div.cursor-pointer') as HTMLElement);
    const t = c.cca.records[c.cca.gated].body.twin_prevalidation;
    await waitFor(() => expect(screen.getByTestId('cca-twin-method').textContent).toBe(t.method));
    expect(t.source).not.toBe('twin_marker');
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('cca-twin-verdict').textContent).toBe('NOT ASSESSABLE'));
  });

  it('a ledger that could not be read is said by the server\'s reason on the cockpit, never as no ledger yet', async () => {
    const f = cockpitRead as any;
    const why = c.economy.ledger_unread;
    serve({ ...f.answers, [`/api/v1/economy/ledger/${f.vsb_id}`]: why });
    at(<VSBCockpit />, '/cockpit?tab=economy');
    await waitFor(() => expect(screen.getByTestId('ledger-error').textContent).toContain(String(why.body.detail)));
    expect(why.status).toBe(503);
    expect(screen.queryByText(/No ledger yet/)).toBeNull();
  });

  it('the Spawn page says it creates no enterprise, and its button takes the words to Genesis', async () => {
    const f = spawned as any;
    const post = serve({ '/api/v1/vsb': f.list, '/api/v1/deliverables/types': f.types });
    at(<VSBSpawnStudio />);
    await waitFor(() => expect(screen.getByTestId('spawn-one-door').textContent!.replace(/\s+/g, ' ')).toContain(
      'Enterprises are now established in Genesis, the one door (Owner ruling 2026-10-11). This page no longer creates one'));
    expect(post).not.toHaveBeenCalled();
  });

  it('an export that is a web page and not a video file says so when it is chosen, and a plain one says nothing', async () => {
    const f = made as any;
    const ok = (body: unknown) => ({ status: 200, body });
    serve({ '/api/v1/deliverables': ok(f.list), '/api/v1/deliverables/types': ok(f.types), '/api/v1/deliverables/output-formats': ok(f.formats),
      [`/api/v1/deliverables/${f.one.id}`]: ok(f.one) });
    at(<Deliverables />);
    fireEvent.click(await screen.findByRole('button', { name: new RegExp(f.one.title) }));
    const pick = await screen.findByLabelText('Export format');
    const v = f.formats.live.find((x: any) => x.basis);
    await waitFor(() => expect(pick.querySelector(`option[value="${v.id}"]`)).toBeTruthy());
    expect(screen.queryByTestId('export-format-basis')).toBeNull();
    fireEvent.change(pick, { target: { value: v.id } });
    await waitFor(() => expect(screen.getByTestId('export-format-basis').textContent).toBe(v.basis));
    expect(v.basis).toContain('It is not a video file');
  });

  it('a composed twin model says, before its text, that nothing in it was computed', async () => {
    const f = twins as any;
    const ok = (body: unknown) => ({ status: 200, body });
    serve({ '/api/v1/twin/models': ok(f.models), [`/api/v1/twin/models/${f.composed.model_id}`]: ok(f.model) });
    at(<DigitalTwins />);
    fireEvent.click(await screen.findByText(f.composed.system_name, { selector: 'p.truncate' }));
    await waitFor(() => expect(screen.getByTestId('twin-composition-basis').textContent!.trim()).toBe(f.model.composition.basis));
    expect(screen.getByTestId('twin-composition-basis').compareDocumentPosition(screen.getByTestId('twin-model-spec'))
      & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('the Quran intelligence panel says its model is so many stored numbers that nothing is trained on', async () => {
    const f = intelligence as any;
    serve({ '/api/v1/qep/adaptation/registry': f.registry, '/api/v1/qep/compliance/audit': f.audit });
    at(<QEPIntelligence />);
    const n = Object.keys(f.xai.body.model_weights).filter(k => k.endsWith('_weight')).length;   // the engine's own numbers
    await waitFor(() => expect(screen.getByTestId('qep-recommendation-model-basis').textContent!.replace(/\s+/g, ' ')).toContain(
      `What is called the model here is ${n} stored number(s). Nothing is trained on them and nothing is recommended from them`));
    expect(n).toBeGreaterThan(0);
  });

  it('the coach shows the verse\'s credit as the answer gives it, and none when the answer has none', async () => {
    const read = (qepRead as any).ayah_1_2;                       // the same route's answer, on a made-up placeholder
    serve({ '/api/v1/qep/ayah/2/1': read });
    const first = at(<QEPReligionHub />, '/qep');
    await waitFor(() => expect(screen.getByTestId('coach-credit').textContent).toBe(read.body.credit));
    expect(read.body.credit.length).toBeGreaterThan(20);
    first.unmount();
    serve({ '/api/v1/qep/ayah/2/1': { status: 200, body: { ...read.body, credit: undefined } } });
    at(<QEPReligionHub />, '/qep');
    await screen.findByTestId('coach-provenance');
    expect(screen.queryByTestId('coach-credit')).toBeNull();
  });

  it('the two pages that do not design cascades say where one is designed, each by a link that goes there', async () => {
    for (const page of [<BTOCatalog key="b" />, <SynthesisStudio key="s" />]) {
      serve({});
      const drawn = at(page);
      const p = await screen.findByTestId('cascade-design-where');
      expect(p.textContent).toContain('Cascade design is not on this page.');
      expect(Array.from(p.querySelectorAll('a')).map(a => [a.textContent, a.getAttribute('href')])).toEqual([
        ['Native AI', '/native-ai'], ['Resource Fabric', '/resource-fabric'], ['Forge', '/forge-pipeline']]);
      drawn.unmount();
      vi.restoreAllMocks();
    }
  });

  it('uploads that could not be read are said by the server\'s reason above the list, never as a list that was read', async () => {
    serve({ '/api/v1/ingest/list': { status: 503, body: { detail: 'G150 made up: the uploads store could not be read' } } });
    at(<ApplicationStudio title="G150 made up" />);
    await waitFor(() => expect(screen.getByTestId('uploads-read-failed').textContent).toMatch(
      /^Your uploads could not be read, so the list below may not be what is there: .*G150 made up: the uploads store could not be read/));
    cleanup();
    serve({ '/api/v1/ingest/list': { status: 200, body: (career as any).uploads } });
    at(<ApplicationStudio title="G150 made up" />);
    await waitFor(() => expect(screen.getAllByText((career as any).uploads[0].filename).length).toBeGreaterThan(0));
    expect(screen.queryByTestId('uploads-read-failed')).toBeNull();
  });

  it('a deliverable that was not produced is said with its reason, never as none yet', async () => {
    const f = spawned as any;
    serve({ '/api/v1/vsb': f.list, [`/api/v1/vsb/${f.vsb_id}`]: f.detail, '/api/v1/deliverables/types': f.types,
      [`/api/v1/deliverables?vsb_id=${f.vsb_id}`]: { status: 200, body: { ...f.deliverables.body, deliverables: [] } } });
    at(<VSBSpawnStudio />);
    fireEvent.click(await screen.findByText(f.list.body.vsbs?.find((v: any) => v.vsb_id === f.vsb_id)?.name ?? 'W1039 Bakery Van'));
    fireEvent.click(await screen.findByRole('button', { name: /^Produce$/ }));
    await waitFor(() => expect(screen.getByTestId('deliverable-produce-failed').textContent).toMatch(/^Not produced, or the list could not be read again: ./));
    expect(screen.queryByText(/None yet/)).toBeNull();
  });
});
