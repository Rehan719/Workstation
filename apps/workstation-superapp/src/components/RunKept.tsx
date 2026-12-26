import React from 'react';

//  G160 (P17.16; FU-3064) - WHAT A STREAMED ANSWER KEEPS, SAID WHERE IT IS ASKED FOR. Every page that starts a run asks for
//  AG-UI (lib/agui.ts), whose answer the server keeps in the person's own run log (agentic_core/interop/agui/log.py,
//  KEEP_DAYS). A caller that names no form is given the form that keeps nothing, so the app is the one that keeps, and
//  it says so before the run starts: shown whether or not a run is on. The two live feeds (Messages, the Agent Hub) keep
//  no run and draw no such line. KEPT_DAYS is held to the server's own number by test_g160_.
export const KEPT_DAYS = 30;
export const RUN_KEPT = `The answer, with any of your words it repeats, is kept in your own run log for up to ${KEPT_DAYS} days, `
  + 'so a dropped connection can pick up where it stopped. Erasing your account removes it.';

export const RunKept: React.FC<{ className?: string }> = ({ className = '' }) => (
  <p data-testid="run-kept" className={`text-xs text-ink-muted leading-relaxed ${className}`}>{RUN_KEPT}</p>
);

export default RunKept;
