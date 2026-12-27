import React, { useRef, useState } from 'react';
import { AskApproval, FencedText, cutoverOf, useAct, type Status } from './Centre';

// G180 (FU-3494; P16.25, P16.10) - THE AUTHORITY REGISTER'S PART OF THE COMMAND CENTRE, carried out as well as asked for:
// an object type registered, a function planned over registered object types, one function moved one state on, and one
// returned to the source. Each is the representative's own press, sent once (one act at a time; a second press while one is
// on its way does nothing), and the server decides it: the cutover and the return go only by the id of an approval that the
// customer's representative AND the Board both gave, and a refusal is said in the server's words. The page moves nothing by
// itself, offers only the next state, and reads the register again after each answer.

const STATES = ['shadow', 'staged', 'verified', 'parallel', 'authorised', 'transferred', 'stabilised', 'accepted'];
const FIELD = 'w-full max-w-xs rounded border border-subtle bg-surface px-1 text-ink';
const PRESS = 'rounded border border-subtle px-2 text-ink disabled:text-ink-muted';
const nameOf = (f: { untrusted: string }) => JSON.parse(f.untrusted) as string;
type Act = (act: string, body: unknown, done: string) => Promise<void>;

/** One function: its state, asking for its cutover or return, its next state, and its return by an approval's id. */
function FunctionRow({ mid, f, act }: { mid: string; f: Status['authority']['functions'][number]; act: Act }) {
  const [aid, setAid] = useState('');
  const fn = nameOf(f.function);
  const next = STATES[STATES.indexOf(f.state) + 1];
  const direction = cutoverOf(f.state);
  const id = aid.trim();
  return (
    <li data-testid={`centre-function-${fn}`} className="space-y-1">
      <FencedText f={f.function} />: {f.state}
      {f.object_types.length > 0 && <span> (over {f.object_types.map((o, i) => <React.Fragment key={i}>{i > 0 && ', '}<FencedText f={o} /></React.Fragment>)})</span>}
      {direction && <AskApproval mid={mid} of={{ function: fn, direction }} />}
      {direction && <label className="block">{f.state === 'authorised' ? 'A new approval id, only if one of the two who agreed no longer stands and both were asked again'
        : direction === 'forward' ? 'The approval id of its cutover, once both agreed' : 'The approval id of its return, once both agreed'}
        <input data-testid={`centre-approval-${fn}`} value={aid} onChange={e => setAid(e.target.value)} className={`block ${FIELD}`} /></label>}
      <span className="flex flex-wrap gap-2">
        {next && <button type="button" data-testid={`centre-advance-${fn}`} disabled={next === 'authorised' && !id} className={PRESS}
          onClick={() => act('advance', { function: fn, to: next, ...(next === 'authorised' || (next === 'transferred' && id) ? { approval_id: id } : {}) },
            `Moved on: it is ${next} now.`)}>Move it on to {next}</button>}
        {direction === 'revert' && <button type="button" data-testid={`centre-revert-${fn}`} disabled={!id} className={PRESS}
          onClick={() => act('revert', { function: fn, approval_id: id },
            'Returned: the source holds authority again; every record made here since is kept.')}>Return it to the source</button>}
      </span>
      {next === 'transferred' && <span className="block text-ink-muted">Moving it on now gives Workstation authority over its object types, after a snapshot that verifies.</span>}
    </li>
  );
}

export function AuthorityRegister({ mid, a, refresh }: { mid: string; a: Status['authority']; refresh: () => Promise<unknown> }) {
  const { said, send } = useAct();
  const [ot, setOt] = useState('');
  const [held, setHeld] = useState('source');
  const [fn, setFn] = useState('');
  const [over, setOver] = useState<string[]>([]);
  const line = useRef<HTMLParagraphElement>(null);
  const objects = a.objects || [];
  //  the pressed control may be gone once the register is read again: the person's place moves to what the server said
  const act: Act = (name, body, done) => send(`/api/v1/migrations/${encodeURIComponent(mid)}/authority/${name}`, body, done,
    async () => { await refresh(); line.current?.focus(); });
  return (
    <section data-testid="centre-authority" className="space-y-2 text-xs text-ink-secondary">
      <h4 className="text-xs font-semibold text-ink-muted">The authority register</h4>
      <ul data-testid="centre-objects">{objects.map((o, i) => <li key={i}><FencedText f={o.object_type} />: held by {o.system_of_record}, fence {o.fence}</li>)}</ul>
      {a.empty && <p>{a.empty}</p>}
      <form data-testid="centre-register" className="space-y-1" onSubmit={e => { e.preventDefault(); if (ot.trim()) void act('register', { object_type: ot.trim(), system_of_record: held }, 'Registered.'); }}>
        <label className="block">An object type to register
          <input value={ot} onChange={e => setOt(e.target.value)} maxLength={80} className={`block ${FIELD}`} /></label>
        <label className="block">Who holds it now
          <select value={held} onChange={e => setHeld(e.target.value)} className={`block ${FIELD}`}>
            <option value="source">the source</option><option value="federated">federated (written by its source only)</option></select></label>
        <button type="submit" disabled={!ot.trim()} className={PRESS}>Register it</button>
      </form>
      <ul className="space-y-2">{a.functions.map(f => (
        <FunctionRow key={`${f.function.untrusted}/${f.state}`} mid={mid} f={f} act={act} />))}</ul>
      {objects.length > 0 && (
        <form data-testid="centre-plan" className="space-y-1" onSubmit={e => { e.preventDefault(); if (fn.trim() && over.length) void act('plan', { function: fn.trim(), object_types: over }, 'Planned: it starts in shadow.'); }}>
          <label className="block">A business function to plan
            <input value={fn} onChange={e => setFn(e.target.value)} maxLength={80} className={`block ${FIELD}`} /></label>
          <fieldset><legend>The object types it holds authority for</legend>
            {objects.map(o => { const n = nameOf(o.object_type); return (
              <label key={n} className="mr-3 inline-block"><input type="checkbox" checked={over.includes(n)}
                onChange={e => setOver(e.target.checked ? [...over, n] : over.filter(x => x !== n))} /> <FencedText f={o.object_type} /></label>); })}
          </fieldset>
          <button type="submit" disabled={!fn.trim() || over.length === 0} className={PRESS}>Plan it</button>
        </form>)}
      <p ref={line} tabIndex={-1} role="status" data-testid="centre-authority-said" className="text-ink">{said}</p>
      <p className="text-ink-muted">{a.basis}</p>
    </section>
  );
}
