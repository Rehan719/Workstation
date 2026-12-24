import React, { useEffect, useState } from 'react';
import { HoldMark } from '../../components/HoldMark';   // G81 - this section names its hold
import { useSearchParams } from 'react-router-dom';
import { Card } from '@workstation/ui';
import { apiJson, errorMessage } from '../../lib/api';

// Merged round G41 (W3121 BM-20, P16.23; W3333 AP-34, P17.33; integration I11) - THE ONE CENTRE PAGE: the Command
// Centre (Migration), the Collaboration Centre, the MCP grants tab (MCP-B04's governance panel) and the capability tab
// (OS-02b's panel), one page in the shell with four tabs. Held (H66) for the review accounts.
//
// READ-ONLY. Every word, state and basis here is the server's: each step, level and protocol state is three-valued
// (met / not met / not run; verified true / verified false / not assessed; true / false / not run) with the basis the
// server computed. NO PERCENTAGE, PROGRESS BAR OR SINGLE SCORE is drawn (Centre.test.tsx scans for them), and nothing
// is summed into one figure. An imported identifier (a file name as stated, a sheet or column name, a source's own
// label, a peer's label or address) arrives fenced ({untrusted: "\"...\""}) and is drawn only inside its fence, marked
// as imported material; a peer's address is text, never a link, and nothing on this page is fetched from it (S-6).

export type Fenced = { untrusted: string };
type Fact = { state: string; value: boolean | null; basis: string };
type Step = Fact & { step: string };
type Level = Fact & { level: string };
type Mine = { mandates: { mandate_id: string; entry: { kind: string; word: string }; state: string; versions: number }[];
  entries: { kind: string; word: string }[]; sentence: string; operator_sentence: string };
type Status = {
  mandate_id: string; entry: { kind: string; word: string };
  mandate: { state: string; versions: { version: number; made_at: string; digest: string }[]; entity: string | null };
  restricted: string | null; steps: Step[]; levels: Level[];
  approvals_waiting: { kind: string; id?: string; basis: string }[];
  sources: { items: { item_id: string; name: Fenced; zone: string; verdict: string; size: number;
    objects: { object: Fenced; inspected: string; records: number | null }[] }[]; zones: Record<string, number>; basis: string };
  ledger: { by_disposition: Record<string, number>; ledgers: number; basis: string };
  exceptions: { crosswalk: { exception_id: string; object_type: string; source: Fenced; source_id: Fenced;
    candidates: number; state: string }[]; staging: number; basis: string };
  authority: { functions: { function: Fenced; state: string; object_types: Fenced[] }[];
    cutovers: { function: Fenced; direction: string; at: string }[]; basis: string };
  equivalence: { rows: { function: string; status: string; disposition: string | null; proposals: number }[]; basis: string };
  unread: string[]; sentence: string; operator_sentence: string;
};
type NsState = { namespace: string; name: string; status: string; states: Record<string, Fact> };
type Collab = {
  namespaces: NsState[]; not_spoken: { namespace: string; status: string }[];
  peers: { read: boolean; basis?: string; said?: string; rows?: { id: string; peer_kind: string; label: Fenced;
    protocols: string[]; state: string; endpoint: Fenced | null }[] };
  approvals_waiting?: { count: number; basis: string };
  delegations: { read: boolean; basis?: string; live?: { id: string; protocols: string[]; expires_at: string }[] };
  stops: { read: boolean; basis?: string; said?: string; standing?: { id: string; scope: string; at: string }[] };
  coverage: { read: boolean; basis: string; namespaces?: string[]; counts?: Record<string, number>;
    rows?: { realm: string; domain: string; rule: string; rule_text: string; cells: Record<string, string> }[] };
};
type Panel = { held: boolean; said?: string; rows?: { id: string; lifecycle: string; tools: number; admitted: string }[];
  grants?: { id: string; scope: string; expires_at: string; state: string }[];
  agreements?: { id: string; provider: string; consumer: string; tools: string[]; expires_at: string; state: string }[];
  counts?: Record<string, Record<string, number>> };
