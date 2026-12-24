import React from 'react';

//  FU-2966 (round G81; P6.21) - THE MARK A HELD SECTION DRAWS. Each section built behind a hold of docs/HOLDS_REGISTER.json
//  draws this where its own content begins, naming that hold (or holds). The demo autopilot's preview walk reads the marks
//  on each page it opens and reports them, so what it says of a section comes from the page itself and not only from
//  the preview's list. It is for that reader: hidden from sight and from assistive technology, it decides nothing,
//  opens nothing and says nothing of whether a hold is released. test_g81_qep3 holds the marks to the checklist.
export const HoldMark: React.FC<{ id: string }> = ({ id }) => <span hidden data-hold={id} />;

export default HoldMark;
