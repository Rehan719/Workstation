import { SendOutside } from '../../components/SendOutside';   // FU-3771 - the person's own tick, for this one request
import React, { useEffect, useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { Dna, Loader2, Settings2, ShieldCheck, Waves, Play, GitMerge, Sparkles, Send } from 'lucide-react';
import { apiJson, errorMessage, provenanceBadge, immuneReading, bodyOrNull, bodyDetail } from '../../lib/api';
import { ReadFailures, useReadFailures } from '../../components/ReadFailures';   // W998
import { ValueView, isPlainValue, valueText } from '../../components/ValueView';   // W1256 - a value of any shape, readably

// W438 — the organism's ANATOMY, finally reachable: 18 routes (config · genome · nervous ·
// self-healing · health/lifecycle) existed server-side with no page. Every sub-area was AUDITED
// (5 verdicts, ~30 findings fixed) before this tab shipped; the honesty fields the fixes added —
// provenance, wiring truth, basis strings, nulls-with-reasons — are the product here, so this
// component renders them prominently rather than hiding them behind pretty numbers.

interface HealthSummary {
  composite_health: number; composite_health_measured_only: number | null;
  composite_health_terms: Record<string, { weight: number; value: number | null; measured: boolean; basis?: string }> | null;
  health_basis: string; mode: string; summary: string; context_error?: string;
}
interface Lifecycle {
  farthest_stage: string; lifecycle_stages_reached: string[]; stages_note: string;
  vsb_spawned: boolean; vsb_operational: boolean;
  projects: { total_projects: number; by_stage: Record<string, number>; running: number; pipeline_health: string; pipeline_health_basis: string };
  vsb_entities: { total: number; operational: number; by_status: Record<string, number>;
                  operating?: number; legacy_operating?: number;
                  operational_basis?: string };
  commercialisation_readiness: number; commercialisation_readiness_basis: string;
}
interface Systems {
  immune: { health: number; observations_in_window?: number | null; observed_basis?: string | null; threat_level: string; errors_in_window: number; review_flags_in_window?: number; response_playbook: string[]; hot_endpoint?: string | null; hot_endpoint_errors?: number | null; hot_endpoint_tied?: string[] };
  nervous: { arousal_state: string; arousal_thresholds: Record<string, string>; signal_rate_per_second: number; total_signals: Record<string, number>; buffer_size: number; buffer_capacity: number; scope: string };
  self_healing: { overall_health: number | null; health_basis: string; open_circuits: number; tracked_endpoints: number; circuits: Record<string, { state: string; failures_in_window: number; total_calls: number; total_failures: number; failure_rate: number }>; thresholds: Record<string, number>; scope: string };
  scope: string;
}
interface NervSignal { age_seconds: number; signal_type: string; source: string; payload: string; intensity: number }
interface Genome {
  genome_id: string; entity_name: string; generation: number; fitness_score: number | null;
  fitness_provenance: string; encoded: boolean | null; created_at: string; domain?: string;
  traits?: Record<string, number>; trait_provenance?: { parsed: string[]; defaulted: string[] };
  served_by?: string; mutations?: string[]; encoding_note?: string; crossover_method?: string;
  candidate?: boolean; candidate_basis?: string;
  parent_genomes?: string[];
}
interface ConfigPayload {
  config: Record<string, any>; governed_keys: string[]; note: string; store_unreadable?: string | null;
  may_change?: boolean; change_rule?: string;     // G186 - as the server says: whether this reader may change a setting
  key_wiring: { section: string; key: string; wired: boolean; consumer: string; governed: boolean; consumer_can_act?: boolean; consumer_can_act_basis?: string }[];
}
interface Suggestion { section: string; key: string; suggested_value: string; coerced_value: any; valid: boolean; invalid_reason?: string; rationale: string; wired: boolean; consumer: string; governed: boolean }

const pct = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${Math.round(v * 100)}%`);
//  W1256 - what an edit field starts from: a plain value as itself, a setting of several values as the JSON it is
//  stored as. String() put "[object Object]" in the field, and Apply would have written that text over every value.
const editText = (v: unknown): string => (v === null || v === undefined ? '' : isPlainValue(v) ? valueText(v) : JSON.stringify(v));

function Chip({ tone, children, title }: { tone: 'ok' | 'warn' | 'dim' | 'gov'; children: React.ReactNode; title?: string }) {
  const cls = tone === 'ok' ? 'bg-ok/15 text-ok' : tone === 'warn' ? 'bg-warn/20 text-warn'
    : tone === 'gov' ? 'bg-accent-2/15 text-accent-2' : 'bg-surface-raised text-ink-muted';
  return <span title={title} className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${cls}`}>{children}</span>;
}

