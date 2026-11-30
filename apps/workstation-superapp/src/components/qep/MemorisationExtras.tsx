import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';
import { readExtras, EXTRAS_HELD, type ExtrasHold } from '../../lib/memorisationExtras';
import { ReviewMap } from './ReviewMap';
import { PlanFile } from './PlanFile';

//  W1908 (P6.4) - THE MEMORISATION EXTRAS, mounted once in the studio. Held from the public: the server's answer decides
//  for the account signed in, and a held answer draws only its sentence. Open (one of the Owner's review accounts): the
//  map of the learner's own reviews and the plan file, each with the band. Method tips (hold H09) are read for every
//  account and shown only in a scholar's approved exact text; a review account sees drafts banded, in a reviewer view.
type Tip = { tip_id: string; version: number; text: string; where?: string; approved?: string; band?: string; withheld_because?: string };
type Tips = { tips: Tip[]; said: string; drafts?: Tip[]; drafts_band?: string; review_view?: boolean };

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
    <div data-testid="memorisation-extras" className="mt-3 p-2 rounded border border-slate-800">
      <p data-testid="memorisation-extras-said" className="text-[9px] text-slate-400">{hold.said}</p>
      {hold.open && (
        <>
          <ReviewMap uid={uid} />
          <PlanFile uid={uid} mostBytes={hold.plan_most_bytes ?? 16384} />
        </>
      )}
      {tipsErr && <p data-testid="method-tips-unread" className="text-[9px] text-amber-300/90">Method tips could not be read: {tipsErr}</p>}
      {tips && (
        <section data-testid="method-tips" aria-label="Memorisation method tips" className="mt-2">
          <p data-testid="method-tips-said" className="text-[9px] text-slate-400">{tips.said}</p>
          {tips.tips.map(t => (
            <figure key={`${t.tip_id}-${t.version}`} data-testid="method-tip" className="text-[10px] text-slate-200 mt-1">
              <blockquote>{t.text}</blockquote>
              <figcaption className="text-[8px] text-slate-500">{t.where} · {t.approved}</figcaption>
            </figure>
          ))}
          {tips.review_view && (tips.drafts ?? []).map(t => (
            <figure key={`d-${t.tip_id}-${t.version}`} data-testid="method-tip-draft" className="text-[10px] text-amber-200/80 mt-1">
              <span className="text-[8px] font-bold">{t.band}</span>
              <blockquote>{t.text}</blockquote>
              <figcaption className="text-[8px] text-slate-500">{t.withheld_because}</figcaption>
            </figure>
          ))}
        </section>
      )}
    </div>
  );
};
