// W1950 (P6.20) - THE REVIEW BAND. The Owner's review accounts (an adult learner's and a made-up child's, made by the
// Owner's command on the machine: agentic_core/auth/review_accounts.py) see every feature built and held from the
// public. Every page they are shown carries this band, read from GET /api/v1/auth/me's review_account, which the server
// adds for those accounts only: the band's words, what the account is (the child in child mode), and, for an adult,
// the guardian's notice of each child account made under it. Review 2: for the child, a line that says the child's own
// view is still to come (W1958-W1959), so the Owner is not misled into reading these pages as a child's screens.
// For every other account, and with sign-in off, the
// answer has no review_account and nothing is drawn: the page is as before.
// W1958 - 2026-11-29: the child's own view is built (child mode replaces the app for the child), and the guardian's
// page (components/GuardianPanel) is drawn under an adult's notices.
import React, { useContext, useEffect, useState } from 'react';
import { GuardianPanel } from './GuardianPanel';
import { sessionBody } from '../lib/auth';
import { ReviewChecklist } from './ReviewChecklist';   // G81 (FU-2967) - what to try, for review accounts only
import { SessionAnswer } from '../lib/sessionAnswer';

type Notice = { child: string; said: string };
type Review = { band: string; mode: string; said: string; child_view?: string; guardian_notices?: Notice[] };

function reviewOf(d: any): Review | null {
  const r = d?.review_account;
  return r && typeof r.band === 'string' && typeof r.said === 'string' ? r : null;
}

//  W959's rule: the silence is named. An account that could not be read draws no band, as with sign-in off.
const noReviewRead = (): undefined => undefined;

export function ReviewBand() {
  const [review, setReview] = useState<Review | null>(null);
  const read = useContext(SessionAnswer);    // G62b - the gate's answer, when it read one: nothing asked again
  useEffect(() => {
    if (read !== undefined) { setReview(reviewOf(read)); return undefined; }
    let live = true;
    //  G62b (FU-2256) - the session answer read once: whoami's read, shared (lib/auth.ts sessionBody)
    sessionBody()
      .then(d => { if (live) setReview(reviewOf(d)); })
      .catch(noReviewRead);
    return () => { live = false; };
  }, [read]);
  if (!review) return null;
  const notices = Array.isArray(review.guardian_notices) ? review.guardian_notices : [];
  return (
    <div data-testid="review-band" role="note"
      className="mb-4 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
      <p data-testid="review-band-text" className="font-black uppercase tracking-widest">{review.band}</p>
      <p data-testid="review-band-said">{review.said}</p>
      {review.mode === 'child' && (
        <p data-testid="review-band-child-view">
          {typeof review.child_view === 'string' && review.child_view ? review.child_view : 'Child mode: the child\'s own screens.'}
        </p>
      )}
      {notices.map(n => (
        <p key={n.child} data-testid="guardian-notice">{n.said}</p>
      ))}
      {review.mode === 'adult' && notices.length > 0 && <GuardianPanel />}
      {review.mode === 'adult' && <ReviewChecklist />}
    </div>
  );
}

export default ReviewBand;