type Lifecycle = { leads: { lead_id: string; kind: string; function: string | null; state: string; basis: string }[];
  states: string[]; basis: string };

export const TABS = [
  { id: 'migration', label: 'Migration (Command Centre)' },
  { id: 'collaboration', label: 'Collaboration' },
  { id: 'mcp', label: 'MCP grants' },
  { id: 'capability', label: 'Capability' },
] as const;
type TabId = typeof TABS[number]['id'];

/** An imported identifier, drawn only inside its fence and marked as imported material. */
export function FencedText({ f }: { f: Fenced | null | undefined }) {
  if (!f) return <span className="text-ink-muted">none</span>;
  return (
    <code data-fenced="imported" title="imported material, untrusted: shown as text, never followed"
      className="rounded border border-subtle bg-surface-raised px-1 text-ink-secondary">{f.untrusted}</code>
  );
}

function useRead<T>(url: string | null): { data: T | null; err: string } {
  const [data, setData] = useState<T | null>(null);
  const [err, setErr] = useState('');
  useEffect(() => {
    if (!url) return undefined;
    let live = true;
    setData(null); setErr('');
    apiJson<T>(url).then(d => { if (live) setData(d); }).catch(e => { if (live) setErr(errorMessage(e)); });
    return () => { live = false; };
  }, [url]);
  return { data, err };
}

/** A fact's name, its three-valued word and its basis (the caller's <li> carries the test id). */
function FactText({ name, f }: { name: string; f: Fact }) {
  return (
    <>
      <span className="font-semibold text-ink">{name}</span>: <span className="text-ink-secondary">{f.state}</span>
      <span className="text-ink-muted"> ({f.basis})</span>
    </>
  );
}

