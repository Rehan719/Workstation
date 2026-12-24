import React, { useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';

//  FU-2967 (round G81; P6.20) - THE REVIEW CHECKLIST, inside the review band every review account's page carries. It is asked
//  for only when the reviewer opens it, from routes that answer review accounts alone (agentic_core/api/review_checklist.py):
//  what each hold holds, where to see it, what to try, and each feature's steps. It draws the server's words, links only
//  to a page of this site, and holds no control that approves or releases anything.
type Row = { id: string; what: string; opens_for_you: boolean; why_not: string; page: string | null; try: string; public_waits_for: string | null };
type Index = { rows: Row[]; features: { id: string; title: string }[]; said: string; own_data: string };
type Feature = { id: string; title: string; holds: Row[]; steps: { page: string | null; try: string; expect: string }[]; said: string; own_data: string };

const ROUTE = '/api/v1/review-checklist';
const onThisSite = (p: string | null): p is string => typeof p === 'string' && /^\/(?![/\\])[\w/-]*$/.test(p);

export const ReviewChecklist: React.FC = () => {
  const [index, setIndex] = useState<Index | null>(null);
  const [feature, setFeature] = useState<Feature | null>(null);
  const [err, setErr] = useState('');
  const open = async (o: boolean) => {
    if (!o || index) return;
    setErr('');
    try { setIndex(await apiJson<Index>(ROUTE)); } catch (e) { setErr(errorMessage(e)); }
  };
  const show = async (id: string) => {
    setErr('');
    try { setFeature(await apiJson<Feature>(`${ROUTE}/${encodeURIComponent(id)}`)); } catch (e) { setErr(errorMessage(e)); }
  };
  const row = (r: Row) => (
    <li key={r.id} data-testid="review-checklist-row">
      <b>{r.id}</b> {r.what}: {r.opens_for_you ? r.try : `not open to you (${r.why_not})`} {r.opens_for_you && onThisSite(r.page) && <a className="underline" href={r.page}>{r.page}</a>}
      {r.public_waits_for && <span className="block">the public waits for: {r.public_waits_for}</span>}
    </li>
  );
  return (
    <details data-testid="review-checklist" className="mt-2" onToggle={e => void open(e.currentTarget.open)}>
      <summary>What to try: the review checklist</summary>
      {err && <p role="alert" data-testid="review-checklist-err">{err}</p>}
      {index && (
        <div className="space-y-2">
          <p>{index.said} {index.own_data}</p>
          <p role="group" aria-label="The features">
            {index.features.map(f => <button key={f.id} type="button" data-testid="review-checklist-feature" aria-pressed={feature?.id === f.id} className="mr-2 underline" onClick={() => void show(f.id)}>{f.id}: {f.title}</button>)}
          </p>
          {feature && (
            <section data-testid="review-checklist-page" aria-label={feature.title}>
              <p className="font-bold">{feature.id}: {feature.title}</p>
              <ol className="list-decimal ml-5">
                {feature.steps.map((s, i) => <li key={i} data-testid="review-checklist-step">{onThisSite(s.page) && <a className="underline" href={s.page}>{s.page}</a>} {s.try}. Expect: {s.expect}</li>)}
              </ol>
              <ul>{feature.holds.map(row)}</ul>
            </section>
          )}
          <ul data-testid="review-checklist-holds">{index.rows.map(row)}</ul>
        </div>
      )}
    </details>
  );
};

export default ReviewChecklist;
