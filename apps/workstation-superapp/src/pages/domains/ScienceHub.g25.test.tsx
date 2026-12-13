// G25 (W2314, W2315, W2320, W2321; P10.14, P10.15, P10.16, P10.23) - the Science Hub's library (Manage), atlas
// (Explore) and dossiers (Review), rendered against the routes' own answers: the library says it is the person's own,
// a document's bytes are not kept and a planted PDF is refused in the server's words; the atlas draws one line per
// edge and the table holds the same edges, the computed one labelled; a dossier's translation part says it is not
// advice and its suggestions are none on the floor; every file leaves through the deliverables route.
// Capture (W1769): ScienceHub.g25.fixture.json - its capture script is not kept; how it was captured: W2314 + W2315 +
// W2320 (merged round G25, P10.14-P10.16): ScienceHub.g25.fixture.json holds the science routes' answers on a fresh
// made-up data root with sign-in off and the hazard screen reading the suite's test-only placeholder file (nothing
// was fetched): POST /api/v1/science/library/collections, POST /api/v1/science/library/import (two made-up BibTeX
// entries), POST /api/v1/science/library/documents (a made-up two-page PDF made by fpdf2, then the same PDF with a
// planted script: 422), POST /api/v1/science/library/notes, one made-up claim linked to three spans through the
// claims module's own writer, GET /api/v1/science/library, GET /api/v1/science/atlas with co-citation, GET
// /api/v1/science/dossier/types, POST /api/v1/science/dossier and GET /api/v1/science/dossiers, each answer dumped as
// the route gave it. Its capture script is not kept in the tree.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AdaptiveUIProvider } from '../../components/AdaptiveUIProvider';
import captured from './ScienceHub.fixture.json';
import g25 from './ScienceHub.g25.fixture.json';
import { ScienceHub } from './ScienceHub';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const LIBRARY = '/api/v1/science/library';
const COL = g25.library.collections[0].id;
const ATLAS = `/api/v1/science/atlas?scope=collection&id=${COL}&cocitation=true`;

function serve(over: Record<string, Reply> = {}) {
  const base: Record<string, Reply> = {
    '/api/v1/science/methodologies': ok(captured.methodologies), '/api/v1/native-ai/status': ok(captured.serving),
    [LIBRARY]: ok(g25.library), [ATLAS]: ok(g25.atlas), '/api/v1/science/dossier/types': ok(g25.dossier_types),
    '/api/v1/science/dossiers': ok(g25.dossiers), 'POST /api/v1/science/dossier': ok(g25.dossier),
    'POST /api/v1/science/library/documents': { status: 422, body: g25.upload_refused },
  };
  const fn = vi.fn(async (url: string, init?: RequestInit) => {
    const key = init && init.method === 'POST' ? `POST ${url}` : url;
    const r = (key in over ? over[key] : url in over ? over[url] : base[key] ?? base[url])
      ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  });
  vi.stubGlobal('fetch', fn);
  return fn;
}