function MandateStatus({ id }: { id: string }) {
  const { data: s, err } = useRead<Status>(`/api/v1/migrations/${encodeURIComponent(id)}/centre`);
  if (err) return <p data-testid="centre-status-unread" className="text-xs text-ink-muted">{err}</p>;
  if (!s) return <p className="text-xs text-ink-muted">Reading the mandate.</p>;
  return (
    <div data-testid="centre-status" className="space-y-4">
      <HoldMark id="H66" />
      <p className="text-xs text-ink-secondary">Mandate {s.mandate_id}: {s.entry.word}; {s.mandate.state};
        {' '}{s.mandate.versions.length} version(s){s.mandate.entity ? `; entity ${s.mandate.entity}` : ''}</p>
      {s.restricted && <p data-testid="centre-restricted" className="text-xs text-ink-secondary">{s.restricted}</p>}
      <section><h4 className="text-xs font-semibold text-ink-muted">The ten steps</h4>
        <ol className="space-y-0.5">{s.steps.map(x => <li key={x.step} data-testid={`centre-step-${x.step}`} className="text-xs"><FactText name={x.step} f={x} /></li>)}</ol>
      </section>
      <section><h4 className="text-xs font-semibold text-ink-muted">The five levels, each verified separately</h4>
        <ul className="space-y-0.5">{s.levels.map(x => <li key={x.level} data-testid="centre-level" className="text-xs"><FactText name={x.level} f={x} /></li>)}</ul>
      </section>
      <section data-testid="centre-approvals"><h4 className="text-xs font-semibold text-ink-muted">Approvals waiting ({s.approvals_waiting.length})</h4>
        <ul className="text-xs text-ink-secondary">{s.approvals_waiting.map((a, i) => <li key={i}>{a.basis}</li>)}</ul>
      </section>
      <section data-testid="centre-sources"><h4 className="text-xs font-semibold text-ink-muted">Sources</h4>
        <ul className="text-xs space-y-1">{s.sources.items.map(it => (
          <li key={it.item_id} className="text-ink-secondary">{it.item_id} <FencedText f={it.name} />: {it.zone}, {it.verdict}
            <ul className="pl-3">{it.objects.map((o, i) => <li key={i}><FencedText f={o.object} />: {o.inspected}
              {o.records != null ? `, ${o.records} record(s)` : ''}</li>)}</ul></li>))}</ul>
        <p className="text-xs text-ink-muted">{s.sources.basis}</p>
      </section>
      <section data-testid="centre-ledger"><h4 className="text-xs font-semibold text-ink-muted">The ledger by disposition</h4>
        <ul className="text-xs text-ink-secondary">{Object.entries(s.ledger.by_disposition).map(([d, n]) => <li key={d}>{d}: {n}</li>)}</ul>
        <p className="text-xs text-ink-muted">{s.ledger.basis}</p>
      </section>
      <section data-testid="centre-exceptions"><h4 className="text-xs font-semibold text-ink-muted">Exceptions</h4>
        <ul className="text-xs text-ink-secondary">{s.exceptions.crosswalk.map(x => (
          <li key={x.exception_id}>{x.exception_id} ({x.object_type}) <FencedText f={x.source} /> <FencedText f={x.source_id} />:
            {' '}{x.candidates} candidate(s), {x.state}</li>))}
          <li>staging: {s.exceptions.staging}</li></ul>
        <p className="text-xs text-ink-muted">{s.exceptions.basis}</p>
      </section>
      <section data-testid="centre-authority"><h4 className="text-xs font-semibold text-ink-muted">The authority register</h4>
        <ul className="text-xs text-ink-secondary">{s.authority.functions.map((f, i) => <li key={i}><FencedText f={f.function} />: {f.state}</li>)}</ul>
        <p className="text-xs text-ink-muted">{s.authority.basis}</p>
      </section>
      <section data-testid="centre-equivalence"><h4 className="text-xs font-semibold text-ink-muted">The equivalence matrix</h4>
        <ul className="text-xs text-ink-secondary">{s.equivalence.rows.map(r => (
          <li key={r.function}>{r.function}: {r.status}{r.disposition ? ` (${r.disposition})` : ''}, {r.proposals} proposal(s)</li>))}</ul>
        <p className="text-xs text-ink-muted">{s.equivalence.basis}</p>
      </section>
      {s.unread.length > 0 && <ul data-testid="centre-unread" className="text-xs text-ink-muted">{s.unread.map(u => <li key={u}>{u}</li>)}</ul>}
      <p data-testid="centre-sentence" className="text-xs text-ink-muted">{s.sentence}</p>
      <p data-testid="centre-operator" className="text-xs text-ink-muted">{s.operator_sentence}</p>
    </div>
  );
}

function MigrationTab() {
  const { data, err } = useRead<Mine>('/api/v1/migrations/centre');
  const [chosen, setChosen] = useState<string | null>(null);
  return (
    <div className="space-y-3">
      {err && <p data-testid="centre-mine-unread" className="text-xs text-ink-muted">{err}</p>}
      {data && (
        <>
          <p className="text-xs text-ink-secondary">Entry: {data.entries.map(e => e.word).join(' or ')}.</p>
          {data.mandates.length === 0
            ? <p data-testid="centre-none" className="text-xs text-ink-muted">No mandate names you as its representative.</p>
            : <ul data-testid="centre-mandates" className="text-xs space-y-1">{data.mandates.map(m => (
              <li key={m.mandate_id}><button type="button" className="underline text-ink" onClick={() => setChosen(m.mandate_id)}>
                {m.mandate_id}</button> <span className="text-ink-muted">{m.entry.word}; {m.state}</span></li>))}</ul>}
          {chosen && <MandateStatus id={chosen} />}
          {!chosen && <p data-testid="centre-operator" className="text-xs text-ink-muted">{data.operator_sentence}</p>}
        </>
      )}
    </div>
  );
}

