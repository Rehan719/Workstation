// G25 (W2314; P10.15) - THE RESEARCH LIBRARY, in the Manage tab: the person's own collections, the sources they
// imported (BibTeX or RIS, read by the server's own parser: no lookup is made), entered by a DOI or PMID (identity not
// checked) or uploaded as a PDF (read through the one ingestion path: too large, too many pages, an archive, encrypted,
// a script or an embedded file is refused with its reason; the file's bytes are not kept), and their notes. Each
// collection leaves as BibTeX, RIS or Markdown through the deliverables route. A delete says what remains, in the
// server's words. A held route (423) draws only the hold's sentence. Nothing here is shared or sent anywhere.
// W1797's list (api/_irreversible.py): deleting a source (with its spans, documents and notes) or a collection cannot
// be undone, so each is asked through AskPerson and held until its name, as drawn here, is typed back; the route asks
// the same words again (confirm) and refuses (409, nothing changed) without them.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold

import { AskPerson } from '../AskPerson';
import { ApiError, apiJson, bodyDetail, bodyOrNull, errorMessage } from '../../lib/api';
import { Read, TabState, readTab } from './scienceRead';

export const LIBRARY_URL = '/api/v1/science/library';
export const EXPORT_URL = (id: string, format: string) =>
  `/api/v1/deliverables/science/${encodeURIComponent(id)}/export?format=${format}`;

interface Collection { id: string; name: string; source_ids: string[]; versions: unknown[] }
interface Item {
  source_id: string; title: string | null; ids: Record<string, string>; origin: string; level_a: string | null;
  entry_format: string | null; fields_kept: number; status: string | null;
}
interface Doc { id: string; source_id: string; filename: string; page_count: number; pages_with_text: number; adapter: string; fell_back?: string; said: string }
interface Note { id: string; span_id: string; source_id: string; text: string }
export interface Library {
  collections: Collection[]; items: Item[]; documents: Doc[]; notes: Note[]; rights: string; level_a: string;
  document_limits?: { bytes: number; pages: number; parse_seconds: number }; adapter?: string;
}

const box = 'w-full rounded-lg border border-subtle bg-surface text-ink text-xs p-2';
const btn = 'px-3 py-1 rounded-lg border border-subtle text-ink text-xs';
//  the words a source is drawn by, and typed back to delete it (the server's library.source_name reads the same)
export const sourceName = (it: Item): string => it.title || Object.values(it.ids)[0] || it.source_id;
type Removing = { kind: 'sources' | 'collections'; id: string; name: string };

