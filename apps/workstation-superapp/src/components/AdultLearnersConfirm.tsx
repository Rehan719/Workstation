import React from 'react';
import { SendOutside } from './SendOutside';

// W1261 - THE OWNER'S RULING 4 OF 2026-11-27 ("I want to go with your recommendations"): religion and care stay on the
// platform even with the external switch on; education may use the external AI model only when the person confirms
// that the learners are adults and that no child's data is entered; children's education stays on the platform.
//
// This is that confirmation, in the person's own hand. It starts unticked, is never kept (not in this browser, not in a
// draft, not in My Work), and goes with the one request or journey it was ticked for: the form that shows it unticks it
// as soon as that request is sent, so the next one asks again. Only a request sent with it ticked declares a class that
// may leave (agentic_core/ai/data_class.py, education_class); a request that names religious content, or a children's
// stage of education (data_class.CHILDREN_STAGE), stays on the platform whatever is ticked. The sentence is typed once here and once in data_class.py, and a guard holds them equal.
//
// CHANGED ON PURPOSE by the Owner's ruling of 27 December 2026 ("Yes, tick each request"): this confirmation and the tick
// every request now needs are ONE box (components/SendOutside.tsx). Its label says both, so one press gives both; it is
// there only when a send is possible, and with no box shown the form sends "not confirmed", as an unticked one did.
export const ADULT_LEARNERS_CONFIRMATION = "The learners are adults (18 or over), and I have entered no child's details";

//  G181: what the platform does not recognise is said in both states, since it is after the tick that a request may leave
const NOT_ALL_RECOGNISED = ' It does not recognise everything: on 26 December 2026, 15 of 40 made-up plain statements about somebody were missed.';

export const adultLearnersSaid = (checked: boolean, what: 'request' | 'journey'): string => (checked
  ? `Ticked for this ${what} only: it is not remembered, and the next ${what} asks again. Where the platform recognises religious `
    + 'content, or a children\'s stage of education such as a primary class or Key Stage 2, the answer still comes from this '
    + 'platform only. So does any request that speaks of a person ("I", "she") or holds a word the platform does not know.'
    + NOT_ALL_RECOGNISED
  : `Not ticked, so this ${what} is answered on this platform only: education material may carry children's data. Tick `
    + 'the box only when all of it is true. Children\'s education is kept on this platform where the platform recognises it.'
    + NOT_ALL_RECOGNISED);

export const AdultLearnersConfirm: React.FC<{
  checked: boolean;
  onChange: (checked: boolean) => void;
  doors: string[];
  what?: 'request' | 'journey';
  testId?: string;
}> = ({ checked, onChange, doors, what = 'request', testId = 'adult-learners' }) => (
  <SendOutside doors={doors} testId={testId} alsoSays={ADULT_LEARNERS_CONFIRMATION} held={checked} onChange={onChange}
    more={on => adultLearnersSaid(on, what)} />
);
