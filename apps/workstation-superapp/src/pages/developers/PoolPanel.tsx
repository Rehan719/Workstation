// W2507, W2508 (O04, P12.7 clause 2, P12.8 clause 5; merged round G20) - THE NATIVE MODEL POOL, BY SLOT, IN WORDS, on the
// Native AI page beside the installed models and the candidates. It reads GET /api/v1/native-ai/pool (the
// administrator's read; nothing is downloaded, run or promoted): each slot with whether it is installed (read from the
// local runtime now; "not read" is never "not installed"), the licence the runtime holds against the one the research
// named, its role, its quantisation and parameter size as the runtime describes them, and its latest environment-set
// run with the set version. No model's name is shown that the server did not read: a slot is its key. A promotion is a
// person's act, through an approval they decide; this panel promotes nothing and says so. Held: drawn only for the
// Owner's review accounts and the administrator, and for nobody else (asking nothing then). Semantic tokens only:
// it reads in light and in dark.
import React, { useEffect, useState } from 'react';
import { useIdentity } from '../../lib/useIdentity';
import { asClause, errorMessage } from '../../lib/api';
import { refusalOf } from '../../lib/stream';

type Latest = { run_id: string; passing?: number | null; denominator?: number | null; of?: number | null;
                set_calibrated?: boolean | null; set_version?: { version?: number | string | null; digest?: string } | null };
type Slot = { slot: string; role: string; licence_named: string; installed: boolean | null; installed_basis: string;
              licence_read: boolean | null; licence_family: string | null; licence_read_basis: string;
              quantisation: string | null; parameter_size: string | null; runtime_tag_basis: string;
              latest_environment_run: Latest | null; latest_environment_run_basis: string };
type Pool = { slots: Slot[]; basis: string; download: string; held: string };

const head = 'text-xs font-semibold text-highlight';
const small = 'text-xs text-ink-muted leading-relaxed';

function installedWords(s: Slot): string {
  if (s.installed === true) return 'installed';
  if (s.installed === false) return 'not installed';
  return 'not read';
}

//  G20 review 2 - each slot's reasons said once, each as a sentence: the server's runtime-tag reason is the installed
//  reason's own words when no tag is known, and the licence's "not read: <the installed reason>" repeats it, so a
//  reason another one already holds is not said again
function reasons(s: Slot): string {
  const said: string[] = [];
  for (const raw of [s.installed_basis, s.runtime_tag_basis, s.licence_read_basis]) {
    const one = (raw ?? '').trim().replace(/\.$/, '');
    if (!one || said.some(x => x.includes(one) || one.includes(x))) continue;
    said.push(one);
  }
  return said.map(x => `${x.charAt(0).toUpperCase()}${x.slice(1)}.`).join(' ');
}

function runWords(l: Latest | null, basis: string): string {
  if (!l) return basis;
  const v = l.set_version ? `set version ${l.set_version.version ?? 'not stated'}` : 'set version not stated';
  const cal = l.set_calibrated === true ? 'the set calibrated' : 'the set not calibrated';
  return `latest environment run ${l.run_id}: ${l.passing ?? 0} of ${l.denominator ?? 0} passed (${l.of ?? 0} cases), ${v}, ${cal}`;
}

export function PoolPanel() {
  const who = useIdentity();
  const open = !!who && who.mode === 'authenticated' && (who.review === true || who.role === 'admin');
  const [pool, setPool] = useState<Pool | null>(null);
  const [said, setSaid] = useState<string | null>(null);
  useEffect(() => {
    if (!open) return;
    fetch('/api/v1/native-ai/pool')
      //  W1025 / W1015 - a refusal is said by its status and the server's reason, a failure through errorMessage
      .then(async r => { if (!r.ok) throw new Error(await refusalOf(r)); return r.json(); })
      .then(d => setPool(d && Array.isArray(d.slots) ? d : { slots: [], basis: '', download: '', held: '' }))
      .catch(e => setSaid(`The pool could not be read: ${asClause(errorMessage(e))}.`));
  }, [open]);
  if (!open) return null;
  return (
    <section aria-labelledby="pool-panel-head" data-testid="pool-panel" className="mt-3 space-y-1 border-t border-subtle pt-2">
      <h3 id="pool-panel-head" className={head}>The model pool, by slot (held: review accounts and the administrator)</h3>
      {said && <p role="status" className="text-xs text-vital">{said}</p>}
      {!pool && !said && <p className={small}>Reading the pool…</p>}
      {pool && <p className={small} data-testid="pool-basis">{pool.basis}. {pool.download}</p>}
      {pool && pool.slots.length === 0 && <p className={small}>No slot is in the pool.</p>}
      {pool && (
        <ul className="space-y-1" aria-label="Pool slots">
          {pool.slots.map(s => (
            <li key={s.slot} data-testid={`pool-slot-${s.slot}`} className="text-xs text-ink">
              <span className="font-mono">{s.slot}</span> · {s.role} · {installedWords(s)}
              {' '}· licence named {s.licence_named}; licence read: {s.licence_read === true
                ? (s.licence_family ?? 'read, no family named') : 'not read'}
              {' '}· quantisation {s.quantisation ?? 'not described'} · parameter size {s.parameter_size ?? 'not described'}
              <span className={`block ${small}`} data-testid={`pool-slot-reasons-${s.slot}`}>{reasons(s)}</span>
              <span className={`block ${small}`}>{runWords(s.latest_environment_run, s.latest_environment_run_basis)}.</span>
            </li>
          ))}
        </ul>
      )}
      {pool && (
        <p className={small} data-testid="pool-promotion">
          A slot becomes the serving default only on environment runs of it and of the incumbent on the same calibrated
          set version, no worse than the incumbent, and on a person&apos;s approval. This panel promotes nothing. {pool.held}.
        </p>
      )}
    </section>
  );
}
