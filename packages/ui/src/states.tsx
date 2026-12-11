import React from 'react';
import { Ban, CircleSlash, Clock, FlaskConical, Hourglass, Inbox, Loader2, Lock, RefreshCw, TriangleAlert } from 'lucide-react';

// W2404 (merged round D03, P11.8) - ONE WAY TO SAY A STATE. Each state is an icon, a WORD and a colour from the
// status tokens, so it is read in words as well as colour; a page's own sentence goes in its children (the state never
// supplies a default reason: it would invent one). Loading, Refreshing and Pending review are a role="status" region
// (they change while the page is open); an error is role="alert". Nothing moves but Loading's spinner, which marks
// real work. Unavailable and Empty are different things (W460: "not evaluated / unavailable" is never shown as a pass;
// zero is not unavailable): Empty says there is nothing, Unavailable says it could not be had, and Unavailable takes no
// count - its props forbid one, and a number given as its sentence is not drawn. A failed read keeps its sentence in
// the app's components/ReadFailures.tsx ("Could not read ... - <the server's reason>"); these states never repeat it.

type Kind = 'loading' | 'refreshing' | 'empty' | 'unavailable' | 'denied' | 'simulated' | 'stale' | 'pending-review'
  | 'blocked' | 'error';

export interface StateProps extends Omit<React.HTMLAttributes<HTMLDivElement>, 'role' | 'children'> {
  /** the page's own sentence: what is in this state and why, in its words */
  children?: React.ReactNode;
}

const SPEC: Record<Kind, { word: string; tone: string; Icon: typeof Inbox; role?: 'status' | 'alert'; spin?: boolean }> = {
  loading: { word: 'Loading', tone: 'text-ink-muted', Icon: Loader2, role: 'status', spin: true },
  refreshing: { word: 'Refreshing', tone: 'text-ink-muted', Icon: RefreshCw, role: 'status' },
  empty: { word: 'None yet', tone: 'text-ink-muted', Icon: Inbox },
  unavailable: { word: 'Unavailable', tone: 'text-unavailable', Icon: CircleSlash },
  denied: { word: 'Not open to you', tone: 'text-warn', Icon: Lock },
  simulated: { word: 'Simulated', tone: 'text-simulated', Icon: FlaskConical },
  stale: { word: 'Not current', tone: 'text-warn', Icon: Clock },
  'pending-review': { word: 'Waiting for review', tone: 'text-info', Icon: Hourglass, role: 'status' },
  blocked: { word: 'Blocked', tone: 'text-danger', Icon: Ban },
  error: { word: 'Failed', tone: 'text-danger', Icon: TriangleAlert, role: 'alert' },
};

/** each state's word, as it is drawn (the guard and the rendered test read them from here) */
export const STATE_WORDS: Record<Kind, string> = Object.fromEntries(
  Object.entries(SPEC).map(([k, v]) => [k, v.word])) as Record<Kind, string>;

const StateLine = ({ kind, children, className = '', ...rest }: StateProps & { kind: Kind }) => {
  const { word, tone, Icon, role, spin } = SPEC[kind];
  return (
    <div role={role} data-state={kind} className={`flex items-start gap-2 text-sm ${tone} ${className}`.trim()} {...rest}>
      <Icon aria-hidden="true" size={16} className={`mt-0.5 shrink-0${spin ? ' animate-spin' : ''}`} />
      <p className="min-w-0 leading-normal">
        <span className="font-bold">{word}</span>
        {children !== undefined && children !== null && children !== false && <span className="text-ink-secondary"> {children}</span>}
      </p>
    </div>
  );
};

export const Loading = (p: StateProps) => <StateLine kind="loading" {...p} />;
export const Refreshing = (p: StateProps) => <StateLine kind="refreshing" {...p} />;
export const Empty = (p: StateProps) => <StateLine kind="empty" {...p} />;
export const Denied = (p: StateProps) => <StateLine kind="denied" {...p} />;
export const Simulated = (p: StateProps) => <StateLine kind="simulated" {...p} />;
export const Stale = (p: StateProps) => <StateLine kind="stale" {...p} />;
export const PendingReview = (p: StateProps) => <StateLine kind="pending-review" {...p} />;
export const Blocked = (p: StateProps) => <StateLine kind="blocked" {...p} />;
export const ErrorState = (p: StateProps) => <StateLine kind="error" {...p} />;

export interface UnavailableProps extends StateProps {
  /** an unavailable thing has no count: zero is a reading, and this is the absence of one */
  count?: never;
  value?: never;
}

export const Unavailable = ({ children, count: _count, value: _value, ...rest }: UnavailableProps) => (
  <StateLine kind="unavailable" {...rest}>
    {typeof children === 'number' || typeof children === 'bigint' ? undefined : children}
  </StateLine>
);