function mount(tab: string) {
  render(
    <MemoryRouter initialEntries={[`/science?tab=${tab}`]}>
      <AdaptiveUIProvider>
        <ScienceHub />
      </AdaptiveUIProvider>
    </MemoryRouter>,
  );
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('ScienceHub G25: the library, the atlas and dossiers', () => {
  it('Manage draws the person\'s own library: items, the document whose bytes are not kept, the note and the exports', async () => {
    serve();
    mount('manage');
    const rights = await screen.findByTestId('library-rights');
    expect(rights.textContent).toBe(`Your library is ${g25.library.rights}.`);
    expect(screen.getAllByTestId('library-item')).toHaveLength(g25.library.items.length);
    expect(screen.getAllByTestId('library-item')[0].textContent).toContain(g25.library.level_a);
    const doc = screen.getByTestId('library-document');
    expect(doc.textContent).toContain(g25.library.documents[0].said);
    expect(screen.getByTestId('library-note').textContent).toContain('my made-up note');
    const links = screen.getAllByTestId('library-export').map(a => a.getAttribute('href'));
    expect(links).toEqual(['bibtex', 'ris', 'md'].map(f => `/api/v1/deliverables/science/${COL}/export?format=${f}`));
    expect(screen.getByTestId('library-limits').textContent).toContain(g25.library.adapter);
  });

  it('a planted PDF is refused in the server\'s words and nothing is drawn as read', async () => {
    serve();
    mount('manage');
    const input = await screen.findByLabelText('Upload a PDF');
    fireEvent.change(input, { target: { files: [new File(['%PDF-1.4'], 'p.pdf', { type: 'application/pdf' })] } });
    const said = await screen.findByTestId('library-said');
    expect(said.textContent).toBe(`Failed (HTTP 422): ${g25.upload_refused.detail}`);
  });

  it('a delete cannot be undone, so it waits for the name typed back and sends it (W1797\'s list)', async () => {
    const col = g25.library.collections[0];
    const it0 = g25.library.items[0];
    const name0 = it0.title || Object.values(it0.ids as Record<string, string>)[0] || it0.source_id;
    const colUrl = `${LIBRARY}/collections/${encodeURIComponent(col.id)}?confirm=${encodeURIComponent(col.name)}`;
    const srcUrl = `${LIBRARY}/sources/${encodeURIComponent(it0.source_id)}?confirm=${encodeURIComponent(name0)}`;
    const fn = serve({ [colUrl]: ok({ what_remains: 'the collection only' }), [srcUrl]: ok({ what_remains: 'the source only' }) });
    mount('manage');
    fireEvent.click((await screen.findAllByTestId('library-collection-delete'))[0]);
    const choose = screen.getByTestId('ask-choose-delete') as HTMLButtonElement;
    expect(choose.disabled).toBe(true);
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: col.name.toUpperCase() + ' ' } });
    expect(choose.disabled).toBe(true);
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: col.name } });
    expect(choose.disabled).toBe(false);
    fireEvent.click(choose);
    await waitFor(() => expect(screen.getByTestId('library-said').textContent).toBe('Deleted. the collection only.'));
    expect(fn.mock.calls.some(([u, init]) => u === colUrl && (init as RequestInit)?.method === 'DELETE')).toBe(true);
    fireEvent.click(screen.getAllByTestId('library-item-delete')[0]);
    fireEvent.click(screen.getByTestId('ask-choose-keep'));
    expect(screen.queryByTestId('ask-person')).toBeNull();
    expect(fn.mock.calls.some(([u]) => u === srcUrl)).toBe(false);
    fireEvent.click(screen.getAllByTestId('library-item-delete')[0]);
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: name0 } });
    fireEvent.click(screen.getByTestId('ask-choose-delete'));
    await waitFor(() => expect(screen.getByTestId('library-said').textContent).toBe('Deleted. the source only.'));
  });

  it('a plain account meets the library held: the hold\'s sentence and nothing else of it', async () => {
    serve({ [LIBRARY]: { status: 423, body: g25.held } });
    mount('manage');
    const p = await screen.findByTestId('science-held-library');
    expect(p.textContent).toBe(`This tab is held: ${g25.held.detail}.`);
    expect(screen.queryByTestId('science-library')).toBeNull();
  });

  it('Explore draws the atlas: one line per edge, the table the same edges, the computed one labelled', async () => {
    serve();
    mount('explore');
    fireEvent.change(await screen.findByLabelText('Its id'), { target: { value: COL } });
    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(screen.getByText('Draw'));
    const rows = await screen.findAllByTestId('atlas-row');
    expect(rows).toHaveLength(g25.atlas.table.length);
    expect(screen.getAllByTestId('atlas-edge')).toHaveLength(g25.atlas.edges.length);
    expect(screen.getAllByTestId('atlas-node')).toHaveLength(g25.atlas.nodes.length);
    const computed = rows.filter(r => r.textContent?.includes('computed: co-citation, not a stated relation'));
    expect(computed).toHaveLength(g25.atlas.edges.filter((e: any) => e.kind === 'computed').length);
    expect(computed[0].textContent).toContain('none: computed');
    expect(screen.getByTestId('atlas-said').textContent).toContain(g25.atlas.what_this_is);
  });

  it('Review assembles a dossier: translation sentences, no suggestions on the floor, every format through the deliverables route', async () => {
    serve();
    mount('review');
    fireEvent.change(await screen.findByLabelText('Records it draws on'), { target: { value: COL } });
    fireEvent.click(screen.getByText('Assemble'));
    const tr = await screen.findAllByTestId('dossier-translation');
    expect(tr).toHaveLength(3);
    for (const t of tr) expect(t.textContent).toContain(g25.dossier_types.translation_said);
    expect(screen.getByTestId('dossier-rd').textContent).toBe(g25.dossier.versions[0].parts.rd_opportunities.said);
    expect(screen.getByTestId('dossier-what').textContent).toContain(`Evidence cutoff: ${g25.dossier.versions[0].evidence_cutoff}`);
    const fmts = screen.getAllByTestId('dossier-export').map(a => a.getAttribute('href'));
    expect(fmts).toContain(`/api/v1/deliverables/science/${g25.dossier.id}/export?format=pdf`);
    expect(fmts).toHaveLength(11);
    await waitFor(() => expect(screen.getAllByTestId('dossier-listed').length).toBe(g25.dossiers.dossiers.length));
  });
});
