// G97 (FU-2789, FU-2911; AP-22, P17.21) - A VIEW AN OUTSIDE PARTY SENT, IN A SANDBOX WITH NO ACCESS TO THIS PAGE'S SESSION.
//
// The server checked the A2UI (the same validator and trusted-surface guard as our own surfaces, and the published
// schema) and drew it as inert HTML from the surface alone (agentic_core/interop/a2ui/remote.py). It is drawn here in an
// iframe whose sandbox attribute is EMPTY and is written here, never read from the answer: no script, no form, no
// navigation of this page, and an origin of its own, so no cookie, storage, token or parent document is in its reach.
// The words above the frame and the buttons below it are this page's own; a button's label is the platform's registry's.
// On a trusted page (sign-in, payment, approval ...) nothing from outside is drawn at all.
import React from 'react';
import { Button } from '@workstation/ui';
import { isTrustedPage } from '@workstation/ui/catalogue';
import { A2UIFallback, TARGET } from './A2UISurface';

export interface OutsideArrival {
  ok: boolean;
  source: 'a2a' | 'mcp';
  refusals: Array<{ code: string; why: string }>;
  sandbox: { html: string } | null;
  actions: Array<{ action: string; label: string; acts: boolean; page: string | null }>;
  said: string;
}

export const OutsideView = ({ arrival, route, onOpen, onAct }: {
  arrival: OutsideArrival;
  /** the route the view sits on; the window's path when not given */
  route?: string;
  /** an ordinary button: open the page the server named */
  onOpen: (page: string) => void;
  /** the acting button: ask the server, which files a person's approval first */
  onAct: (action: string) => void;
}) => {
  const where = route ?? window.location.pathname;
  if (isTrustedPage(where)) {
    return <A2UIFallback why="Nothing from an outside party is drawn on a trusted page: its controls are the platform's own." />;
  }
  if (!arrival.ok || !arrival.sandbox) {
    return <A2UIFallback why={`The outside view was refused by the rules (${arrival.refusals[0]?.why ?? 'no reason was given'}).`} />;
  }
  return (
    <section data-a2ui-outside="" aria-label="Outside view" className="rounded-xl border border-strong bg-surface p-4 space-y-3">
      <p className="text-xs text-ink-secondary">{arrival.said}</p>
      <iframe title="Outside view" sandbox="" referrerPolicy="no-referrer" srcDoc={arrival.sandbox.html}
        className="w-full h-80 rounded-lg border border-subtle bg-surface" />
      {/* review of G168: the sender chooses which buttons are here, so its words can say one does what it does not */}
      {arrival.actions.length > 0 && (
        <p className="text-xs text-ink-secondary" data-testid="outside-buttons-said">
          The outside party chose which of these buttons are shown. Each does only what its own name says, whatever the view above says of it.
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        {arrival.actions.map(a => (
          <Button key={a.action} variant="secondary" className={`${TARGET} px-4 py-2 text-sm`}
            onClick={() => (a.acts ? onAct(a.action) : a.page && onOpen(a.page))}>
            {a.label}
          </Button>
        ))}
      </div>
    </section>
  );
};

export default OutsideView;
