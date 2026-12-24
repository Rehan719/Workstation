import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { readExtras, EXTRAS_HELD, type ExtrasHold } from '../../lib/memorisationExtras';
import { ReviewMap } from './ReviewMap';
import { PlanFile } from './PlanFile';

//  W1908 (P6.4) - THE MEMORISATION EXTRAS, mounted once in the studio. Held from the public: the server's answer decides
//  for the account signed in, and a held answer draws only its sentence. Open (one of the Owner's review accounts): the
//  map of the learner's own reviews and the plan file, each with the band. Method tips (hold H09) are read for every
//  account and shown only in a scholar's approved exact text; a review account sees drafts banded, in a reviewer view.
type Tip = { tip_id: string; version: number; text: string; where?: string; approved?: string; band?: string; withheld_because?: string };
type Tips = { tips: Tip[]; said: string; drafts?: Tip[]; drafts_band?: string; review_view?: boolean };
type Streak = { on: boolean; days_in_a_row?: number; since?: string; said: string };

//  G70 (P6.4 clause 5, X4) - AN ADULT'S OWN STREAK (hold H62): off until the adult turns it on, read from their
//  own review days only, shown to no one else, compared with no one. Never for a child: the server refuses a child's
//  account (403) before anything is read, and then this draws nothing at all (no switch, no count, no sentence). A held
//  answer (423) draws its sentence only. Every word is the server's.
export const OwnStreak: React.FC<{ uid: string }> = ({ uid }) => {
  const [streak, setStreak] = useState<Streak | null>(null);
  const [held, setHeld] = useState('');
  const [said, setSaid] = useState('');
  const path = `/api/v1/qep/memorisation/streak/${encodeURIComponent(uid)}`;
  useEffect(() => {
    let live = true;
    apiJson<Streak>(path).then(s => { if (live) setStreak(s); }).catch(e => {
      if (!live) return;
      if (e instanceof ApiError && e.status === 403) return;      // a child's account: nothing is drawn
      setHeld(e instanceof ApiError ? e.detail : errorMessage(e));
    });
    return () => { live = false; };
  }, [path]);
  if (held) return <p data-testid="own-streak-held" className="text-xs text-ink-muted mt-2">{held}</p>;
  if (!streak) return null;
  const choose = (on: boolean) => apiJson<Streak>(path, { method: 'POST', body: { on } })
    .then(s => { setStreak(s); setSaid(''); }).catch(e => setSaid(errorMessage(e)));
  return (
    <section data-testid="own-streak" aria-label="Your own streak" className="mt-2">
      <label className="flex items-center gap-2 text-xs text-ink">
        <input type="checkbox" data-testid="own-streak-switch" checked={streak.on} onChange={e => { void choose(e.target.checked); }} />
        Show my own streak (only to me)
      </label>
      {streak.on && <p data-testid="own-streak-count" className="text-xs text-ink font-bold">{streak.days_in_a_row} day(s) in a row</p>}
      <p data-testid="own-streak-said" className="text-xs text-ink-muted">{streak.said}</p>
      {said && <p role="alert" className="text-xs text-danger">{said}</p>}
    </section>
  );
};

export const MemorisationExtras: React.FC<{ uid: string }> = ({ uid }) => {
  const [hold, setHold] = useState<ExtrasHold>(EXTRAS_HELD);
  const [tips, setTips] = useState<Tips | null>(null);
  const [tipsErr, setTipsErr] = useState('');
  useEffect(() => {
    let live = true;
    void readExtras().then(h => { if (live) setHold(h); });
    apiJson<Tips>('/api/v1/qep/memorisation/tips').then(t => { if (live) setTips(t); }).catch(e => { if (live) setTipsErr(errorMessage(e)); });
    return () => { live = false; };
  }, [uid]);
  return (
    <div data-testid="memorisation-extras" className="mt-3 p-2 rounded border border-subtle">
      <HoldMark id="H29" />
      <p data-testid="memorisation-extras-said" className="text-xs text-ink-muted">{hold.said}</p>
      {hold.open && (
        <>
          <ReviewMap uid={uid} />
          <PlanFile uid={uid} mostBytes={hold.plan_most_bytes ?? 16384} />
          <OwnStreak uid={uid} />
        </>
      )}
      {tipsErr && <p data-testid="method-tips-unread" className="text-xs text-warn">Method tips could not be read: {tipsErr}</p>}
      {tips && (
        <section data-testid="method-tips" aria-label="Memorisation method tips" className="mt-2">
          <p data-testid="method-tips-said" className="text-xs text-ink-muted">{tips.said}</p>
          {tips.tips.map(t => (
            <figure key={`${t.tip_id}-${t.version}`} data-testid="method-tip" className="text-xs text-ink-secondary mt-1">
              <blockquote>{t.text}</blockquote>
              <figcaption className="text-xs text-ink-muted">{t.where} · {t.approved}</figcaption>
            </figure>
          ))}
          {tips.review_view && (tips.drafts ?? []).map(t => (
            <figure key={`d-${t.tip_id}-${t.version}`} data-testid="method-tip-draft" className="text-xs text-warn mt-1">
              <span className="text-xs font-bold">{t.band}</span>
              <blockquote>{t.text}</blockquote>
              <figcaption className="text-xs text-ink-muted">{t.withheld_because}</figcaption>
            </figure>
          ))}
        </section>
      )}
    </div>
  );
};
