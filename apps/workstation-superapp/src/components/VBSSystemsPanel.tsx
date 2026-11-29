import React, { useEffect, useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { ShieldCheck, FileCheck2, Coins, Leaf, Network, Loader2, Play, Wrench, RotateCcw, Archive, HelpCircle } from 'lucide-react';
import { apiJson, errorMessage } from '../lib/api';
import { ReadFailures, useReadFailures } from './ReadFailures';   // W983

// W440 — the VBS management systems (QMS · DCMS · BMS · EMS · Mycelial backbone), audited then
// wired. These engines were already honest (real gates, persistent defects, SHA3-512 seals with a
// recomputed integrity fraction); the audit's residue was disclosure — an undisclosed $0.50/insight
// constant inside "ROI", a "latency_p95" that is neither a p95 nor measured, and in-memory accruals
// with no scope — all fixed. This panel renders the real/simulated split as first-class content.

interface SystemRow { id: string; name: string; owned: boolean; real: string[]; simulated: string[];
  limits?: string[]; owns?: string[]; owned_by?: string }
interface DefectRow { id: string; label: string; status: string; opened_at: string; correction?: string | null; meta?: { coverage?: number; stubs_found?: boolean }; reverify_basis?: string;
  // W853 (FU-1038) - whether a live surface still opens defects under this label (null: composed at run time), and
  // how a defect left the loop when it was not re-verified
  label_live?: boolean | null;
  closure?: { how: string; reason: string; by: string; by_verified: boolean; at: string; status_before?: string; retired_route?: string; source_check?: string; basis?: string } }
// W489 — rate_basis says WHAT the rate is over; what-if gates are counted apart from it
// W534 (FU-298) — store_incomplete / counts_are_incomplete are present ONLY when the QMS store
// could not be read whole. An unreadable store drops defects from the RATE'S NUMERATOR, so the
// figure below is flattered by exactly the rows it could not read.
interface DefectSummary { gates_run: number; defects_total: number; gate_failures: number; open?: number; corrected?: number; closed?: number; non_conformance_rate: number; rate_basis?: string; what_if_gates?: number; what_if_failures?: number; store_incomplete?: string; counts_are_incomplete?: boolean;
  // P3.30 (ledger v16 R1.12) - how many gates IN the rate were closed or failed on figures their caller typed
  attested_reverifications?: number; defects_closed_on_attestation?: number; attested_basis?: string;
  // W853 (FU-1038) - the two ways out that are not a re-verification, counted apart from `closed`
  closed_source_retired?: number; not_reproducible?: number; development_run?: number; open_from_retired_labels?: number; dispositions_basis?: string; closed_basis?: string }

//  W983 (FU-399 part 15) - the test id is passed on. TypeScript does not check a hyphenated attribute against a
//  component's props, so `data-testid` given to a Chip compiled and was dropped: the id a guard reads in this file
//  was never in the page.
function Chip({ tone, children, title, 'data-testid': testId }: { tone: 'ok' | 'warn' | 'dim'; children: React.ReactNode;
                                                                  title?: string; 'data-testid'?: string }) {
  const cls = tone === 'ok' ? 'bg-emerald-500/15 text-emerald-400' : tone === 'warn' ? 'bg-amber-500/20 text-amber-400' : 'bg-slate-800 text-slate-400';
  return <span title={title} data-testid={testId} className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${cls}`}>{children}</span>;
}

export const VBSSystemsPanel: React.FC = () => {
  const [systems, setSystems] = useState<SystemRow[] | null>(null);
  // W534 — the ROUTE carries listing_is_incomplete beside the rows, a different claim from the
  // summary's counts: the rows themselves are short because the store could not be read whole.
  const [defects, setDefects] = useState<{ summary: DefectSummary; defects: DefectRow[];
    store_incomplete?: string; listing_is_incomplete?: boolean } | null>(null);
  const [docCtl, setDocCtl] = useState<any>(null);
  const [bbHealth, setBbHealth] = useState<any>(null);
  const [err, setErr] = useState('');
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();   // W983
  const [busy, setBusy] = useState('');

  //  W983 (FU-399 part 15) - EACH SECTION'S READ SAYS ITS OWN FAILURE, WITH THE SERVER'S REASON. This said
  //  "N section(s) failed to load" with each URL and status alone, and named only the first two. A read that
  //  succeeds again clears its own failure.
  const getJson = (what: string, url: string, set: (d: any) => void) =>
    apiJson(url).then(d => { set(d); clearRead(what); }).catch(noteRead(what));

  const loadAll = () => {
    getJson('the VBS systems', '/api/v1/vbs/systems', d => setSystems(d.systems || []));
    getJson('the QMS defects', '/api/v1/vbs/qms/defects', setDefects);
    getJson('the document control record', '/api/v1/vbs/qms/document-control', setDocCtl);
    getJson('the backbone health', '/api/v1/vbs/backbone/health', setBbHealth);
  };
  useEffect(loadAll, []);

  // ── QMS gate runner ──
  const [gateCov, setGateCov] = useState(0.97);
  const [gateStubs, setGateStubs] = useState(false);
  // W489 (refutation) — the API's counted_in_rate/basis were dropped by this type, so the panel
  // showed FAILED with no hint that the run was a what-if excluded from the rate above it.
  const [gateRes, setGateRes] = useState<{ passed: boolean; min_coverage: number; non_conformance_rate: number;
    counted_in_rate?: boolean; basis?: string } | null>(null);
  const runGate = async () => {
    setBusy('gate'); setErr('');
    try {
      setGateRes(await apiJson('/api/v1/vbs/qms/gate', { method: 'POST', body: { coverage: gateCov, stubs_found: gateStubs } }));
      loadAll();
    } catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };

  // ── defect correct → reverify loop ──
  const [selDefect, setSelDefect] = useState<string | null>(null);
  const [correction, setCorrection] = useState('');
  const [reverifyContent, setReverifyContent] = useState('');
  const [loopResult, setLoopResult] = useState('');
  const correctDefect = async () => {
    if (!selDefect) return;
    setBusy('correct'); setErr(''); setLoopResult('');
    try {
      await apiJson(`/api/v1/vbs/qms/defects/${selDefect}/correct`, { method: 'POST', body: { correction } });
      setLoopResult('correction recorded — closure still requires re-verification (a correction alone never closes a defect)');
      loadAll();
    } catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };
  const reverifyDefect = async () => {
    if (!selDefect) return;
    setBusy('reverify'); setErr(''); setLoopResult('');
    try {
      const d = await apiJson<{ passed?: boolean; defect?: any; reverify_basis?: string }>(
        `/api/v1/vbs/qms/defects/${selDefect}/reverify`, { method: 'POST', body: { content: reverifyContent } });
      // W497 (FU-201, class C1) — this asserted that the correction had passed the original gate and
      // been measured from its own content, whatever the API reported (the old wording is not quoted
      // here: a guard forbids it in this file). It was untrue for exactly the defects this panel's gate creates: they
      // store no section requirements, so the coverage instrument degenerated to a length check and 220
      // characters of filler closed a defect whose correction said nothing had been corrected. The API
      // now REFUSES that case (409) and returns a basis when it does close; the sentence prints it.
      const _basis = d.reverify_basis ?? d.defect?.reverify_basis ?? '';
      setLoopResult(d.passed
        ? `closed — re-verified via ${_basis || 'an unstated basis'}`
          + (_basis === 'measured_from_content'
              ? ': the corrected delivery was measured against the sections the original gate stored'
              : _basis.startsWith('caller_attested')
                ? ': the figures were SUPPLIED by the caller, not measured here'
                : '')
        : 'REOPENED — the correction did not hold (the failed re-verification also raises the non-conformance rate)');
      loadAll();
    } catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };

  // ── W853 (FU-1038; ruled 2026-10-12) - the two ways out of the loop that are not a re-verification ──
  const [disposeReason, setDisposeReason] = useState('');
  const [retiredRoute, setRetiredRoute] = useState('');
  // W1133m (FU-1038; ruled 2026-11-20) - and the third: opened by a development run, not a delivery, with the evidence
  const DISPOSED: Record<string, string> = {
    'close-source-retired': 'closed — its source was retired', 'not-reproducible': 'reported not reproducible',
    'development-run': 'closed — a development run opened it, not a delivery',
    closed_source_retired: 'closed — its source was retired', not_reproducible: 'reported not reproducible',
    development_run: 'closed — a development run opened it, not a delivery',
  };
  const disposeDefect = async (how: 'close-source-retired' | 'not-reproducible' | 'development-run') => {
    if (!selDefect) return;
    setBusy(how); setErr(''); setLoopResult('');
    try {
      const body = how === 'close-source-retired'
        ? { reason: disposeReason, ...(retiredRoute.trim() ? { retired_route: retiredRoute.trim() } : {}) }
        : how === 'development-run' ? { evidence: disposeReason } : { tried: disposeReason };
      const d = await apiJson<{ basis?: string; source_check?: string }>(
        `/api/v1/vbs/qms/defects/${selDefect}/${how}`, { method: 'POST', body });
      setLoopResult(`${DISPOSED[how]}: ${d.basis ?? ''}${d.source_check ? ` (${d.source_check})` : ''}`);
      loadAll();
    } catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };

  // ── DCMS commit ──
  const [artifactId, setArtifactId] = useState('cockpit-demo');
  const [artifactText, setArtifactText] = useState('First controlled revision of this artifact.');
  const [commitRes, setCommitRes] = useState<{ hash: string; version: number; audit_integrity: number } | null>(null);
  const commitArtifact = async () => {
    setBusy('commit'); setErr('');
    try {
      setCommitRes(await apiJson('/api/v1/vbs/dcms/commit', { method: 'POST', body: { artifact_id: artifactId, content: { text: artifactText } } }));
      loadAll();
    } catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };

  // ── BMS economics / EMS efficiency ──
  const [insights, setInsights] = useState(10);
  const [wh, setWh] = useState(50);
  const [econ, setEcon] = useState<any>(null);
  const runEcon = async () => {
    setBusy('econ'); setErr('');
    try { setEcon(await apiJson('/api/v1/vbs/bms/economics', { method: 'POST', body: { insights_count: insights, wh_consumed: wh } })); }
    catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };
  const [eff, setEff] = useState<any>(null);
  const runEff = async () => {
    setBusy('eff'); setErr('');
    try { setEff(await apiJson('/api/v1/vbs/ems/efficiency', { method: 'POST', body: { energy_wh: wh } })); }
    catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };

  // ── backbone register ──
  const [agentId, setAgentId] = useState('cockpit-agent');
  const registerAgent = async () => {
    setBusy('register'); setErr('');
    try {
      await apiJson('/api/v1/vbs/backbone/register', { method: 'POST', body: { agent_id: agentId, capabilities: ['demo'] } });
      loadAll();
    } catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };

  const selRow = (defects?.defects ?? []).find(d => d.id === selDefect);

  return (
    <div className="space-y-4">
      {err && <p className="text-vital text-xs font-bold">{err}</p>}
      <ReadFailures failures={readFailures} />

      {/* catalogue: the real-vs-simulated split IS the content */}
      {systems && (
        <div className="grid grid-cols-1 @[560px]:grid-cols-2 @[900px]:grid-cols-3 gap-2">
          {systems.map(s => (
            <div key={s.id} className="p-3 rounded-xl bg-slate-950 border border-slate-900">
              <p className="text-[11px] font-black text-white mb-1">{s.name} {s.owned_by && <span className="text-slate-600">(owned by {s.owned_by.toUpperCase()})</span>}</p>
              {s.real.map((r, i) => <p key={i} className="text-[9px] text-emerald-400/80">✓ {r}</p>)}
              {s.simulated.map((r, i) => <p key={i} className="text-[9px] text-amber-400/80">≈ simulated: {r}</p>)}
              {/* W497 (FU-201) - a system with nothing simulated can still have a LIMIT on what its
                  instruments can measure, and "nothing simulated" was read as "nothing to qualify". */}
              {(s.limits ?? []).map((r, i) => <p key={i} className="text-[9px] text-amber-400/80" data-testid={`vbs-limit-${s.id}`}>⚠ limit: {r}</p>)}
              {s.simulated.length === 0 && (s.limits ?? []).length === 0 && <p className="text-[9px] text-slate-600 italic">nothing simulated</p>}
              {s.simulated.length === 0 && (s.limits ?? []).length > 0 && <p className="text-[9px] text-slate-600 italic">nothing simulated — see the limit above</p>}
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 @[900px]:grid-cols-2 gap-4">
        {/* QMS — gates + the defect loop. W1757 (M19, review 1) - no clause of a standard is named (P5.10's BOUNDARY) */}
        <Card className="p-5">
          <h4 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-2 flex items-center gap-2"><ShieldCheck size={14} /> QMS — quality gates + the correct→re-verify defect loop</h4>
          {defects && (
            <div className="flex items-center gap-1.5 flex-wrap mb-3">
              <Chip tone="dim">{defects.summary.gates_run} gates run</Chip>
              {/* W625 (FU-516, M2 v9 R1.4) — with NO gate run, "0 failures" in green and a 0% rate read as a clean QMS that
                  had assessed nothing; floor-served deliveries never run the gate. Both now say there is nothing to rate. */}
              {defects.summary.gates_run === 0
                ? <Chip tone="dim" data-testid="qms-no-gates">no gate has run — floor-served deliveries are not gated, so there is nothing to rate</Chip>
                : <Chip tone={defects.summary.gate_failures > 0 ? 'warn' : 'ok'}>{defects.summary.gate_failures} failures</Chip>}
              {/* W489 (sweep S9.4, C3) — the title said "a real rate" of what the reader takes to be
                  this entity's deliveries. One QMS store serves the whole platform, and the Gate button
                  below fed it a coverage number the user types. The rate now says what it is over, and
                  what-if gates are counted apart from it. */}
              {/* W534 — amber when the store could not be read whole, because this rate is the figure an
                  unreadable store flatters most: the defects it cannot read are the ones missing from the
                  numerator. The reason travels as a VISIBLE chip beside it, not only in a tooltip — nobody
                  hovers a percentage to find out it is partial. */}
              <Chip tone={defects.summary.counts_are_incomplete ? 'warn' : 'dim'}
                title={defects.summary.rate_basis
                || 'gate failures / gates run across all deliveries on this platform, 0.0 with no history'}>
                {defects.summary.gates_run === 0 ? 'non-conformance: not measured (0 gates run)' : `non-conformance ${Math.round(defects.summary.non_conformance_rate * 100)}% (platform-wide)`}
              </Chip>
              {defects.summary.counts_are_incomplete && (
                <Chip tone="warn" title={defects.summary.store_incomplete
                  || 'the QMS store could not be read whole'}>
                  counts incomplete — rate may be better than the truth
                </Chip>
              )}
              {(defects.summary.what_if_gates ?? 0) > 0 && (
                <Chip tone="dim" title="gates run on typed metrics — excluded from the rate">
                  {defects.summary.what_if_gates} what-if
                </Chip>
              )}
              {/* P3.30 (R1.12) — these ARE in the rate (by ruling); the chip says how many, in its own text */}
              {((defects.summary.attested_reverifications ?? 0) > 0 || (defects.summary.defects_closed_on_attestation ?? 0) > 0) && (
                <Chip tone="warn" title={defects.summary.attested_basis}>
                  {defects.summary.attested_reverifications ?? 0} re-verified on typed figures (in the rate) · {defects.summary.defects_closed_on_attestation ?? 0} closed that way
                </Chip>
              )}
              <Chip tone={(defects.summary.open ?? 0) > 0 ? 'warn' : 'ok'}>{defects.summary.open ?? 0} open</Chip>
              <Chip tone="dim" title={defects.summary.closed_basis}>{defects.summary.closed ?? 0} closed</Chip>
              {((defects.summary.closed_source_retired ?? 0) > 0 || (defects.summary.not_reproducible ?? 0) > 0
                || (defects.summary.development_run ?? 0) > 0) && (
                <Chip tone="dim" title={defects.summary.dispositions_basis}>
                  {defects.summary.closed_source_retired ?? 0} closed: source retired · {defects.summary.development_run ?? 0} closed: a development run opened it · {defects.summary.not_reproducible ?? 0} not reproducible (none re-verified)
                </Chip>
              )}
              {(defects.summary.open_from_retired_labels ?? 0) > 0 && (
                <Chip tone="warn" title={defects.summary.dispositions_basis}>
                  {defects.summary.open_from_retired_labels} open under a label no live surface uses
                </Chip>
              )}
            </div>
          )}
          <div className="flex items-center gap-2 flex-wrap mb-3">
            <span className="text-[9px] font-black uppercase text-slate-500" title="a what-if over figures you type — recorded separately, it does not move the rate above">run a what-if gate:</span>
            <input type="number" step="0.01" min={0} max={1} value={gateCov} onChange={e => setGateCov(Number(e.target.value))}
              className="w-20 text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-1.5 text-slate-300" aria-label="coverage" />
            <label className="text-[9px] text-slate-500 flex items-center gap-1">
              <input type="checkbox" checked={gateStubs} onChange={e => setGateStubs(e.target.checked)} /> stubs found
            </label>
            <Button onClick={runGate} disabled={!!busy} className="flex items-center gap-1.5 bg-aura text-sovereign text-[10px]">
              {busy === 'gate' ? <Loader2 size={11} className="animate-spin" /> : <Play size={11} />} Gate
            </Button>
            {gateRes && <Chip tone={gateRes.passed ? 'ok' : 'warn'} title={gateRes.basis}>{gateRes.passed ? 'PASSED' : `FAILED (min ${gateRes.min_coverage})`}</Chip>}
            {gateRes && gateRes.counted_in_rate === false && (
              <Chip tone="dim" title={gateRes.basis}>what-if — not counted in the rate</Chip>
            )}
          </div>
          <div className="max-h-40 overflow-y-auto space-y-1 mb-2">
            {(defects?.defects ?? []).map(d => (
              <button key={d.id} type="button" onClick={() => { setSelDefect(d.id); setLoopResult(''); }}
                className={`w-full text-left p-2 rounded-lg border text-[10px] transition-colors ${selDefect === d.id ? 'border-aura/40 bg-aura/5' : 'border-slate-900 bg-slate-950 hover:border-slate-700'}`}>
                <span className="font-mono text-slate-400">{d.id}</span> · {d.label} ·{' '}
                <span className={d.status === 'open' ? 'text-amber-400' : d.status === 'closed' ? 'text-emerald-400' : d.status === 'corrected' ? 'text-sky-300' : 'text-slate-400'}>{d.status.replace(/_/g, ' ')}</span>
                {(d.status === 'open' || d.status === 'corrected') && d.label_live === false && <span className="text-slate-500"> · no live surface uses this label</span>}
              </button>
            ))}
            {/* W534 — AN EMPTY LIST IS NOT THE SAME CLAIM AS AN UNREADABLE ONE. This said "no
                defects recorded" whenever the list came back empty, so a truncated store rendered
                as a positive statement that there are none — a failure shown as an absence, and
                the most flattering possible reading of a store nobody could read. */}
            {defects && defects.defects.length === 0 && (defects.listing_is_incomplete
              ? <p className="text-[10px] text-amber-400 italic" title={defects.store_incomplete}>
                  the defect list could NOT be read — this is not a record of zero defects
                </p>
              : <p className="text-[10px] text-slate-600 italic">no defects recorded — a failed gate opens one, including a failed what-if</p>)}
          </div>
          {selRow && (
            <div className="p-3 rounded-xl bg-slate-950 border border-slate-900 space-y-2">
              <p className="text-[9px] text-slate-500">
                {selRow.id} · {selRow.status} · coverage {selRow.meta?.coverage ?? '—'}
                {selRow.reverify_basis && <> · reverified via <span className={selRow.reverify_basis === 'measured_from_content' ? 'text-emerald-400' : 'text-amber-400'}>{selRow.reverify_basis}</span></>}
              </p>
              {selRow.status === 'open' && (
                <div className="flex items-center gap-2">
                  <input value={correction} onChange={e => setCorrection(e.target.value)}
                    className="flex-1 text-[11px] bg-slate-900 border border-slate-800 rounded-lg p-2 text-slate-300" placeholder="what was corrected…" />
                  <Button onClick={correctDefect} disabled={!!busy || !correction.trim()} className="flex items-center gap-1.5 bg-slate-900 text-aura text-[10px]">
                    {busy === 'correct' ? <Loader2 size={11} className="animate-spin" /> : <Wrench size={11} />} Correct
                  </Button>
                </div>
              )}
              {selRow.status === 'corrected' && (
                <div>
                  <textarea value={reverifyContent} onChange={e => setReverifyContent(e.target.value)} rows={2}
                    className="w-full text-[11px] bg-slate-900 border border-slate-800 rounded-lg p-2 text-slate-300 mb-1.5"
                    placeholder="paste the CORRECTED delivery — the platform measures it (section requirements when the defect stores them; length + stub instruments otherwise — the basis says which)" />
                  <Button onClick={reverifyDefect} disabled={!!busy || !reverifyContent.trim()} className="flex items-center gap-1.5 bg-aura text-sovereign text-[10px]">
                    {busy === 'reverify' ? <Loader2 size={11} className="animate-spin" /> : <RotateCcw size={11} />} Re-verify
                  </Button>
                </div>
              )}
              {/* W853 (FU-1038) - out of the loop without a re-verification: the reason is kept, the rate does not move */}
              {(selRow.status === 'open' || selRow.status === 'corrected') && (
                <div className="pt-2 border-t border-slate-900 space-y-1.5" data-testid="defect-dispose">
                  <p className="text-[9px] text-slate-500">Or take it out of the loop without a re-verification: your reason is kept on the defect, it is never a gate pass, and the rate does not move.</p>
                  <input value={disposeReason} onChange={e => setDisposeReason(e.target.value)} data-testid="defect-dispose-reason"
                    className="w-full text-[11px] bg-slate-900 border border-slate-800 rounded-lg p-2 text-slate-300"
                    placeholder="why: the surface that was retired, the development run that opened it and how you know, or what you did to try to reproduce it…" />
                  {selRow.label_live !== false && (
                    <input value={retiredRoute} onChange={e => setRetiredRoute(e.target.value)} data-testid="defect-retired-route"
                      className="w-full text-[11px] bg-slate-900 border border-slate-800 rounded-lg p-2 text-slate-300"
                      placeholder="its label is one a live surface still uses: to close it as retired, name the route it came through (/api/…); it is checked against the routes this platform mounts" />
                  )}
                  <div className="flex items-center gap-2 flex-wrap">
                    <Button onClick={() => disposeDefect('close-source-retired')} disabled={!!busy || disposeReason.trim().length < 12}
                      data-testid="defect-close-retired" className="flex items-center gap-1.5 bg-slate-900 text-slate-300 text-[10px]">
                      {busy === 'close-source-retired' ? <Loader2 size={11} className="animate-spin" /> : <Archive size={11} />} Close — source retired
                    </Button>
                    <Button onClick={() => disposeDefect('not-reproducible')} disabled={!!busy || disposeReason.trim().length < 12}
                      data-testid="defect-not-reproducible" className="flex items-center gap-1.5 bg-slate-900 text-slate-300 text-[10px]">
                      {busy === 'not-reproducible' ? <Loader2 size={11} className="animate-spin" /> : <HelpCircle size={11} />} Not reproducible
                    </Button>
                    <Button onClick={() => disposeDefect('development-run')} disabled={!!busy || disposeReason.trim().length < 12}
                      data-testid="defect-development-run" className="flex items-center gap-1.5 bg-slate-900 text-slate-300 text-[10px]">
                      {busy === 'development-run' ? <Loader2 size={11} className="animate-spin" /> : <Archive size={11} />} Opened by a development run
                    </Button>
                  </div>
                </div>
              )}
              {selRow.closure && (
                <p className="text-[9px] text-slate-400" data-testid="defect-closure" title={selRow.closure.basis}>
                  {DISPOSED[selRow.closure.how] ?? selRow.closure.how.replace(/_/g, ' ')} by {selRow.closure.by}{selRow.closure.by_verified ? '' : ' (typed, sign-in off)'} at {selRow.closure.at}{selRow.closure.status_before ? ` (it was ${selRow.closure.status_before})` : ''}: {selRow.closure.reason}
                  {selRow.closure.retired_route && <> · it came through {selRow.closure.retired_route}</>}
                  {selRow.closure.source_check && <> · {selRow.closure.source_check}</>}
                </p>
              )}
              {loopResult && <p className="text-[10px] text-slate-300">{loopResult}</p>}
            </div>
          )}
        </Card>

        {/* DCMS — versioned seals with a recomputed integrity fraction */}
        <Card className="p-5">
          <h4 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-2 flex items-center gap-2"><FileCheck2 size={14} /> DCMS — SHA3-512 document control (owned by the QMS)</h4>
          {docCtl && (
            <div className="flex items-center gap-1.5 flex-wrap mb-3">
              <Chip tone={docCtl.qms_owns_dcms ? 'ok' : 'warn'}>QMS owns DCMS: {String(docCtl.qms_owns_dcms)}</Chip>
              <Chip tone="dim">{docCtl.registered_artifacts} artifacts (persistent)</Chip>
              <Chip tone="dim" title="the RECOMPUTED fraction of stored seals that still match — 0.0 with no verifiable history, never a constant">
                audit integrity {Math.round((docCtl.audit_integrity ?? 0) * 100)}%
              </Chip>
            </div>
          )}
          <div className="space-y-2">
            <input value={artifactId} onChange={e => setArtifactId(e.target.value)}
              className="w-full text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-2 text-slate-300" placeholder="artifact id" />
            <textarea value={artifactText} onChange={e => setArtifactText(e.target.value)} rows={2}
              className="w-full text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-2 text-slate-300" placeholder="artifact content…" />
            <Button onClick={commitArtifact} disabled={!!busy || !artifactId.trim()} className="flex items-center gap-1.5 bg-aura text-sovereign text-[10px]">
              {busy === 'commit' ? <Loader2 size={11} className="animate-spin" /> : <FileCheck2 size={11} />} Commit version
            </Button>
            {commitRes && (
              <p className="text-[9px] text-slate-500 font-mono break-all">
                v{commitRes.version} · sha3_512 {commitRes.hash.slice(0, 32)}… · integrity {Math.round((commitRes.audit_integrity ?? 0) * 100)}%
              </p>
            )}
          </div>
        </Card>

        {/* BMS + EMS — real arithmetic, simulated constants DISCLOSED */}
        <Card className="p-5">
          <h4 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-2 flex items-center gap-2"><Coins size={14} /> BMS economics · <Leaf size={14} /> EMS efficiency</h4>
          <div className="flex items-center gap-2 flex-wrap mb-2">
            <input type="number" min={1} value={insights} onChange={e => setInsights(Number(e.target.value))}
              className="w-20 text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-1.5 text-slate-300" aria-label="insights" />
            <span className="text-[9px] text-slate-600">insights</span>
            <input type="number" min={0} value={wh} onChange={e => setWh(Number(e.target.value))}
              className="w-20 text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-1.5 text-slate-300" aria-label="wh" />
            <span className="text-[9px] text-slate-600">Wh</span>
            <Button onClick={runEcon} disabled={!!busy} className="bg-slate-900 text-aura text-[10px]">Economics</Button>
            <Button onClick={runEff} disabled={!!busy} className="bg-slate-900 text-aura text-[10px]">Efficiency</Button>
          </div>
          {econ && (
            <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-900 mb-2">
              <p className="text-[11px] text-slate-300">
                cost/insight ${Number(econ.cost_per_insight).toFixed(6)} ·{' '}
                {/* W494 (FU-103 refutation) — this printed the raw token "not_assessed" mid-sentence with
                    nothing saying why the verdict was withheld. Clause (3): the basis travels. */}
                <span title={econ.status_basis} data-testid="vbs-bms-status">
                  {String(econ.status).replace(/_/g, ' ')}
                </span> ·{' '}
                roi {econ.roi === null ? <span className="text-slate-500">null — {econ.roi_basis}</span> : Number(econ.roi).toFixed(2)}
              </p>
              {econ.status_basis && (
                <p className="text-[8px] text-amber-400/80 mt-1 leading-relaxed" data-testid="vbs-bms-basis">
                  {econ.status_basis}
                </p>
              )}
              <p className="text-[8px] text-amber-400/70 mt-1">simulated: {(econ.simulated || []).join(' · ')}</p>
            </div>
          )}
          {eff && (
            <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-900">
              <p className="text-[11px] text-slate-300">CO2 total {Number(eff.total_co2_kg).toFixed(5)} kg <span className="text-slate-600">({eff.scope})</span></p>
              <p className="text-[8px] text-amber-400/70 mt-1">simulated: {(eff.simulated || []).join(' · ')} — the CO2 accrual is the real part</p>
            </div>
          )}
        </Card>

        {/* Mycelial backbone — honest names for simulated figures */}
        <Card className="p-5">
          <h4 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-2 flex items-center gap-2"><Network size={14} /> Mycelial backbone</h4>
          {bbHealth && (
            <div className="flex items-center gap-1.5 flex-wrap mb-3">
              <Chip tone="dim">{bbHealth.active_nodes} nodes</Chip>
              <Chip tone="warn" title={bbHealth.latency_note}>latency EWMA {bbHealth.latency_ewma_ms}ms (simulated)</Chip>
              <Chip tone="dim" title={bbHealth.failure_rate_basis}>
                failure rate {bbHealth.failure_rate === null ? 'null — nothing measured' : `${Math.round(bbHealth.failure_rate * 100)}%`}
              </Chip>
              <Chip tone="dim" title={bbHealth.scope}>per-process</Chip>
            </div>
          )}
          <div className="flex items-center gap-2">
            <input value={agentId} onChange={e => setAgentId(e.target.value)}
              className="flex-1 text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-2 text-slate-300" placeholder="agent id" />
            <Button onClick={registerAgent} disabled={!!busy || !agentId.trim()} className="flex items-center gap-1.5 bg-slate-900 text-aura text-[10px]">
              {busy === 'register' ? <Loader2 size={11} className="animate-spin" /> : <Network size={11} />} Register DID
            </Button>
          </div>
        </Card>
      </div>
    </div>
  );
};