export const OrganismAnatomy: React.FC = () => {
  const [health, setHealth] = useState<HealthSummary | null>(null);
  const [life, setLife] = useState<Lifecycle | null>(null);
  const [systems, setSystems] = useState<Systems | null>(null);
  const [signals, setSignals] = useState<NervSignal[]>([]);
  const [healLog, setHealLog] = useState<{ events: { ts: string; endpoint: string; state: string; reason: string }[]; events_ever: number; capacity: number } | null>(null);
  const [genomes, setGenomes] = useState<Genome[] | null>(null);   // null = not loaded (never conflate with empty)
  //  W638 (FU-595) — the OTHER genome record (specs written on living entities), as the server states it
  const [entGenomes, setEntGenomes] = useState<{ count: number | null; basis?: string } | null>(null);
  //  FU-405 — what the population's fitness values are WORTH, not just what they are
  const [pop, setPop] = useState<{
    mean_fitness: number | null; mean_fitness_basis: string;
    mean_declared_fitness: number | null; fitness_composition: Record<string, number>;
  } | null>(null);
  const [config, setConfig] = useState<ConfigPayload | null>(null);
  const [err, setErr] = useState('');
  //  W998 (FU-399 part 30) - EACH READ SAYS ITS OWN FAILURE. These said "<url> → HTTP 503" with no reason, named a URL
  //  where the page names what it reads, and only the first three were listed. A refusal is said by what was being read,
  //  with the server's status and reason, and a read that succeeds again clears it. The status is still checked on
  //  every GET (apiJson), so an error body is never rendered as a result.
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();
  const [healUnread, setHealUnread] = useState(false);
  const [signalsUnread, setSignalsUnread] = useState(false);

  const loadAll = () => {
    const read = (url: string, what: string, set: (d: any) => void, unread?: (u: boolean) => void) =>
      apiJson(url).then(d => { set(d); unread?.(false); clearRead(what); })
        .catch(e => { unread?.(true); noteRead(what)(e); });
    read('/api/v1/organism/health-summary', 'the health summary', setHealth);
    read('/api/v1/organism/lifecycle', 'the lifecycle', setLife);
    read('/api/v1/organism/systems', 'the systems', setSystems);
    read('/api/v1/organism/nervous/signals?n=25', 'the signal feed', d => setSignals(d.signals || []), setSignalsUnread);
    read('/api/v1/organism/self-healing/log', 'the healing log', setHealLog, setHealUnread);
    read('/api/v1/organism/genome', 'the genome population', d => { setGenomes(d.genomes || []); setPop(d.population ?? null); setEntGenomes(d.entity_genomes ?? null); });
    read('/api/v1/organism/config', 'the organism config', setConfig);
  };
  useEffect(loadAll, []);

  // ── genome lab actions ──
  const [encName, setEncName] = useState('Halal community meal service');
  const [encDomain, setEncDomain] = useState('care');
  const [busy, setBusy] = useState('');
  const [selGenome, setSelGenome] = useState<Genome | null>(null);
  const [crossB, setCrossB] = useState('');

  const openGenome = async (id: string) => {
    try { setSelGenome(await apiJson(`/api/v1/organism/genome/${id}`)); } catch (e) { setErr(errorMessage(e)); }
  };
  const runEncode = async () => {
    setBusy('encode'); setErr('');
    try { setSelGenome(await apiJson('/api/v1/organism/genome/encode', { method: 'POST', body: { entity_name: encName, domain: encDomain } })); loadAll(); }
    catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };
  const runMutate = async (id: string) => {
    setBusy('mutate'); setErr('');
    try { setSelGenome(await apiJson('/api/v1/organism/genome/mutate', { method: 'POST', body: { genome_id: id } })); loadAll(); }
    catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };
  const runCross = async (a: string) => {
    if (!crossB) return;
    setBusy('cross'); setErr('');
    try { setSelGenome(await apiJson('/api/v1/organism/genome/crossover', { method: 'POST', body: { genome_a_id: a, genome_b_id: crossB } })); loadAll(); }
    catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };

  // ── nervous stimulate ──
  const [stimType, setStimType] = useState<'sensory' | 'motor' | 'reflex' | 'cognitive'>('sensory');
  const runStim = async () => {
    setBusy('stim'); setErr('');
    try { await apiJson('/api/v1/organism/nervous/stimulate', { method: 'POST', body: { signal_type: stimType, source: 'anatomy-panel', payload: 'manual test signal' } }); loadAll(); }
    catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };

  // ── config: ai-suggest + governed proposal via CCA ──
  const [suggest, setSuggest] = useState<{ suggestions: Suggestion[]; served_by: string; is_external: boolean } | null>(null);
  const [proposal, setProposal] = useState<{ section: string; key: string; value: string } | null>(null);
  const [ccaResult, setCcaResult] = useState<{ cca_id: string; status: string; impact_tier: string } | null>(null);
  const runSuggest = async () => {
    setBusy('suggest'); setErr(''); setSuggest(null);
    try { setSuggest(await apiJson('/api/v1/organism/config/ai-suggest', { method: 'POST', body: {} })); }
    catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };
  const submitProposal = async () => {
    if (!proposal) return;
    setBusy('propose'); setErr(''); setCcaResult(null);
    try {
      setCcaResult(await apiJson('/api/v1/cca/submit', { method: 'POST', body: {
        title: `Set ${proposal.section}.${proposal.key} = ${proposal.value}`,
        change_type: 'config_major',
        description: `Owner-proposed organism lever change from the Anatomy panel`,
        submitted_by: 'owner-anatomy-panel',
        config_change: { section: proposal.section, key: proposal.key, value: proposal.value },
      } }));
      setProposal(null);
    } catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };

  // ── W444 — the missing half of the two-path config design: DIRECT edits for ungoverned keys
  // (governed keys propose via the CCA above), the change history, and the reset guard.
  const [directEdit, setDirectEdit] = useState<{ section: string; key: string; value: string; nested?: boolean } | null>(null);
  const [directNote, setDirectNote] = useState('');
  const [directErr, setDirectErr] = useState('');   // W1256 - said beside the field it is about
  const submitDirect = async () => {
    if (!directEdit) return;
    //  W1256 - a setting of several values is sent as those values, read from the JSON in the field; what is not in
    //  that form is said beside the field, and nothing is sent
    let value: unknown = directEdit.value;
    if (directEdit.nested) {
      try { value = JSON.parse(directEdit.value); } catch { value = null; }
      if (!value || typeof value !== 'object' || Array.isArray(value)) {
        setDirectErr(`${directEdit.section}.${directEdit.key} was not changed: it holds several values, written as {"name": value, ...}, and what is in the box is not in that form. Correct it and press Apply again.`);
        return;
      }
    }
    setDirectErr('');
    setBusy('direct'); setErr(''); setDirectNote('');
    try {
      const d = await apiJson<any>('/api/v1/organism/config/update', { method: 'POST', body: {
        section: directEdit.section, key: directEdit.key, value,
        reason: 'Owner edit from the Anatomy panel',
      } });
      setDirectNote(`applied: ${directEdit.section}.${directEdit.key} → ${valueText(d.change?.new_value ?? value)}${d.note ? ` — ${d.note}` : ''}`);
      setDirectEdit(null); loadAll();
    } catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };
  const [history, setHistory] = useState<any>(null);
  const [showHistory, setShowHistory] = useState(false);
  const toggleHistory = () => {
    const next = !showHistory;
    setShowHistory(next);
    if (next && history == null) {
      apiJson<any>('/api/v1/organism/config/history').then(setHistory).catch(() => setHistory({ history: null }));
    }
  };
  const [resetRefusal, setResetRefusal] = useState<any>(null);
  const tryReset = async () => {
    setBusy('reset'); setErr(''); setResetRefusal(null);
    // W444 refuter catch: apiJson truncates a dict `detail` to a 300-char string, so parsing it
    // back was dead code and the Owner saw a raw JSON blob. Raw fetch keeps the full 409 body —
    // its `example` payload seeds the CCA proposal, so the two sides can never drift.
    try {
      const r = await fetch('/api/v1/organism/config/reset', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}',
      });
      if (r.ok) {
        // the route's ONLY honest behaviour is the 409 — success would mean the guard vanished
        setErr('reset unexpectedly succeeded without Change Control — the governance guard is missing');
      } else {
        const body = await bodyOrNull(r);
        const d = body?.detail;
        //  W1013 - a structured refusal is kept whole; a field check (a list) is said by its field, not dropped
        setResetRefusal(d && typeof d === 'object' && !Array.isArray(d) ? d : { why: bodyDetail(body, `HTTP ${r.status}`) });
      }
    } catch {
      setErr('reset check failed — backend unreachable');
    }
    setBusy('');
  };
  const submitResetProposal = async () => {
    setBusy('resetcca'); setErr(''); setCcaResult(null);
    try {
      const ex = resetRefusal?.example || {};
      setCcaResult(await apiJson('/api/v1/cca/submit', { method: 'POST', body: {
        title: ex.title || 'Reset organism config to defaults',
        change_type: ex.change_type || 'config_major',
        description: ex.description || 'Owner-requested reset of every organism lever to defaults',
        submitted_by: 'owner-anatomy-panel',
        config_change: ex.config_change || { reset: true },
      } }));
      setResetRefusal(null);
    } catch (e) { setErr(errorMessage(e)); }
    setBusy('');
  };

  const traitAxes = selGenome?.traits ? Object.keys(selGenome.traits) : [];

  return (
    <div className="space-y-6">
      {err && <p className="text-danger text-xs font-bold">{err}</p>}
      <ReadFailures failures={readFailures} />

      {/* ── Health & lifecycle ─────────────────────────────────────────── */}
      <div className="grid grid-cols-1 @[960px]:grid-cols-2 gap-4">
        {health && (
          <Card className="p-5">
            <h3 className="text-xs font-semibold text-ink-muted mb-2 flex items-center gap-2"><ShieldCheck size={14} /> Composite health — measured vs blended</h3>
            <div className="flex items-baseline gap-4 mb-2">
              <div><p className="text-3xl font-black text-ink">{pct(health.composite_health_measured_only)}</p>
                <p className="text-xs font-black uppercase text-ok">measured only</p></div>
              {/* W492 (FU-215) - "20% simulated" was a hard-coded constant while this card's own
                  health_basis line said "40% measured": with no circuits tracked, 60% of the blend is
                  unmeasured (40% DEFAULTED self-healing + 20% simulated ATP). Computed from the terms. */}
              <div><p className="text-xl font-black text-ink-muted">{pct(health.composite_health)}</p>
                <p className="text-xs font-black uppercase text-ink-muted" data-testid="blend-caption">
                  {(() => {
                    const terms = Object.values(health.composite_health_terms || {});
                    if (!terms.length) return 'blended (composition not reported)';
                    const un = terms.filter(t => !t.measured).reduce((a, t) => a + (Number(t.weight) || 0), 0);
                    return un > 0 ? `blended (${Math.round(un * 100)}% not measured)` : 'measured throughout';
                  })()}
                </p></div>
              <Chip tone="dim">{health.mode}</Chip>
            </div>
            <p className="text-xs text-ink-muted leading-relaxed mb-2">{health.health_basis}</p>
            {health.composite_health_terms && (
              <div className="flex flex-wrap gap-1.5">
                {Object.entries(health.composite_health_terms).map(([k, t]) => (
                  /* W492 (FU-215) - every unmeasured term printed SIMULATED, but a defaulted
                     self-healing reading is a DEFAULT, not a simulation. The word comes from the
                     term's own basis. */
                  <Chip key={k} tone={t.measured ? 'ok' : 'warn'} title={t.basis || (t.measured ? 'measured' : 'not measured')}>
                    {k} {pct(t.value)} · w{t.weight} · {t.measured ? 'measured'
                      : /default/i.test(String(t.basis || '')) ? 'DEFAULTED'
                      : /simulat/i.test(String(t.basis || '')) ? 'SIMULATED'
                      : 'NOT MEASURED'}
                  </Chip>
                ))}
              </div>
            )}
            {health.context_error && <p className="text-xs text-warn mt-2">organism context degraded: {health.context_error}</p>}
          </Card>
        )}
        {life && (
          <Card className="p-5">
            <h3 className="text-xs font-semibold text-ink-muted mb-2">Lifecycle pipeline</h3>
            <div className="flex items-center gap-2 flex-wrap mb-2">
              {['concept', 'prototype', 'commercialise'].map(s => (
                <Chip key={s} tone={life.lifecycle_stages_reached.includes(s) ? 'ok' : 'dim'}>{s} · {life.projects.by_stage?.[s] ?? 0}</Chip>
              ))}
              <Chip tone={life.vsb_spawned ? 'ok' : 'dim'}>VSBs {life.vsb_entities.total}</Chip>
              {/* W593 (FU-425) — the chip carries the BASIS for its own figure. This count matched a
                  vocabulary the writer had stopped using, so it read zero for every derived entity; a
                  reader had nothing on the surface to check it against. */}
              <Chip tone={life.vsb_operational ? 'ok' : 'dim'}
                    title={life.vsb_entities.operational_basis ?? 'no basis reported'}>
                {life.vsb_entities.operational} operational
              </Chip>
            </div>
            <p className="text-xs text-ink-secondary mb-1">Readiness {pct(life.commercialisation_readiness)} <span className="text-ink-muted">· {life.projects.pipeline_health}</span></p>
            <p className="text-xs text-ink-muted leading-relaxed">{life.commercialisation_readiness_basis}</p>
            <p className="text-xs text-warn italic leading-relaxed mt-1.5">{life.stages_note}</p>
          </Card>
        )}
      </div>

      {/* ── Systems: immune · nervous · self-healing ───────────────────── */}
      {systems && (
        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-xs font-semibold text-ink-muted flex items-center gap-2"><Waves size={14} /> Biomimetic systems</h3>
            <Chip tone="dim" title={systems.scope}>per-process, since start</Chip>
          </div>
          <div className="grid grid-cols-1 @[960px]:grid-cols-3 gap-3">
            <div className="p-3 rounded-xl bg-overlay border border-subtle">
              <p className="text-xs font-black uppercase text-ink-muted mb-1.5">Immune</p>
              <p data-testid="anatomy-immune-reading" className="text-lg font-black text-ink" title={systems.immune.observed_basis ?? undefined}>{immuneReading(systems.immune)} <Chip tone={systems.immune.threat_level === 'NOMINAL' ? 'ok' : 'warn'}>{systems.immune.threat_level}</Chip></p>
              <p className="text-xs text-ink-muted mb-1">{systems.immune.errors_in_window} errors in window</p>
              {(systems.immune.review_flags_in_window ?? 0) > 0 && (
                <p data-testid="immune-review-flags" className="text-xs text-warn mb-1">{systems.immune.review_flags_in_window} compliance review flag(s) in window — awaiting a human, not counted as errors</p>
              )}
              {systems.immune.hot_endpoint && <p className="text-xs text-warn">hot: {systems.immune.hot_endpoint} ({systems.immune.hot_endpoint_errors} errors)</p>}
              {(systems.immune.hot_endpoint_tied || []).length > 1 && (
                <p className="text-xs text-ink-muted">{systems.immune.hot_endpoint_tied!.length} endpoints tie at the top — none is singly hot</p>
              )}
              {(systems.immune.response_playbook || []).map((r, i) => <p key={i} className="text-xs text-ink-muted">{r}</p>)}
            </div>
            <div className="p-3 rounded-xl bg-overlay border border-subtle">
              <p className="text-xs font-black uppercase text-ink-muted mb-1.5">Nervous</p>
              <p className="text-lg font-black text-ink" title={Object.entries(systems.nervous.arousal_thresholds || {}).map(([k, v]) => `${k}: ${v}`).join(' · ')}>
                {systems.nervous.arousal_state} <span className="text-xs text-ink-muted font-bold">{systems.nervous.signal_rate_per_second}/s</span>
              </p>
              <div className="flex flex-wrap gap-1 my-1.5">
                {Object.entries(systems.nervous.total_signals).map(([k, v]) => <Chip key={k} tone="dim">{k} {v}</Chip>)}
              </div>
              <div className="flex items-center gap-1.5 mt-2">
                <select aria-label="Signal type to stimulate" value={stimType} onChange={e => setStimType(e.target.value as any)}
                  className="text-xs bg-surface border border-subtle rounded-lg p-1.5 text-ink-secondary">
                  {['sensory', 'motor', 'reflex', 'cognitive'].map(t => <option key={t} value={t}>{t}</option>)}
                </select>
                <button type="button" onClick={runStim} disabled={busy === 'stim'}
                  className="text-xs font-black uppercase px-2 py-1.5 rounded-lg border border-subtle text-ink-muted hover:text-ink">
                  {busy === 'stim' ? '…' : 'Stimulate'}
                </button>
              </div>
              <p className="text-xs text-ink-muted mt-1">injections are recorded with a manual: prefix — they cannot masquerade as organic signals</p>
            </div>
            <div className="p-3 rounded-xl bg-overlay border border-subtle">
              <p className="text-xs font-black uppercase text-ink-muted mb-1.5">Self-healing</p>
              <p className="text-lg font-black text-ink">{systems.self_healing.overall_health === null ? <span className="text-ink-muted text-sm">no data yet</span> : pct(systems.self_healing.overall_health)}</p>
              <p className="text-xs text-ink-muted leading-snug mb-1" title={systems.self_healing.health_basis}>{systems.self_healing.tracked_endpoints} circuits tracked · {systems.self_healing.open_circuits} open</p>
              {Object.entries(systems.self_healing.circuits).slice(0, 4).map(([ep, c]) => (
                <p key={ep} className="text-xs text-ink-muted truncate">{ep}: <span className={c.state.startsWith('OPEN') ? 'text-warn' : 'text-ok'}>{c.state}</span> · {c.total_failures}/{c.total_calls} failed</p>
              ))}
              <p className="text-xs text-ink-muted mt-1">trip rule: {systems.self_healing.thresholds.failure_threshold} consecutive failures (≤{systems.self_healing.thresholds.window_seconds}s apart) · retry after {systems.self_healing.thresholds.recovery_timeout}s</p>
            </div>
          </div>
          <div className="grid grid-cols-1 @[960px]:grid-cols-2 gap-3 mt-3">
            <div>
              <p className="text-xs font-semibold text-ink-muted mb-1">Signal feed (latest 25)</p>
              <div role="region" aria-label="Signal feed" tabIndex={0} className="max-h-36 overflow-y-auto space-y-0.5">
                {signalsUnread && signals.length === 0 && (
                  <p className="text-xs text-warn italic" data-testid="anatomy-signals-unread">The signal feed could not be read, so this is not a feed of none.</p>
                )}
                {signals.map((s, i) => (
                  <p key={i} className="text-xs text-ink-muted truncate">
                    <span className="text-ink-muted">{s.age_seconds}s</span> · <span className="text-accent">{s.signal_type}</span> · {s.source} — {s.payload}
                  </p>
                ))}
              </div>
            </div>
            <div>
              <p className="text-xs font-semibold text-ink-muted mb-1">
                Healing log {healLog && <span className="normal-case">· showing {healLog.events.length} of {healLog.events_ever} events ever (cap {healLog.capacity})</span>}
              </p>
              <div role="region" aria-label="Healing log" tabIndex={0} className="max-h-36 overflow-y-auto space-y-0.5">
                {(healLog?.events || []).slice().reverse().map((e, i) => (
                  <p key={i} className="text-xs text-ink-muted truncate">{e.ts.slice(11, 19)} · {e.endpoint} → <span className="text-warn">{e.state}</span> — {e.reason}</p>
                ))}
                {/* W998 - an unread log said "no healing events this process" */}
                {healUnread && !healLog
                  ? <p className="text-xs text-warn italic" data-testid="anatomy-heal-log-unread">The healing log could not be read, so this is not a log of none.</p>
                  : (!healLog || healLog.events.length === 0) && <p className="text-xs text-ink-muted italic">no healing events this process</p>}
              </div>
            </div>
          </div>
        </Card>
      )}

      {/* ── Genome Lab ─────────────────────────────────────────────────── */}
      <Card className="p-5">
        <h3 className="text-xs font-semibold text-ink-muted mb-1 flex items-center gap-2"><Dna size={14} /> Genome lab</h3>
        <p className="text-xs text-ink-muted mb-3 leading-relaxed">
          Encode an entity into a 10-axis trait genome, then mutate or cross lineages. Every number carries its
          provenance — an unencoded genome says so instead of wearing a flat radar, and <span className="text-accent">no fitness here is ever evaluated</span> (there is no selection step; the labels say inherited, not earned).
        </p>
        {entGenomes?.basis && (
          <p data-testid="entity-genomes-basis" className="text-xs text-warn mb-3 leading-relaxed border border-warn/30 rounded-lg p-2">
            {entGenomes.basis}
          </p>
        )}
        <div className="mb-3 empty:hidden"><SendOutside doors={['/api/v1/organism/genome/encode']} /></div>
        <div className="flex items-center gap-2 flex-wrap mb-3">
          <input value={encName} onChange={e => setEncName(e.target.value)}
            className="flex-1 min-w-48 text-xs bg-overlay border border-subtle rounded-lg p-2 text-ink-secondary" placeholder="Entity to encode…" />
          <input value={encDomain} onChange={e => setEncDomain(e.target.value)}
            className="w-28 text-xs bg-overlay border border-subtle rounded-lg p-2 text-ink-secondary" placeholder="domain" />
          <Button onClick={runEncode} disabled={busy === 'encode' || !encName.trim()} className="flex items-center gap-1.5 bg-accent text-accent-ink text-xs">
            {busy === 'encode' ? <Loader2 size={12} className="animate-spin" /> : <Sparkles size={12} />} Encode
          </Button>
        </div>
        <div className="grid grid-cols-1 @[960px]:grid-cols-2 gap-3">
          <div className="max-h-56 overflow-y-auto space-y-1.5">
            {(genomes ?? []).map(g => (
              <button key={g.genome_id} type="button" onClick={() => openGenome(g.genome_id)}
                className={`w-full text-left p-2 rounded-lg border transition-colors ${selGenome?.genome_id === g.genome_id ? 'border-accent/40 bg-accent/5' : 'border-subtle bg-overlay hover:border-subtle'}`}>
                <p className="text-xs font-bold text-ink truncate">{g.entity_name} <span className="text-ink-muted">g{g.generation}</span></p>
                <p className="text-xs text-ink-muted truncate" title={g.fitness_provenance}>
                  fitness {g.fitness_score ?? 'not recorded'} · {g.fitness_provenance?.split(' ')[0] ?? 'unknown'}
                  {g.encoded === false && <span className="text-warn"> · NOT ENCODED</span>}
                </p>
              </button>
            ))}
            {genomes !== null && genomes.length === 0 && <p className="text-xs text-ink-muted italic">no genomes yet — encode one above</p>}
            {pop && (
              /* NO POPULATION MEAN HERE, BY DESIGN. Nothing in this platform evaluates fitness, so a mean
                 over self-declared guesses, unencoded defaults and inherited means is not a measurement of
                 genetic health. The backend's own sentence, plus what the population is actually made of. */
              <div data-testid="genome-population-basis"
                   className="mt-2 pt-2 border-t border-subtle space-y-1">
                {pop.mean_fitness === null ? (
                  <p data-testid="genome-mean-not-measured" className="text-xs text-warn leading-relaxed">
                    {pop.mean_fitness_basis}
                  </p>
                ) : (
                  <p className="text-xs text-ink-muted">population mean {pop.mean_fitness}</p>
                )}
                {pop.mean_declared_fitness !== null && (
                  <p className="text-xs text-ink-muted">
                    self-declared mean {pop.mean_declared_fitness} — what models claimed, unverified
                  </p>
                )}
                {Object.keys(pop.fitness_composition || {}).length > 0 && (
                  <p data-testid="genome-fitness-composition" className="text-xs text-ink-muted">
                    {Object.entries(pop.fitness_composition).map(([k, v]) => `${v} ${k}`).join(' · ')}
                  </p>
                )}
              </div>
            )}
            {/* W998 - this fired when ANY section had failed; it is the genome population's own failure */}
            {genomes === null && readFailures['the genome population'] && <p className="text-xs text-warn italic" data-testid="anatomy-genomes-unread">genome list failed to load — not empty, unknown</p>}
          </div>
          {selGenome ? (
            <div className="p-3 rounded-xl bg-overlay border border-subtle">
              <p className="text-xs font-black text-ink mb-1">{selGenome.entity_name} <span className="text-ink-muted">gen {selGenome.generation}</span></p>
              <div className="flex flex-wrap gap-1 mb-2">
                {selGenome.served_by && <Chip tone={selGenome.encoded ? 'ok' : 'warn'}>served by {selGenome.served_by}</Chip>}
                {selGenome.encoded === false && <Chip tone="warn">not encoded — defaults</Chip>}
                <Chip tone="dim" title={selGenome.fitness_provenance || 'this genome predates provenance tracking'}>
                  fitness {selGenome.fitness_score ?? 'not recorded'} · {
                    !selGenome.fitness_provenance ? 'provenance unknown (pre-W438)'
                    : selGenome.fitness_provenance.includes('inherited') ? 'inherited'
                    : selGenome.fitness_provenance.includes('default') ? 'default'
                    : 'ai-declared'}
                </Chip>
                {selGenome.crossover_method && <Chip tone="dim">{selGenome.crossover_method} crossover</Chip>}
              </div>
              {selGenome.encoding_note && <p className="text-xs text-warn italic mb-2">{selGenome.encoding_note}</p>}
              {/* P3.26 clause (6) — a crossover yields a CANDIDATE constitution, never an entity */}
              {selGenome.candidate && <p data-testid="genome-candidate" className="text-xs text-ink-muted mb-2">{selGenome.candidate_basis}</p>}
              {/* W492 (FU-198) - mutate and crossover wrote no trait_provenance, so this pre-W438
                  fallback fired for genomes created seconds ago and the bars were drawn in the
                  'analysed' colour. They carry their lineage now; this note is for genuinely old
                  records, and it says which case it is. */}
              {!selGenome.trait_provenance && (
                <p className="text-xs text-warn italic mb-2" data-testid="genome-provenance-unknown">
                  {selGenome.parent_genomes?.length
                    ? 'derived from a parent record that carries no provenance — whether these axes descend from analysed or defaulted values is unknown'
                    : 'encoded before provenance tracking (pre-W438) — whether these axes were analysed or defaulted is unknown; a flat all-0.5 vector here is almost certainly unencoded'}
                </p>
              )}
              <div className="space-y-0.5 mb-2">
                {traitAxes.map(a => {
                  const defaulted = selGenome.trait_provenance?.defaulted?.includes(a);
                  const v = selGenome.traits![a];
                  return (
                    <div key={a} className="flex items-center gap-2">
                      <span className={`text-xs font-bold uppercase w-24 shrink-0 ${defaulted ? 'text-ink-muted' : 'text-ink-secondary'}`}>{a}{defaulted && <span className="sr-only"> (defaulted)</span>}</span>
                      <div className="flex-1 h-1.5 rounded bg-surface"><div className={`h-1.5 rounded ${defaulted ? 'bg-slate-700' : 'bg-accent'}`} style={{ width: `${v * 100}%` }} /></div>
                      <span className={`text-xs w-8 ${defaulted ? 'text-ink-muted' : 'text-ink-secondary'}`}>{v.toFixed(2)}</span>
                    </div>
                  );
                })}
              </div>
              {(selGenome.mutations || []).length > 0 && (
                <div className="mb-2">
                  <p className="text-xs font-black uppercase text-ink-muted">mutations (before → after)</p>
                  {selGenome.mutations!.map((m, i) => <p key={i} className="text-xs text-ink-muted">{m}</p>)}
                </div>
              )}
              <div className="flex items-center gap-1.5 flex-wrap">
                <button type="button" onClick={() => runMutate(selGenome.genome_id)} disabled={!!busy}
                  className="text-xs font-black uppercase px-2 py-1 rounded-lg border border-subtle text-ink-muted hover:text-ink flex items-center gap-1">
                  {busy === 'mutate' ? '…' : <><Play size={10} /> Mutate</>}
                </button>
                <select aria-label="Genome to cross with" value={crossB} onChange={e => setCrossB(e.target.value)}
                  className="text-xs bg-surface border border-subtle rounded-lg p-1 text-ink-muted max-w-36">
                  <option value="">× cross with…</option>
                  {(genomes ?? []).filter(g => g.genome_id !== selGenome.genome_id).map(g => <option key={g.genome_id} value={g.genome_id}>{g.entity_name}</option>)}
                </select>
                <button type="button" onClick={() => runCross(selGenome.genome_id)} disabled={!!busy || !crossB}
                  className="text-xs font-black uppercase px-2 py-1 rounded-lg border border-subtle text-ink-muted hover:text-ink flex items-center gap-1 disabled:opacity-40">
                  {busy === 'cross' ? '…' : <><GitMerge size={10} /> Crossover</>}
                </button>
              </div>
            </div>
          ) : <p className="text-xs text-ink-muted italic p-3">select a genome to inspect its provenance</p>}
        </div>
      </Card>

      {/* ── Config — an honest lever panel, not a settings form ─────────── */}
      {config && (
        <Card className="p-5">
          <h3 className="text-xs font-semibold text-ink-muted mb-1 flex items-center gap-2"><Settings2 size={14} /> Reconfiguration — the wiring truth</h3>
          <p className="text-xs text-ink-muted mb-3 leading-relaxed">
            Only <span className="text-accent">wired</span> keys change live behaviour; stored-only keys are displayed so a dead
            switch can never pass as a control. The four live levers are <span className="text-accent-2">CCA-governed</span> —
            proposing one submits an audited change request (review + apply happen on the Change Control surface, arms-length).
          </p>
          {config.change_rule && <p data-testid="config-change-rule" className="text-xs text-ink-secondary mb-3">{config.change_rule}</p>}
          {config.store_unreadable && <p data-testid="config-store-unreadable" className="text-xs text-danger font-bold mb-3">{config.store_unreadable}</p>}
          <div className="grid grid-cols-1 @[640px]:grid-cols-2 gap-1.5 mb-3">
            {config.key_wiring.map(k => {
              const val = config.config?.[k.section]?.[k.key];
              return (
                <div key={`${k.section}.${k.key}`} className="flex flex-wrap items-center justify-between gap-2 p-2 rounded-lg bg-overlay border border-subtle">
                  <div className="min-w-0">
                    {/* W1256 - a setting that holds settings of its own is a nested list: String() read "[object Object]" */}
                    {isPlainValue(val)
                      ? <p className="text-xs font-bold text-ink-secondary truncate">{k.section}.{k.key} = <span className="text-ink">{valueText(val)}</span></p>
                      : <div data-testid="config-nested" className="text-xs font-bold text-ink-secondary">{k.section}.{k.key}:<div className="text-ink font-normal"><ValueView value={val} /></div></div>}
                    <p className="text-xs text-ink-muted truncate" title={k.consumer}>{k.consumer}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-1 min-w-0">
                    {k.governed && <Chip tone="gov">governed</Chip>}
                    <Chip tone={k.wired && k.consumer_can_act !== false ? 'ok' : 'dim'}>{!k.wired ? 'stored-only' : k.consumer_can_act === false ? 'wired · cannot act' : 'wired'}</Chip>
                    {k.consumer_can_act === false && <span className="text-xs text-warn" data-testid="consumer-cannot-act">{k.consumer_can_act_basis}</span>}
                    {k.governed ? (
                      <button type="button" onClick={() => setProposal({ section: k.section, key: k.key, value: editText(val) })}
                        className="text-xs font-black uppercase px-1.5 py-0.5 rounded border border-accent-2/40 text-accent-2 hover:bg-accent-2/10">propose</button>
                    ) : config.may_change === false ? null : (
                      /* W444 — ungoverned keys take the DIRECT path by design; only governed
                         levers must go through the CCA. The stored-only chip keeps this honest. */
                      <button type="button" onClick={() => { setDirectErr(''); setDirectEdit({ section: k.section, key: k.key, value: editText(val), nested: !isPlainValue(val) }); }}
                        className="text-xs font-black uppercase px-1.5 py-0.5 rounded border border-subtle text-ink-muted hover:bg-surface-raised">edit</button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
          {proposal && (
            <div className="p-3 rounded-xl bg-accent-2/5 border border-accent-2/20 mb-3 flex items-center gap-2 flex-wrap">
              <p className="text-xs font-bold text-ink-secondary">Propose {proposal.section}.{proposal.key} =</p>
              <input value={proposal.value} onChange={e => setProposal({ ...proposal, value: e.target.value })}
                className="w-24 text-xs bg-overlay border border-subtle rounded-lg p-1.5 text-ink" />
              <Button onClick={submitProposal} disabled={busy === 'propose'} className="flex items-center gap-1.5 bg-highlight text-accent-ink text-xs">
                {busy === 'propose' ? <Loader2 size={11} className="animate-spin" /> : <Send size={11} />} Submit to CCA
              </Button>
              <button type="button" onClick={() => setProposal(null)} className="text-xs text-ink-muted hover:text-ink">cancel</button>
            </div>
          )}
          {ccaResult && (
            <p className="text-xs text-ok mb-3">
              Submitted as {ccaResult.cca_id} · tier {ccaResult.impact_tier} · status {ccaResult.status} — track and implement it on the Change Control page.
            </p>
          )}
          {directEdit && (
            <div className="p-3 rounded-xl bg-surface/60 border border-subtle mb-3 flex items-center gap-2 flex-wrap">
              <p className="text-xs font-bold text-ink-secondary">Set {directEdit.section}.{directEdit.key} =</p>
              {directEdit.nested && (
                <p data-testid="config-edit-nested" className="basis-full text-xs text-ink-muted">
                  This setting holds several values. Change them in the box, keeping the form {'{"name": value, ...}'}, then press Apply.
                </p>
              )}
              <input value={directEdit.value} onChange={e => setDirectEdit({ ...directEdit, value: e.target.value })}
                aria-label="config value"
                className={`${directEdit.nested ? 'flex-1 min-w-[220px] font-mono' : 'w-24'} text-xs bg-overlay border border-subtle rounded-lg p-1.5 text-ink`} />
              <Button onClick={submitDirect} disabled={busy === 'direct'} className="flex items-center gap-1.5 bg-surface-raised text-ink text-xs">
                {busy === 'direct' ? <Loader2 size={11} className="animate-spin" /> : <Settings2 size={11} />} Apply
              </Button>
              <button type="button" onClick={() => { setDirectEdit(null); setDirectErr(''); }} className="text-xs text-ink-muted hover:text-ink">cancel</button>
              {directErr && <p data-testid="config-edit-refused" className="basis-full text-xs font-bold text-warn">{directErr}</p>}
            </div>
          )}
          {directNote && <p className="text-xs text-ok mb-3">{directNote}</p>}
          {/* W444 — the reset guard, visible: this route's only honest behaviour is the 409
              pointing at Change Control (a reset flips every wired lever at once). */}
          <div className="flex items-center gap-2 mb-3 flex-wrap">
            {config.may_change !== false && <button type="button" onClick={tryReset} disabled={busy === 'reset'}
              className="text-xs font-black uppercase px-2 py-1 rounded border border-subtle text-ink-muted hover:bg-surface-raised">
              Reset to defaults
            </button>}
            <button type="button" onClick={toggleHistory}
              className="text-xs font-black uppercase px-2 py-1 rounded border border-subtle text-ink-muted hover:bg-surface-raised">
              {showHistory ? 'hide change history' : 'Change history'}
            </button>
          </div>
          {resetRefusal && (
            <div className="p-3 rounded-xl bg-warn/5 border border-warn/30 mb-3">
              <p className="text-xs font-bold text-warn">Refused (as designed): {String(resetRefusal.why || resetRefusal.refused || 'a reset is governed')}</p>
              <Button onClick={submitResetProposal} disabled={busy === 'resetcca'} className="flex items-center gap-1.5 bg-highlight text-accent-ink text-xs mt-2">
                {busy === 'resetcca' ? <Loader2 size={11} className="animate-spin" /> : <Send size={11} />} Submit reset proposal to CCA
              </Button>
            </div>
          )}
          {showHistory && (
            <div className="p-3 rounded-xl bg-overlay border border-subtle mb-3">
              <p className="text-xs font-semibold text-ink-muted mb-1.5">Config change history</p>
              {history == null && <p className="text-xs text-ink-muted italic">loading…</p>}
              {history != null && history.history == null && <p data-testid="config-history-unreadable" className="text-xs text-danger font-bold">{history.store_unreadable || 'history unavailable — the read failed (this is not "no changes")'}</p>}
              {history?.history != null && history.history.length === 0 && <p className="text-xs text-ink-muted italic">no changes recorded yet</p>}
              {(history?.history ?? []).map((c: any, i: number) => (
                <p key={i} className="text-xs font-mono text-ink-muted">
                  {String(c.applied_at || c.at || '').slice(0, 19)} · {c.section}.{c.key}: {'old_value' in c ? <>{valueText(c.old_value)} → <span className="text-ink">{valueText(c.new_value)}</span></> : <>→ <span className="text-ink">{valueText(c.new_value)}</span></>}
                  <span className="text-ink-muted">{c.updated_by ? ` · by ${c.updated_by}` : ''}{c.wired === false ? ' · stored-only' : ''}</span>
                </p>
              ))}
              {history?.left_out && <p data-testid="config-history-left-out" className="text-xs text-ink-muted mt-1">{history.left_out}</p>}
              {history?.note && <p className="text-xs text-ink-muted italic mt-1">{history.note}</p>}
            </div>
          )}
          <div className="mb-2 empty:hidden"><SendOutside doors={['/api/v1/organism/config/ai-suggest']} testId="send-outside-suggest"
            more={() => 'You type nothing for this one: what would be sent is the platform\'s own readings and settings.'} /></div>
          <div className="flex items-center gap-2 mb-2">
            <Button onClick={runSuggest} disabled={busy === 'suggest'} className="flex items-center gap-1.5 bg-surface text-ink-secondary text-xs">
              {busy === 'suggest' ? <Loader2 size={11} className="animate-spin" /> : <Sparkles size={11} />} AI-suggest changes
            </Button>
            {suggest && (() => { const b = provenanceBadge(suggest.served_by, suggest.is_external); return <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
          </div>
          {suggest && suggest.suggestions.length === 0 && <p className="text-xs text-ink-muted italic">no suggestions parsed from this serve — advisory only, nothing fabricated to fill the gap</p>}
          {(suggest?.suggestions || []).map((s, i) => (
            <div key={i} className="p-2 rounded-lg bg-overlay border border-subtle mb-1 flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="text-xs text-ink-secondary truncate">{s.section}.{s.key} → <span className="text-ink">{s.suggested_value}</span></p>
                <p className="text-xs text-ink-muted truncate">{s.rationale}</p>
              </div>
              <div className="flex items-center gap-1 shrink-0">
                {!s.valid && <Chip tone="warn" title={s.invalid_reason}>invalid</Chip>}
                <Chip tone={s.wired ? 'ok' : 'dim'}>{s.wired ? 'wired' : 'changes nothing'}</Chip>
                {s.valid && s.governed && (
                  <button type="button" onClick={() => setProposal({ section: s.section, key: s.key, value: editText(s.coerced_value) })}
                    className="text-xs font-black uppercase px-1.5 py-0.5 rounded border border-accent-2/40 text-accent-2 hover:bg-accent-2/10">propose</button>
                )}
              </div>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
};
