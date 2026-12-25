import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { IMMERSIVE_HELD, readImmersive, SETTINGS_ROUTE, type ImmersiveHold, type SettingForm, type SettingItem, type SettingsAnswer } from '../../lib/immersive';
import { Scene, type SceneDescription } from './Scene';
import { useListening } from '../../lib/listening';   // closed while a recording or a score is on the page, as each scene is

//  W1919 (P6.9 clause 2; merged round G53) - THE HISTORICAL SETTINGS AND THE VIRTUAL MOSQUE, held (H16), drawn through
//  the shared scene module: a 3D view only where WebGL is and when asked, and always the flat view and the text
//  equivalent the keyboard walks, with the narrative read in order, each paragraph with its source. Whether it opens is
//  the server's decision (GET /api/v1/qep/immersive); each setting is shown only as the server serves it: approved by a
//  scholar on the roster in its exact form, or withheld with the server's reasons. A review account sees a draft
//  banded "draft, not approved by a scholar" with what keeps it from a learner. Nothing here composes a narrative,
//  listens, records or scores; the layout is a placeholder, and says so.
export const SETTINGS_CLOSED_SAID = 'The settings are closed while you record yourself, keep a take, or a recitation score is shown: they teach and never sit beside an assessment.';
const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

function sceneOf(f: SettingForm, label: string | null, withheld: string | null): SceneDescription {
  return {
    id: `setting-${f.setting_id}`, title: f.title, summary: f.summary, viewBox: '0 0 200 160',
    objects: f.layout.map(o => ({ id: o.id, label: o.label, kind: o.kind, flat: o.flat, at: o.at })),
    stops: f.stops, label, narrative: f.narrative, narrativeWithheld: withheld,
  };
}

const One: React.FC<{ item: SettingItem; label: string | null; reviewView: boolean }> = ({ item, label, reviewView }) => {
  if (item.setting) {
    return (
      <article data-testid="setting-approved" className="space-y-1">
        <Scene scene={sceneOf(item.setting, label, null)} />
        {item.approved && <p className="text-[8px] text-slate-500">{item.approved}</p>}
      </article>
    );
  }
  return (
    <article data-testid="setting-withheld" className="space-y-1">
      <p data-testid="setting-withheld-said" className="text-[10px] text-slate-400">{item.withheld}</p>
      {reviewView && item.draft && (
        <div data-testid="setting-draft" className="space-y-1">
          <p data-testid="setting-draft-band" className="text-[9px] font-black uppercase text-amber-300">{item.draft.band}</p>
          {item.draft.drafted_by && <p className="text-[8px] text-slate-500">Drafted by {item.draft.drafted_by}.</p>}
          {(item.draft.problems ?? []).length > 0 && (
            <ul data-testid="setting-draft-problems" className="text-[9px] text-slate-400">
              {(item.draft.problems ?? []).map(p => <li key={p}>{p}</li>)}
            </ul>
          )}
          <Scene scene={sceneOf(item.draft, label, (item.withheld_because ?? []).join('; ') || item.withheld || null)} />
        </div>
      )}
    </article>
  );
};

export const HistoricalSettings: React.FC = () => {
  const [asked, setAsked] = useState(false);
  const [hold, setHold] = useState<ImmersiveHold | null>(null);
  const [answer, setAnswer] = useState<SettingsAnswer | null>(null);
  const [err, setErr] = useState('');
  const listening = useListening();
  useEffect(() => {
    if (!asked) return undefined;
    let live = true;
    void readImmersive().then(h => {
      if (!live) return;
      setHold(h);
      if (h.open && h.settings_open) {
        apiJson<SettingsAnswer>(SETTINGS_ROUTE).then(a => { if (live) setAnswer(a); }).catch(e => { if (live) setErr(said(e)); });
      }
    });
    return () => { live = false; };
  }, [asked]);
  if (listening) return <p data-testid="settings-closed" role="status" className="text-[9px] text-slate-400">{SETTINGS_CLOSED_SAID}</p>;
  if (!asked) {
    return (
      <button type="button" data-testid="settings-open" onClick={() => setAsked(true)} className="text-[10px] underline text-slate-300">
        Historical settings and the virtual mosque
      </button>
    );
  }
  const h = hold ?? IMMERSIVE_HELD;
  const label = answer?.layout?.placeholder ? answer.layout.said : null;
  return (
    <section data-testid="historical-settings" aria-label="Historical settings and the virtual mosque" className="mt-2 space-y-2">
      <HoldMark id="H16" />
      {hold && !(h.open && h.settings_open) && <p data-testid="settings-held" className="text-[9px] text-slate-400">{h.said}</p>}
      {err && <p data-testid="settings-err" className="text-[10px] text-amber-300">{err}</p>}
      {answer && (
        <>
          <p data-testid="settings-said" className="text-[10px] text-slate-400">{answer.said}</p>
          {answer.settings.map(item => <One key={item.setting_id} item={item} label={label} reviewView={answer.review_view} />)}
        </>
      )}
    </section>
  );
};

export default HistoricalSettings;