export const ScienceLibrary: React.FC = () => {
  const [read, setRead] = useState<Read<Library>>({ state: 'reading' });
  const [said, setSaid] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [fmt, setFmt] = useState<'bibtex' | 'ris'>('bibtex');
  const [text, setText] = useState('');
  const [doi, setDoi] = useState('');
  const [col, setCol] = useState('');
  const [removing, setRemoving] = useState<Removing | null>(null);
  const alive = useRef(true);
  const load = useCallback(() => { readTab<Library>(LIBRARY_URL).then(r => { if (alive.current) setRead(r); }); }, []);
  useEffect(() => { alive.current = true; load(); return () => { alive.current = false; }; }, [load]);

  const act = async (fn: () => Promise<string>) => {
    try { setSaid(await fn()); load(); } catch (e) { setSaid(errorMessage(e)); }
  };
  const target = col || undefined;
  const makeCollection = () => act(async () => {
    const c = await apiJson<Collection>(`${LIBRARY_URL}/collections`, { method: 'POST', body: { name } });
    setName('');
    return `Collection made: ${c.name}.`;
  });
  const importText = () => act(async () => {
    const r = await apiJson<{ imported: number; of: number; said: string[]; level_a: string }>(`${LIBRARY_URL}/import`,
      { method: 'POST', body: { format: fmt, text, collection_id: target } });
    setText('');
    return `Imported ${r.imported} of ${r.of}. ${r.level_a}.${r.said.length ? ' ' + r.said.join(' ') : ''}`;
  });
  const addId = () => act(async () => {
    const isPmid = /^\d+$/.test(doi.trim());
    const r = await apiJson<{ level_a: string; shown_record?: { title?: string | null; credit: string; said: string } }>(`${LIBRARY_URL}/sources`, { method: 'POST',
      body: isPmid ? { pmid: doi.trim(), collection_id: target } : { doi: doi.trim(), collection_id: target } });
    setDoi('');
    //  G152 (FU-3013) - a record its provider gives no permission to keep is shown here once, with its credit
    const shown = r.shown_record;
    return `Entered. ${r.level_a}.${shown ? ` ${shown.title ?? 'A record with no title'}, ${shown.credit}; ${shown.said}.` : ''}`;
  });
  const upload = (f: File | undefined) => {
    if (!f) return;
    act(async () => {
      const form = new FormData();
      form.append('file', f);
      if (target) form.append('collection_id', target);
      const res = await fetch(`${LIBRARY_URL}/documents`, { method: 'POST', body: form });
      //  W959 / W1012: a refusal's body read through bodyOrNull after the status is checked, said through bodyDetail
      if (!res.ok) throw new ApiError(res.status, bodyDetail(await bodyOrNull(res), res.statusText || 'refused'));
      const body = await res.json();
      return `Read: ${body.document.page_count} pages (${body.document.adapter} adapter${body.document.fell_back ? `: ${body.document.fell_back}` : ''}). ${body.document.said}.`;
    });
  };
  const remove = (r: Removing) => act(async () => {
    setRemoving(null);
    const got = await apiJson<{ what_remains: string }>(
      `${LIBRARY_URL}/${r.kind}/${encodeURIComponent(r.id)}?confirm=${encodeURIComponent(r.name)}`, { method: 'DELETE' });
    return `Deleted. ${got.what_remains}.`;
  });

  if (read.state !== 'ok') return <TabState tab="library" read={read} />;
  const lib = read.data;
  return (
    <section data-testid="science-library" className="space-y-4">
      <HoldMark id="H50" />
      <h4 className="text-sm font-black text-ink">Your library</h4>
      <p data-testid="library-rights" className="text-xs text-ink-muted">Your library is {lib.rights}.</p>
      {lib.document_limits && (
        <p data-testid="library-limits" className="text-[11px] text-ink-muted">
          A PDF is read only within its limits: at most {lib.document_limits.bytes.toLocaleString()} bytes and
          {' '}{lib.document_limits.pages} pages, read within {lib.document_limits.parse_seconds} s; an archive, an
          encrypted file, a script or an embedded file is refused. {lib.adapter}.
        </p>
      )}
      <div className="space-y-2">
        <label className="block text-xs text-ink">Collection to add to
          <select aria-label="Collection to add to" value={col} onChange={e => setCol(e.target.value)} className={box}>
            <option value="">none</option>
            {lib.collections.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </label>
        <div className="flex gap-2">
          <input aria-label="New collection name" value={name} onChange={e => setName(e.target.value)} className={box} placeholder="a collection's name" />
          <button type="button" className={btn} onClick={makeCollection} disabled={!name.trim()}>Make collection</button>
        </div>
        <div className="flex gap-2">
          <select aria-label="Import format" value={fmt} onChange={e => setFmt(e.target.value as 'bibtex' | 'ris')} className={box}>
            <option value="bibtex">BibTeX</option><option value="ris">RIS</option>
          </select>
          <button type="button" className={btn} onClick={importText} disabled={!text.trim()}>Import</button>
        </div>
        <textarea aria-label="BibTeX or RIS text" value={text} onChange={e => setText(e.target.value)} className={box} rows={4} />
        <div className="flex gap-2">
          <input aria-label="DOI or PMID" value={doi} onChange={e => setDoi(e.target.value)} className={box} placeholder="a DOI or a PMID" />
          <button type="button" className={btn} onClick={addId} disabled={!doi.trim()}>Enter</button>
        </div>
        <label className="block text-xs text-ink">Upload a PDF
          <input aria-label="Upload a PDF" type="file" accept="application/pdf" onChange={e => upload(e.target.files?.[0])} className="block text-xs text-ink" />
        </label>
        {said && <p data-testid="library-said" className="text-xs text-warn">{said}</p>}
      </div>
      {removing && (
        <AskPerson question={`Delete the ${removing.kind === 'sources' ? 'source' : 'collection'} "${removing.name}"?`}
          kind="confirmation"
          options={[
            { id: 'delete', label: 'Delete it',
              differs: removing.kind === 'sources'
                ? 'the source is removed from your library with its pages, documents and notes'
                : 'the collection and its earlier versions are removed; the sources it held stay in your library',
              undo: 'it cannot be undone: it would have to be entered or made again, and its notes or versions are gone' },
            { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
          ]}
          typeBack={{ optionId: 'delete', text: removing.name,
            label: `Type the ${removing.kind === 'sources' ? "source's" : "collection's"} name to delete it` }}
          onChoose={id => { if (id === 'delete') void remove(removing); else setRemoving(null); }} />
      )}
      <div className="space-y-2">
        {lib.collections.map(c => (
          <div key={c.id} data-testid="library-collection" className="text-xs text-ink border border-subtle rounded-lg p-2">
            <span className="font-bold">{c.name}</span> ({c.source_ids.length} sources, {c.versions.length} earlier versions)
            {' '}{['bibtex', 'ris', 'md'].map(f => (
              <a key={f} href={EXPORT_URL(c.id, f)} className="underline text-ink-secondary ml-2" data-testid="library-export">{f}</a>
            ))}
            <button type="button" className="ml-2 underline text-ink-secondary" data-testid="library-collection-delete"
              onClick={() => setRemoving({ kind: 'collections', id: c.id, name: c.name })}>Delete</button>
          </div>
        ))}
      </div>
      <ul className="space-y-1">
        {lib.items.map(it => (
          <li key={it.source_id} data-testid="library-item" className="text-xs text-ink">
            {sourceName(it)}
            <span className="text-ink-muted"> ({it.origin.replace(/_/g, ' ')}{it.fields_kept ? `, ${it.fields_kept} fields kept` : ''}){it.level_a ? ` - ${it.level_a}` : ''}</span>
            <button type="button" className="ml-2 underline text-ink-secondary" data-testid="library-item-delete"
              onClick={() => setRemoving({ kind: 'sources', id: it.source_id, name: sourceName(it) })}>Delete</button>
          </li>
        ))}
      </ul>
      {lib.documents.map(d => (
        <p key={d.id} data-testid="library-document" className="text-xs text-ink-muted">
          {d.filename}: {d.page_count} pages, {d.pages_with_text} with text ({d.adapter} adapter{d.fell_back ? `: ${d.fell_back}` : ''}). {d.said}.
        </p>
      ))}
      {lib.notes.map(n => <p key={n.id} data-testid="library-note" className="text-xs text-ink">Note on {n.span_id}: {n.text}</p>)}
    </section>
  );
};

export default ScienceLibrary;
