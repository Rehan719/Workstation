import React from 'react';

// W1261 - THE OWNER'S RULING 4 OF 2026-11-27 ("I want to go with your recommendations"): religion and care stay on the
// platform even with the external switch on; education may use the external AI model only when the person confirms
// that the learners are adults and that no child's data is entered; children's education stays on the platform.
//
// This is that confirmation, in the person's own hand. It starts unticked, is never kept (not in this browser, not in a
// draft, not in My Work), and goes with the one request or journey it was ticked for: the form that shows it unticks it
// as soon as that request is sent, so the next one asks again. Only a request sent with it ticked declares a class that
// may leave (agentic_core/ai/data_class.py, education_class); a request that names religious content, or a children's
// stage of education (data_class.CHILDREN_STAGE), stays on the platform whatever is ticked. The sentence is typed once here and once in data_class.py, and a guard holds them equal.
export const ADULT_LEARNERS_CONFIRMATION = "The learners are adults (18 or over), and I have entered no child's details";

//  G181: what the platform does not recognise is said in both states, since it is after the tick that a request may leave
const NOT_ALL_RECOGNISED = ' It does not recognise everything: on 26 December 2026, 15 of 40 made-up plain statements about somebody were missed.';

export const adultLearnersSaid = (checked: boolean, what: 'request' | 'journey'): string => (checked
  ? `Ticked for this ${what} only: it is not remembered, and the next ${what} asks again. Where the platform recognises religious `
    + 'content, or a children\'s stage of education such as a primary class or Key Stage 2, the answer still comes from this '
    + 'platform only. So does any request that speaks of a person ("I", "she") or holds a word the platform does not know.'
    + NOT_ALL_RECOGNISED
  : `Not ticked, so this ${what} is answered on this platform only and nothing of it is sent to an external AI model: `
    + 'education material may carry children\'s data. Tick the box only when it is true; an external AI model may then '
    + `be used for this ${what}, if this server has one turned on. Children's education is kept on this platform where the platform recognises it.`
    + NOT_ALL_RECOGNISED);

export const AdultLearnersConfirm: React.FC<{
  checked: boolean;
  onChange: (checked: boolean) => void;
  what?: 'request' | 'journey';
  testId?: string;
}> = ({ checked, onChange, what = 'request', testId = 'adult-learners' }) => (
  <div data-testid={testId} className="rounded-xl border border-subtle bg-overlay/60 p-3 space-y-1 max-w-2xl">
    <label className="flex items-start gap-2 cursor-pointer select-none">
      <input type="checkbox" checked={checked} onChange={e => onChange(e.target.checked)}
        data-testid={`${testId}-box`} aria-describedby={`${testId}-said`} className="accent-highlight w-4 h-4 mt-0.5 shrink-0" />
      <span className="text-xs font-bold text-ink-secondary leading-relaxed">{ADULT_LEARNERS_CONFIRMATION}</span>
    </label>
    <p id={`${testId}-said`} data-testid={`${testId}-said`} className="text-xs text-ink-muted leading-relaxed">
      {adultLearnersSaid(checked, what)}
    </p>
  </div>
);