const STATE_ORDER = ['built', 'connected', 'enabled', 'native', 'live', 'verified', 'authorised', 'operational'];

function CollaborationTab() {
  const { data: c, err } = useRead<Collab>('/api/v1/interop/centre');
  if (err) return <p data-testid="centre-collab-unread" className="text-xs text-ink-muted">{err}</p>;
  if (!c) return <p className="text-xs text-ink-muted">Reading the protocol states.</p>;
  return (
    <div data-testid="centre-collab" className="space-y-4">
      {c.namespaces.map(n => (
        <section key={n.namespace} data-testid={`centre-ns-${n.namespace}`}>
          <h4 className="text-xs font-semibold text-ink">{n.namespace} ({n.name}): {n.status}</h4>
          <ul className="space-y-0.5">{STATE_ORDER.filter(k => n.states[k]).map(k =>
            <li key={k} data-testid={`centre-ns-${n.namespace}-${k}`} className="text-xs"><FactText name={k} f={n.states[k]} /></li>)}</ul>
        </section>
      ))}
      <section data-testid="centre-peers"><h4 className="text-xs font-semibold text-ink-muted">Peers</h4>
        {c.peers.read ? (
          <>
            <ul className="text-xs text-ink-secondary">{(c.peers.rows || []).map(p => (
              <li key={p.id}>{p.id} <FencedText f={p.label} />: {p.protocols.join(', ')}; {p.state}
                {p.endpoint && <> at <FencedText f={p.endpoint} /></>}</li>))}
              {(c.peers.rows || []).length === 0 && <li>No peer is listed.</li>}</ul>
            <p className="text-xs text-ink-muted">{c.peers.said}</p>
          </>
        ) : <p className="text-xs text-ink-muted">{c.peers.basis}</p>}
      </section>
      {c.approvals_waiting && <p data-testid="centre-collab-approvals" className="text-xs text-ink-secondary">
        Approvals waiting: {c.approvals_waiting.count} ({c.approvals_waiting.basis})</p>}
      <section data-testid="centre-delegations"><h4 className="text-xs font-semibold text-ink-muted">Delegations live</h4>
        {c.delegations.read
          ? <ul className="text-xs text-ink-secondary">{(c.delegations.live || []).map(d => <li key={d.id}>{d.id}: {d.protocols.join(', ')} until {d.expires_at}</li>)}
            {(c.delegations.live || []).length === 0 && <li>None live.</li>}</ul>
          : <p className="text-xs text-ink-muted">{c.delegations.basis}</p>}
      </section>
      <section data-testid="centre-stops"><h4 className="text-xs font-semibold text-ink-muted">Stops standing</h4>
        {c.stops.read
          ? <><ul className="text-xs text-ink-secondary">{(c.stops.standing || []).map(s => <li key={s.id}>{s.id}: {s.scope} since {s.at}</li>)}
              {(c.stops.standing || []).length === 0 && <li>None standing.</li>}</ul>
            <p className="text-xs text-ink-muted">{c.stops.said}</p></>
          : <p className="text-xs text-ink-muted">{c.stops.basis}</p>}
      </section>
      <section data-testid="centre-coverage"><h4 className="text-xs font-semibold text-ink-muted">The coverage matrix</h4>
        {c.coverage.read && c.coverage.rows ? (
          <div className="overflow-x-auto">
            <table className="text-xs text-ink-secondary">
              <thead><tr><th className="text-left pr-2">realm</th><th className="text-left pr-2">domain</th>
                {(c.coverage.namespaces || []).map(n => <th key={n} className="text-left pr-2">{n}</th>)}<th className="text-left">rule</th></tr></thead>
              <tbody>{c.coverage.rows.map(r => (
                <tr key={r.realm + r.domain}><td className="pr-2">{r.realm}</td><td className="pr-2">{r.domain}</td>
                  {(c.coverage.namespaces || []).map(n => <td key={n} className="pr-2">{r.cells[n]}</td>)}
                  <td title={r.rule_text}>{r.rule}</td></tr>))}</tbody>
            </table>
          </div>
        ) : null}
        <p className="text-xs text-ink-muted">{c.coverage.basis}</p>
      </section>
    </div>
  );
}

