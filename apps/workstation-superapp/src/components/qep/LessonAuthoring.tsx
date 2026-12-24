import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { useIdentity } from '../../lib/useIdentity';   // W2407 first-impression pass (D3): who is signed in
import { ApprovedExplanations, ExplainRequest, type Explanation } from './ExplainRequest';

//  W1905 (P6.3 clauses 1 and 6) - LESSONS A NAMED AUTHOR WROTE, mounted once in the Quran studio. Everything drawn is
//  the server's answer for the account signed in (religious_domain/authored_lessons):
//  - a learner (built, held from the public, ON for the Owner's review accounts) reads each lesson in the version a
//    scholar on the roster approved, with that scholar's name and date, "a newer version is in review" where one is,
//    and asks for an explanation of a passage (ExplainRequest); a held answer draws only its sentence;
//  - a review account also sees drafts in a reviewer view, each banded "draft, not approved by a scholar";
//  - an author the Owner named writes a draft, changes it, puts it to the scholars, and writes an explanation of one
//    of its passages; a version already put to the scholars is never changed (an edit is a new version).
//  Passages are named by number (surah:ayah or surah:ayah:from-to), never by their Arabic.
type Version = { version: number; track: string; objective: string; passages: string[]; tradition: string; body: string;
  state?: string; activity?: string; example?: string };   // W1906 - the player's activity and worked example
type Shown = Version & { id: string; author: string; approved: string; newer?: string; explanations: Explanation[] };
type Draft = Version & { id: string; author: string; marked: string; band: string; state: string };
type Listing = { lessons: Shown[]; said: string; drafts?: Draft[]; band?: string; drafts_basis?: string; delivered?: string };
type Own = { id: string; versions: Version[]; decisions: { of: string; decision: string; scholar?: string; at: string }[];
  shown_version?: number | null; shown_said: string; newer?: string; explanations?: Record<string, { versions: Version[] }> };
type Authoring = { lessons: Own[]; requested: { passage: string; learners: number }[]; tracks: string; basis: string };

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));
const EMPTY = { track: '', objective: '', passages: '', tradition: '', body: '', activity: '', example: '' };

//  W2407 first-impression pass (2026-12-05; the Owner's check, D3) - THE AUTHOR'S PAGE IS ASKED ONLY OF AN ACCOUNT THAT
//  MAY AUTHOR. GET /api/v1/qep/authoring answers a named author alone, and a named author is a person's own plain
//  account (role "user", never a review account, a reviewer, a child or the administrator; sign-in on): every other
//  account was refused it (403) on each load, and a review account's refusal was logged. It is asked only of a plain
//  signed-in account that is not a review account (the session's own answer); the server still decides who is named
export function mayAuthor(identity: ReturnType<typeof useIdentity>): boolean {
  return !!identity && identity.mode === 'authenticated' && identity.role === 'user' && identity.review !== true;
}

