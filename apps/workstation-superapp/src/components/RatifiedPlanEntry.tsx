import React, { useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { apiJson, errorMessage } from '../lib/api';

//  W726 (OWNER RULING 2026-10-14) - ONE ACTION ENTERS THE OWNER'S RATIFIED PLAN. The preview is shown first and
//  nothing is written until it is confirmed; the confirmation carries the fingerprint of the document that
//  was shown, so a document changed in between is refused. Nothing is fetched until asked for.
type Shown = {
  document: string; sha256: string; ratified_on: string | null;
  changed_since: { on: string; what: string } | null;
  //  W1193c: every change since ratification, oldest first; absent or null when the server could not read them
  changes?: { on: string; what: string }[] | null;
  fields: Record<string, string>; aims: string[];
  objectives: { title: string; plan_item: string; kpi: string; measure_as_ratified: string }[];
  not_entered: string[]; canvas: string; can_enter: boolean; cannot_because: string | null;
  //  W1686 (FU-1984): sha256 is the fingerprint of the version the entry was made from (the route's stamp)
  already_entered: { entered_at: string; entered_by: string; basis: string; sha256?: string } | null;
  edited_since?: string[]; edited_since_basis?: string;
};

//  W1686 (FU-1984) - AN ENTRY MADE FROM AN EARLIER VERSION OF ITS DOCUMENT SAYS THE DOCUMENT HAS CHANGED. The route's
//  stamp keeps the fingerprint of the document the entry was made from (already_entered.sha256, written by
//  /ratified/enter) and the preview gives the fingerprint of the document as it is now (shown.sha256). They are
//  compared here: when they differ the page says the document has changed since the entry was made, and what can be
//  done with what the page offers; when either is missing it says it cannot tell, and never takes that as unchanged.
type AgainstDocument = 'same' | 'changed' | 'no entry fingerprint' | 'no document fingerprint';
const entryAgainstDocument = (s: Shown): AgainstDocument | null => {
  if (!s.already_entered) return null;
  const was = s.already_entered.sha256, now = s.sha256;
  if (typeof now !== 'string' || !now) return 'no document fingerprint';
  if (typeof was !== 'string' || !was) return 'no entry fingerprint';
  return was === now ? 'same' : 'changed';
};

export const RatifiedPlanEntry: React.FC<{ onEntered: () => void }> = ({ onEntered }) => {
  const [shown, setShown] = useState<Shown | null>(null);
  const [busy, setBusy] = useState('');
  const [said, setSaid] = useState('');
  const [refusal, setRefusal] = useState('');

  const preview = async () => {
    setBusy('preview'); setRefusal(''); setSaid('');
    try { setShown(await apiJson('/api/v1/business-plan/ratified/preview')); } catch (e) { setRefusal(errorMessage(e)); }
    setBusy('');
  };
  const enter = async () => {
    if (!shown) return;
    setBusy('enter'); setRefusal(''); setSaid('');
    try {
      const d = await apiJson('/api/v1/business-plan/ratified/enter', { method: 'POST', body: { sha256: shown.sha256 } });
      setSaid(`${d.stamp.basis}. ${d.objectives_added} objective(s) added.`);
      onEntered();
      setShown(await apiJson('/api/v1/business-plan/ratified/preview'));
    } catch (e) { setRefusal(errorMessage(e)); }
    setBusy('');
  };

  const against = shown ? entryAgainstDocument(shown) : null;

  return (
    <Card className="p-5 border-slate-800" data-testid="ratified-plan-entry">
      <h3 className="text-[10px] font-black uppercase tracking-widest text-highlight">Enter my ratified plan</h3>
      <p className="text-[10px] text-slate-500 mt-1 mb-3">
        Reads the business plan document the Owner ratified and shows what would be entered here. Nothing is written until you confirm.
      </p>
      {!shown && (
        <Button onClick={preview} disabled={busy === 'preview'} className="bg-slate-900 text-aura text-[10px]" data-testid="ratified-preview">
          {busy === 'preview' ? 'Reading…' : 'Show what would be entered'}
        </Button>
      )}
      {refusal && <p data-testid="ratified-refusal" className="text-[11px] text-amber-300/90 mt-2">{refusal}</p>}
      {said && <p data-testid="ratified-said" className="text-[11px] text-emerald-300/90 mt-2">{said}</p>}
      {shown && (
        <div className="space-y-2 mt-2">
          <p data-testid="ratified-document" className="text-[10px] text-slate-400">
            {shown.document} · {shown.ratified_on ? `ratified by the Owner on ${shown.ratified_on}` : 'NOT ratified'}
            {Array.isArray(shown.changes)
              ? shown.changes.map(c => ` · changed on ${c.on}: ${c.what}`).join('')
              : ' · its changes since ratification could not be read'}
          </p>
          {Object.entries(shown.fields).map(([k, v]) => (
            <div key={k} className="p-2 rounded-lg bg-slate-950 border border-slate-900">
              <p className="text-[9px] font-black uppercase tracking-widest text-slate-500">{k.replace('_', ' ')}</p>
              <p className="text-[11px] text-slate-300 whitespace-pre-wrap">{v}</p>
            </div>
          ))}
          <p className="text-[10px] text-slate-400">{shown.aims.length} aim(s) · {shown.objectives.length} objective(s), each tied to a plan item.
            {' '}{shown.objectives.filter(o => !o.kpi).length} carry no measure, because the document says theirs is not measured.</p>
          <p data-testid="ratified-not-entered" className="text-[10px] text-amber-300/90">
            Not entered, because this plan has no place for them: {shown.not_entered.join(', ')}. Also, {shown.canvas}.
          </p>
          {shown.already_entered && (
            <p data-testid="ratified-already" className="text-[10px] text-slate-400">
              Entered {shown.already_entered.entered_at} by {shown.already_entered.entered_by}. {shown.already_entered.basis}.
              {shown.edited_since && shown.edited_since.length > 0 && ` Edited by hand since: ${shown.edited_since.join(', ')}.`}
            </p>
          )}
          {against === 'changed' && (
            <p data-testid="ratified-changed-since-entry" className="text-[11px] text-amber-300/90">
              The document has changed since this entry was made: the entry was made from an earlier version of it, and what is shown above is the document as it is now.
              {shown.can_enter
                ? ' To enter the document as it is now, use "Enter this into the plan" below.'
                : ' It cannot be entered now, for the reason given below.'}
            </p>
          )}
          {(against === 'no entry fingerprint' || against === 'no document fingerprint') && (
            <p data-testid="ratified-change-unknown" className="text-[11px] text-amber-300/90">
              This page cannot tell whether the document has changed since this entry was made: {against === 'no entry fingerprint'
                ? 'the entry does not record which version of the document it was made from'
                : 'the preview does not say which version of the document it shows'}.
            </p>
          )}
          {shown.can_enter
            ? <Button onClick={enter} disabled={busy === 'enter'} className="bg-highlight text-sovereign text-[10px]" data-testid="ratified-enter">
                {busy === 'enter' ? 'Entering…' : 'Enter this into the plan'}
              </Button>
            : <p data-testid="ratified-cannot" className="text-[11px] text-amber-300/90">Cannot be entered now: {shown.cannot_because}.</p>}
        </div>
      )}
    </Card>
  );
};