function McpTab() {
  const { data: p, err } = useRead<Panel>('/api/v1/interop/centre/mcp');
  if (err) return <p data-testid="centre-mcp-unread" className="text-xs text-ink-muted">{err}</p>;
  if (!p) return <p className="text-xs text-ink-muted">Reading the MCP governance panel.</p>;
  if (p.held) return <p data-testid="centre-mcp-held" className="text-xs text-ink-muted">{p.said}</p>;
  return (
    <div data-testid="centre-mcp" className="space-y-3 text-xs text-ink-secondary">
      <HoldMark id="H68" />
      <section><h4 className="font-semibold text-ink-muted">Servers</h4>
        <ul>{(p.rows || []).map(r => <li key={r.id}>{r.id}: {r.lifecycle}, {r.tools} tool(s), {r.admitted}</li>)}</ul></section>
      <section><h4 className="font-semibold text-ink-muted">Grants</h4>
        <ul>{(p.grants || []).map(g => <li key={g.id}>{g.id}: {g.scope}, until {g.expires_at}, {g.state}</li>)}
          {(p.grants || []).length === 0 && <li>None.</li>}</ul></section>
      <section><h4 className="font-semibold text-ink-muted">Agreements</h4>
        <ul>{(p.agreements || []).map(a => <li key={a.id}>{a.id}: {a.provider} to {a.consumer} ({a.tools.join(', ')}), {a.state}</li>)}
          {(p.agreements || []).length === 0 && <li>None.</li>}</ul></section>
    </div>
  );
}

function CapabilityTab() {
  const { data: l, err } = useRead<Lifecycle>('/api/v1/resources/cell/lifecycle');
  if (err) return <p data-testid="centre-capability-unread" className="text-xs text-ink-muted">{err}</p>;
  if (!l) return <p className="text-xs text-ink-muted">Reading the capability register.</p>;
  const by: Record<string, number> = {};
  for (const r of l.leads) by[r.state] = (by[r.state] || 0) + 1;
  return (
    <div data-testid="centre-capability" className="space-y-3 text-xs text-ink-secondary">
      <ul data-testid="centre-capability-counts">{l.states.map(s => <li key={s}>{s}: {by[s] || 0}</li>)}</ul>
      <ul>{l.leads.map(r => <li key={r.lead_id}>{r.lead_id} ({r.kind}): {r.state} <span className="text-ink-muted">({r.basis})</span></li>)}</ul>
      <p className="text-ink-muted">{l.basis}</p>
    </div>
  );
}

export const Centre: React.FC = () => {
  const [sp, setSp] = useSearchParams();
  const asked = sp.get('tab');
  const tab: TabId = (TABS.find(t => t.id === asked)?.id) || 'migration';
  return (
    <div className="p-6 space-y-4">
      <h1 className="text-lg font-semibold text-ink">Centre</h1>
      <p className="text-xs text-ink-muted">Read-only: every state is computed with its basis; nothing here decides, approves or sends.</p>
      <div role="tablist" className="flex flex-wrap gap-2">
        {TABS.map(t => (
          <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} data-testid={`centre-tab-${t.id}`}
            className={`rounded px-2 py-1 text-xs border border-subtle ${tab === t.id ? 'bg-surface-raised text-ink' : 'text-ink-secondary'}`}
            onClick={() => setSp({ tab: t.id })}>{t.label}</button>
        ))}
      </div>
      <Card className="p-5">
        {tab === 'migration' && <MigrationTab />}
        {tab === 'collaboration' && <CollaborationTab />}
        {tab === 'mcp' && <McpTab />}
        {tab === 'capability' && <CapabilityTab />}
      </Card>
    </div>
  );
};

export default Centre;