export const LessonAuthoring: React.FC<{ signedIn: boolean }> = ({ signedIn }) => {
  const identity = useIdentity();
  const asksAuthoring = mayAuthor(identity);
  const [list, setList] = useState<Listing | null>(null);
  const [held, setHeld] = useState('');
  const [mine, setMine] = useState<Authoring | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [editing, setEditing] = useState('');
  const [exFor, setExFor] = useState({ lesson: '', passage: '', body: '' });
  const [msg, setMsg] = useState('');

  const load = async () => {
    try { setList(await apiJson<Listing>('/api/v1/qep/authored-lessons')); setHeld(''); }
    catch (e) { setList(null); setHeld(said(e)); }
    //  the author's page answers a named author only; anyone else draws nothing of it
    if (!asksAuthoring) { setMine(null); return; }
    try { setMine(await apiJson<Authoring>('/api/v1/qep/authoring')); } catch { setMine(null); }
  };
  useEffect(() => { if (signedIn && identity) void load(); }, [signedIn, identity]);

  const act = async (url: string, method: 'POST' | 'PUT', body?: unknown) => {
    setMsg('');
    try {
      const r = await apiJson<{ said?: string }>(url, { method, body });
      setMsg(r.said ?? 'Done.');
      await load();
      return true;
    } catch (e) { setMsg(said(e)); return false; }
  };
  const keep = async () => {
    const body = { ...form, passages: form.passages.split(',').map(p => p.trim()).filter(Boolean) };
    const ok = await act(editing ? `/api/v1/qep/authoring/lessons/${editing}` : '/api/v1/qep/authoring/lessons',
      editing ? 'PUT' : 'POST', body);
    if (ok) { setForm(EMPTY); setEditing(''); }
  };
  const edit = (l: Own) => {
    const v = l.versions[l.versions.length - 1];
    setEditing(l.id);
    setForm({ track: v.track, objective: v.objective, passages: v.passages.join(', '), tradition: v.tradition, body: v.body,
      activity: v.activity ?? '', example: v.example ?? '' });
  };

  if (!signedIn) return null;
  return (
    <section data-testid="authored-lessons" aria-label="Lessons" className="space-y-2">
      {!held && <HoldMark id="H35" />}
      {held && <p data-testid="authored-lessons-held" className="text-xs text-ink-muted">{held}</p>}
      {list && (
        <>
          {list.delivered && <p data-testid="authored-lessons-delivered" className="text-[10px] text-amber-300">{list.delivered}</p>}
          <p data-testid="authored-lessons-said" className="text-xs text-ink-muted">{list.said}</p>
          {list.lessons.map(l => (
            <article key={l.id} data-testid="authored-lesson" className="p-2 rounded border border-subtle">
              <h4 className="text-xs font-bold text-ink-secondary">{l.objective}</h4>
              <p className="text-xs text-ink-muted">{l.track} · {l.tradition} · {l.passages.join(', ')} · {l.author}</p>
              <p className="text-xs text-ink-secondary whitespace-pre-line">{l.body}</p>
              <p data-testid="authored-lesson-approved" className="text-xs text-ink-muted">{l.approved}</p>
              {l.newer && <p data-testid="authored-lesson-newer" className="text-xs text-warn">{l.newer}</p>}
              <ApprovedExplanations items={l.explanations} />
              {l.passages.map(p => <ExplainRequest key={p} passage={p} />)}
            </article>
          ))}
          {(list.drafts ?? []).length > 0 && (
            <div data-testid="authored-lesson-drafts" aria-label="Drafts, a reviewer view" className="space-y-1">
              <p className="text-xs text-ink-muted">{list.drafts_basis}</p>
              {(list.drafts ?? []).map(d => (
                <article key={`d-${d.id}`} data-testid="authored-lesson-draft" className="p-2 rounded border border-amber-700/60">
                  <p data-testid="authored-lesson-draft-band" className="text-xs font-bold text-warn">{d.band} · {d.marked}</p>
                  <h4 className="text-xs text-amber-100/90">{d.objective}</h4>
                  <p className="text-xs text-ink-muted">version {d.version} · {d.state} · {d.passages.join(', ')}</p>
                  <p className="text-xs text-amber-100/80 whitespace-pre-line">{d.body}</p>
                </article>
              ))}
            </div>
          )}
        </>
      )}
      {mine && (
        <div data-testid="lesson-authoring" className="p-2 rounded border border-subtle space-y-2">
          <p className="text-xs font-semibold text-ink-muted">your lessons, as a named author</p>
          <p className="text-xs text-ink-muted">{mine.basis} {mine.tracks}</p>
          {msg && <p role="status" data-testid="lesson-authoring-msg" className="text-xs text-warn">{msg}</p>}
          {mine.lessons.map(l => {
            const last = l.versions[l.versions.length - 1];
            return (
              <div key={l.id} data-testid="lesson-own" className="text-xs text-ink-secondary">
                <p>{last.objective} · version {last.version} · <span data-testid="lesson-own-state">{last.state}</span>
                  {' · '}{l.decisions.length} decision(s) kept · {l.shown_said}{l.newer ? ` · ${l.newer}` : ''}</p>
                <button type="button" data-testid="lesson-own-edit" onClick={() => edit(l)} className="underline mr-2">Edit</button>
                {last.state === 'draft' && (
                  <button type="button" data-testid="lesson-own-submit" className="underline mr-2"
                    onClick={() => void act(`/api/v1/qep/authoring/lessons/${l.id}/submit`, 'POST')}>Put to the scholars</button>
                )}
                <button type="button" data-testid="lesson-own-explain" className="underline"
                  onClick={() => setExFor({ lesson: l.id, passage: last.passages[0] ?? '', body: '' })}>Write an explanation</button>
              </div>
            );
          })}
          <fieldset data-testid="lesson-form" className="space-y-1 text-xs">
            <legend>{editing ? 'Edit the lesson' : 'A new lesson'}</legend>
            {(['track', 'objective', 'passages', 'tradition'] as const).map(k => (
              <label key={k} className="block">{k}{k === 'passages' ? ' (surah:ayah, comma separated)' : ''}
                <input data-testid={`lesson-form-${k}`} value={form[k]} onChange={e => setForm({ ...form, [k]: e.target.value })} />
              </label>
            ))}
            <label className="block">body, in English
              <textarea data-testid="lesson-form-body" value={form.body} onChange={e => setForm({ ...form, body: e.target.value })} />
            </label>
            {/* W1906 - the lesson player's activity and worked example, each optional and part of the text approved */}
            <label className="block">activity (what the learner does; optional)
              <input data-testid="lesson-form-activity" value={form.activity} onChange={e => setForm({ ...form, activity: e.target.value })} />
            </label>
            <label className="block">worked example, in English (optional)
              <textarea data-testid="lesson-form-example" value={form.example} onChange={e => setForm({ ...form, example: e.target.value })} />
            </label>
            <button type="button" data-testid="lesson-form-keep" onClick={() => void keep()} className="underline">
              {editing ? 'Keep the edit' : 'Keep as a draft'}</button>
          </fieldset>
          {exFor.lesson && (
            <fieldset data-testid="explanation-form" className="space-y-1 text-xs">
              <legend>An explanation of a passage of {exFor.lesson}</legend>
              <input data-testid="explanation-form-passage" aria-label="passage" value={exFor.passage}
                onChange={e => setExFor({ ...exFor, passage: e.target.value })} />
              <textarea data-testid="explanation-form-body" aria-label="explanation, in English" value={exFor.body}
                onChange={e => setExFor({ ...exFor, body: e.target.value })} />
              <button type="button" data-testid="explanation-form-send" className="underline"
                onClick={() => void act(`/api/v1/qep/authoring/lessons/${exFor.lesson}/explanations`, 'POST',
                  { passage: exFor.passage, body: exFor.body }).then(ok => { if (ok) setExFor({ lesson: '', passage: '', body: '' }); })}>
                Put to the scholars</button>
            </fieldset>
          )}
          {mine.requested.length > 0 && (
            <ul data-testid="lesson-requested" className="text-xs text-ink-muted">
              {mine.requested.map(r => <li key={r.passage}>{r.passage}: {r.learners} learner(s) asked for an explanation</li>)}
            </ul>
          )}
        </div>
      )}
    </section>
  );
};
