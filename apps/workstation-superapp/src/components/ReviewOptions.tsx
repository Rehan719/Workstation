// W925 (P5.15, RELEASE — the Owner's ruling of 2026-10-12): BOTH OPTIONS, shown where a tool is offered and before
// anything is typed into it — the tier of review the tool has reached, the option of a qualified person with when
// one is warranted, and what release would leave with a person. Every sentence is the server's
// (GET /api/v1/review-options, which reads the tool the route declares and the one tier function every answer
// passes through); this component types none of them. An endpoint that declares no tool shows the server's own
// sentence saying so. A failure to read is said, never hidden and never shown as a tier.
// W1183 (FU-1054) — and the discipline's reviewer agent, as the server states its calibration: UNCALIBRATED with no
// rates until it has a run of its own, then its two rates with their counts. The component types no figure.
import React, { useEffect, useState } from 'react';
import { ApiError, apiJson, errorMessage } from '../lib/api';

//  W2704 (an adviser demo) - a tool that declares no review is said in plain words: the server's sentence names the API
//  path, which a visitor reads as noise; the page says what it means and never shows a path
export const NO_REVIEW_STATED = 'No review is stated for this tool yet, so no level of review and no option of a qualified person is shown for it.';

interface ReviewOptionsAnswer {
  tool: string;
  discipline: string | null;
  review: { label: string; basis: string; known?: boolean };
  person: { option: string; warranted_when: string | null; release: string; basis: string };
  reviewer?: { agent: string; label: string; basis: string; rates: { basis: string } | null } | null;
}

export const ReviewOptions: React.FC<{ endpoint: string }> = ({ endpoint }) => {
  const [said, setSaid] = useState<ReviewOptionsAnswer | null>(null);
  const [none, setNone] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    let live = true;
    setSaid(null);
    setNone('');
    setError('');
    apiJson<ReviewOptionsAnswer>(`/api/v1/review-options?endpoint=${encodeURIComponent(endpoint)}`)
      .then(a => {
        if (!live) return;
        //  an answer without a tier and a person's option is not shown as one
        if (a?.review?.label && a?.person?.option) setSaid(a);
        else setError('the answer carried no tier of review and no option of a person');
      })
      .catch(e => {
        if (!live) return;
        if (e instanceof ApiError && e.status === 404) setNone(NO_REVIEW_STATED);
        else setError(errorMessage(e));
      });
    return () => { live = false; };
  }, [endpoint]);

  return (
    <div data-testid="review-options" className="mt-2 max-w-2xl space-y-1 border border-slate-800 rounded-lg p-2">
      {none ? (
        <p data-testid="review-options-none" className="text-[10px] text-slate-500 leading-relaxed">{none}</p>
      ) : error ? (
        <p data-testid="review-options-error" className="text-[10px] text-amber-400 leading-relaxed">
          The review this tool has reached could not be read, so none is shown. {error}
        </p>
      ) : !said ? (
        <p className="text-[10px] text-slate-600">Reading the review this tool has reached…</p>
      ) : (
        <>
          <p data-testid="review-option-tier" className="text-[10px] text-slate-400 leading-relaxed">
            <span className="font-black uppercase tracking-widest text-[9px] text-slate-300">Review reached: {said.review.label}</span>
            {' — '}{said.review.basis}.
          </p>
          {said.reviewer && (
            <p data-testid="review-option-reviewer" className="text-[10px] text-slate-400 leading-relaxed">
              <span className="font-black uppercase tracking-widest text-[9px] text-slate-300">Reviewer agent ({said.reviewer.agent}): {said.reviewer.label}</span>
              {' — '}{said.reviewer.basis}.
            </p>
          )}
          {said.reviewer?.rates && (
            <p data-testid="review-option-reviewer-rates" className="text-[10px] text-slate-500 leading-relaxed">{said.reviewer.rates.basis}.</p>
          )}
          <p data-testid="review-option-person" title={said.person.basis} className="text-[10px] text-slate-400 leading-relaxed">
            <span className="font-black uppercase tracking-widest text-[9px] text-slate-300">A qualified person</span>
            {' — '}{said.person.option}
            {said.person.warranted_when
              ? <span data-testid="review-option-warranted"> {said.person.warranted_when}</span>
              : <span data-testid="review-option-not-stated"> {said.person.basis}</span>}
          </p>
          <p data-testid="review-option-release" className="text-[10px] text-slate-500 leading-relaxed">{said.person.release}</p>
        </>
      )}
    </div>
  );
};
