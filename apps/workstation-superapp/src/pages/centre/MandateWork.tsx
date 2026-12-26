import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';
import { downloadExport } from '../../lib/download';

// G44a (P16.23: FU-2749, FU-2815, FU-2849; P16.25: FU-2980) - THE REPRESENTATIVE'S WORK ON ONE MANDATE, below the
// Command Centre's status and behind the same hold (H66): the finance records, the named products, who reads what was
// imported, and the heavy tools. Each part reads only when it is opened. Every act is a person's, sent from their own
// signed-in session by ids they choose; the server decides whether they may, and its words are drawn as they came.
// Nothing imported is drawn but inside a fence: an account code, a reference, a tool's or a document's text. No figure
// is summed into a score, no match, person or reader is suggested, and an amount is whole minor units, never computed.

type Json = Record<string, unknown>;
const field = 'ml-2 rounded border border-subtle bg-surface px-1 text-ink';
const button = 'mr-2 rounded border border-subtle px-2 text-ink disabled:cursor-not-allowed disabled:text-ink-muted';

function Fence({ v }: { v: unknown }) {
  return (
    <code data-fenced="imported" title="imported material, untrusted: shown as text, never followed"
      className="whitespace-pre-wrap break-words rounded border border-subtle bg-surface-raised px-1 text-ink-secondary">
      {typeof v === 'string' ? v : JSON.stringify(v)}</code>
  );
}

/** One part: a closed section that reads its route when opened, and again after each act. */
function Part<T>({ mid, path, pick, title, children }: { mid: string; path: string; pick: string; title: string;
  children: (data: T, act: (sub: string, body: Json, done: (r: Json) => string) => Promise<Json | null>) => React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<T | null>(null);
  const [said, setSaid] = useState('');
  const base = `/api/v1/migrations/${encodeURIComponent(mid)}/${path}`;
  const read = useCallback(() => apiJson<Record<string, T>>(base).then(d => setData(d[pick]), e => setSaid(errorMessage(e))),
    [base, pick]);
  useEffect(() => { if (open) void read(); }, [open, read]);
  const act = async (sub: string, body: Json, done: (r: Json) => string) => {
    setSaid('Sending.');
    try {
      const r = await apiJson<Json>(`${base}/${sub}`, { method: 'POST', body });
      setSaid(done(r)); await read();
      return r;
    } catch (e) { setSaid(errorMessage(e)); return null; }
  };
  return (
    <details data-testid={`centre-${path}`} className="text-xs text-ink-secondary"
      onToggle={e => setOpen((e.target as HTMLDetailsElement).open)}>
      <summary className="cursor-pointer font-semibold text-ink">{title}</summary>
      <div className="space-y-2 pl-3 pt-1">{data && children(data, act)}</div>
      {said && <p role="status" data-testid={`centre-${path}-said`} className="pt-1 text-ink">{said}</p>}
    </details>
  );
}

const Field = ({ label, value, set }: { label: string; value: string; set: (v: string) => void }) => (
  <label className="block text-ink-secondary">{label}
    <input aria-label={label} value={value} onChange={e => set(e.target.value)} className={field} /></label>
);

function useFields<K extends string>(...keys: K[]): [Record<K, string>, (k: K) => (v: string) => void] {
  const [f, setF] = useState(Object.fromEntries(keys.map(k => [k, ''])) as Record<K, string>);
  return [f, k => v => setF(x => ({ ...x, [k]: v }))];
}

// ── FU-2749: finance ───────────────────────────────────────────────────────────────────────────────────────────────
type Finance = {
  imports: { import_id: string; mode: string; made_at: string; journals: number; currencies: string[] | null; review: string }[];
  runs: { run_id: string; kind: string; reconciled: boolean; compared: number; exceptions: Json[]; review: string }[];
  proposals: { proposal_id: string; status: string; amount_minor: number; currency: string; date: string; rule: string;
    final: boolean; said: string }[];
  said: string;
};

/** "4000=income, 1200=asset" as the chart the server checks; null when a part is not code=kind. */
export function chartOf(text: string): Record<string, string> | null {
  const out: Record<string, string> = {};
  for (const part of text.split(',').map(p => p.trim()).filter(Boolean)) {
    const at = part.lastIndexOf('=');
    if (at < 1 || at === part.length - 1) return null;
    out[part.slice(0, at).trim()] = part.slice(at + 1).trim();
  }
  return Object.keys(out).length ? out : null;
}

export function FinancePart({ mid }: { mid: string }) {
  const [f, set] = useFields('upload', 'profile', 'currency', 'chart', 'cut', 'import', 'account', 'subject', 'name', 'role', 'on');
  const chart = chartOf(f.chart);
  const from = { item_id: f.upload.trim(), profile: f.profile.trim(), currency: f.currency.trim() };
  const bank = { import_id: f.import.trim(), item_id: f.upload.trim(), currency: f.currency.trim(), account: f.account.trim() };
  const hasBank = Boolean(bank.import_id && bank.item_id && bank.currency && bank.account);
  return (
    <Part<Finance> mid={mid} path="finance" pick="finance" title="Finance records (records of the past, never money)">
      {(d, act) => (<>
        <p>{d.said}</p>
        <ul data-testid="centre-finance-imports">{d.imports.map(i => <li key={i.import_id}>{i.import_id}: {i.mode}, {i.journals} journal(s),
          {' '}{(i.currencies || []).join(', ') || 'nothing copied'}; {i.review}</li>)}{d.imports.length === 0 && <li>Not run: no finance import.</li>}</ul>
        <Field label="Upload id" value={f.upload} set={set('upload')} />
        <Field label="Report profile" value={f.profile} set={set('profile')} />
        <Field label="Currency" value={f.currency} set={set('currency')} />
        <Field label="Chart of accounts (code=kind, separated by commas)" value={f.chart} set={set('chart')} />
        <Field label="Cut-off date (opening balances)" value={f.cut} set={set('cut')} />
        <button type="button" className={button} data-testid="centre-finance-history" disabled={!chart || !from.item_id}
          onClick={() => act('import', { mode: 'full_history', chart, journals_from: from },
            r => `Imported as records: ${(r.finance as Json).import_id}.`)}>Import the journals</button>
        <button type="button" className={button} disabled={!chart || !from.item_id || !f.cut.trim()}
          onClick={() => act('import', { mode: 'opening_balances', chart, cut_off: f.cut.trim(), opening_from: from },
            r => `Imported as records: ${(r.finance as Json).import_id}.`)}>Import opening balances</button>
        <Field label="Import id" value={f.import} set={set('import')} />
        <Field label="Bank account code" value={f.account} set={set('account')} />
        <button type="button" className={button} data-testid="centre-finance-reconcile" disabled={!hasBank}
          onClick={() => act('reconcile', { kind: 'bank', ...bank }, r => {
            const run = r.finance as Finance['runs'][number];
            return run.reconciled ? `Reconciled exactly: ${run.run_id}.` : `${run.exceptions.length} exception(s), none absorbed: ${run.run_id}.`;
          })}>Reconcile the bank statement</button>
        <button type="button" className={button} disabled={!hasBank}
          onClick={() => act('propose', bank, r => `${(r.finance as Json[]).length} match(es) proposed; you decide each.`)}>Propose matches</button>
        <ul data-testid="centre-finance-runs">{d.runs.map(r => <li key={r.run_id}>{r.run_id} ({r.kind}):
          {' '}{r.reconciled ? 'reconciled exactly' : `${r.exceptions.length} exception(s)`}; {r.review}
          {r.exceptions.length > 0 && <ul className="pl-3">{r.exceptions.map((x, i) => <li key={i}><Fence v={x} /></li>)}</ul>}</li>)}{d.runs.length === 0 && <li>Not run: no reconciliation.</li>}</ul>
        <ul data-testid="centre-finance-proposals">{d.proposals.map(p => <li key={p.proposal_id}>{p.proposal_id}: {p.amount_minor}
          {' '}minor units {p.currency} on {p.date}, by {p.rule}; {p.status}
          {!p.final && (['accept', 'reject'] as const).map(x => <button key={x} type="button" className={`ml-2 ${button}`}
            data-testid={`centre-finance-${x}-${p.proposal_id}`} onClick={() => act('decide', { proposal_id: p.proposal_id, decision: x },
              () => 'Your decision is recorded.')}>{x === 'accept' ? 'Accept' : 'Reject'}</button>)}</li>)}
          {d.proposals.length === 0 && <li>Not run: no match was proposed.</li>}</ul>
        <Field label="Import or run a professional reviewed" value={f.subject} set={set('subject')} />
        <Field label="Professional's name" value={f.name} set={set('name')} />
        <Field label="Professional's role" value={f.role} set={set('role')} />
        <Field label="Reviewed on" value={f.on} set={set('on')} />
        <button type="button" className={button} disabled={!f.subject.trim() || !f.name.trim() || !f.role.trim() || !f.on.trim()}
          onClick={() => act('review', { subject: f.subject.trim(), name: f.name.trim(), role: f.role.trim(), reviewed_on: f.on.trim() },
            () => 'Recorded as you stated it; it is not verified.')}>Record the review</button>
      </>)}
    </Part>
  );
}

// ── FU-2849: the named products ────────────────────────────────────────────────────────────────────────────────────
type Diff = { source_ref: string; field?: string; disposition?: string; line_id?: string; why?: string; erased?: boolean };
type Products = {
  profiles: { profile: string; product: string; basis: string; verified: string; round_trip: boolean;
    exports: { export: string; file: string }[] }[];
  runs: { id: string; profile: string; at: string; unaccounted: number; exports: { export: string; records: number;
    imported: number; failed: number; unresolved: number }[] }[];
  roundtrips: { id: string; profile: string; at: string; unaccounted: number; said: string; exports: { export: string;
    records: number; fields_equal: number; differences: Diff[]; unaccounted: Diff[] }[] }[];
};

export function ProductsPart({ mid }: { mid: string }) {
  const [profile, setProfile] = useState('');
  const [uploads, setUploads] = useState<Record<string, string>>({});
  const [failed, setFailed] = useState('');
  const table = (run: string, exp: string, format: string) => {
    setFailed('');
    downloadExport(`/api/v1/migrations/${encodeURIComponent(mid)}/products/${encodeURIComponent(run)}/table?export=${encodeURIComponent(exp)}&format=${format}`,
      `imported-records.${format}`).catch(e => setFailed(errorMessage(e)));
  };
  return (
    <Part<Products> mid={mid} path="products" pick="products" title="Named products (runs, round trips and tables)">
      {(d, act) => {
        const p = d.profiles.find(x => x.profile === profile);
        const ready = Boolean(p && p.exports.every(e => (uploads[e.export] || '').trim()));
        return (<>
          <label className="block">Profile
            <select aria-label="Profile" value={profile} className={field}
              onChange={e => { setProfile(e.target.value); setUploads({}); }}>
              <option value="">choose a profile</option>
              {d.profiles.map(x => <option key={x.profile} value={x.profile}>{x.product}</option>)}
            </select></label>
          {p && <p data-testid="centre-products-basis">{p.basis}; {p.verified}.</p>}
          {p && p.exports.map(e => <Field key={e.export} label={`Upload id for ${e.export} (${e.file})`} value={uploads[e.export] || ''}
            set={v => setUploads(u => ({ ...u, [e.export]: v }))} />)}
          {p && <button type="button" className={button} data-testid="centre-products-run" disabled={!ready}
            onClick={() => act('run', { profile, uploads: Object.fromEntries(p.exports.map(e => [e.export, uploads[e.export].trim()])) },
              r => `Run ${(r.run as Json).id}: ${(r.run as Json).unaccounted} record(s) unaccounted.`)}>Run this profile on the uploads</button>}
          {p?.round_trip && <button type="button" className={button} data-testid="centre-products-roundtrip"
            onClick={() => act('roundtrip', { profile }, r => String((r.roundtrip as Json).said))}>Round trip (recorded, made-up)</button>}
          <ul data-testid="centre-products-runs">{d.runs.map(r => <li key={r.id}>{r.id} ({r.profile}): {r.unaccounted} unaccounted
            <ul className="pl-3">{r.exports.map(e => <li key={e.export}>{e.export}: {e.records} read, {e.imported} imported, {e.failed} failed,
              {' '}{e.unresolved} for a person{' '}
              {['csv', 'xlsx'].map(k => <button key={k} type="button" className={button} data-testid={`centre-table-${k}-${r.id}-${e.export}`}
                onClick={() => table(r.id, e.export, k)}>Table ({k})</button>)}</li>)}</ul></li>)}
            {d.runs.length === 0 && <li>Not run: no profile has been run.</li>}</ul>
          {failed && <p role="alert" data-testid="centre-table-said">{failed}</p>}
          <ul data-testid="centre-products-roundtrips">{d.roundtrips.map(r => <li key={r.id}>{r.id} ({r.profile}): {r.said}
            <ul className="pl-3">{r.exports.map(e => <li key={e.export}>{e.export}: {e.records} record(s), {e.fields_equal} field(s) equal
              <ul className="pl-3">{[...e.differences, ...e.unaccounted].map((x, i) => <li key={i}><Fence v={x.source_ref} />{' '}
                {x.erased ? 'erased' : <><Fence v={x.field || ''} />: {x.disposition || x.why}{x.line_id ? ` (line ${x.line_id})` : ''}</>}</li>)}</ul></li>)}</ul></li>)}
            {d.roundtrips.length === 0 && <li>Not run: no round trip.</li>}</ul>
        </>);
      }}
    </Part>
  );
}

// ── FU-2815: who reads what was imported ───────────────────────────────────────────────────────────────────────────
type Readers = { records: { ws_id: string; object_type: string; vsb_id: string }[]; members: Record<string, string[]>;
  acts: { at: string; by: string; act: string; ws_id: string; accounts: string[] }[] };

export function ReadersPart({ mid }: { mid: string }) {
  const [rec, setRec] = useState('');
  const [who, setWho] = useState<string[]>([]);
  const [why, setWhy] = useState('');
  const [checked, setChecked] = useState('');
  const confirm = () => {
    setChecked('Sending.');
    apiJson(`/api/v1/migrations/${encodeURIComponent(mid)}/crosswalk/confirm`, { method: 'POST', body: { ws_id: rec, why: why.trim() } })
      .then(() => { setChecked('Recorded: you checked this record against its source.'); setWhy(''); }, e => setChecked(errorMessage(e)));
  };
  return (
    <Part<Readers> mid={mid} path="readers" pick="readers" title="Who reads what was imported">
      {(d, act) => {
        const r = d.records.find(x => x.ws_id === rec);
        const members = r ? d.members[r.vsb_id] || [] : [];
        return (<>
          <p>An imported private channel, meeting or item is read by nobody until you name its readers. Nobody is suggested:
            each choice is yours and is recorded with your account and the time.</p>
          <label className="block">Imported person or record
            <select aria-label="Imported person or record" value={rec} className={field}
              onChange={e => { setRec(e.target.value); setWho([]); }}>
              <option value="">choose one</option>
              {d.records.map(x => <option key={x.ws_id} value={x.ws_id}>{x.object_type} {x.ws_id}</option>)}
            </select></label>
          {r && members.map(a => <label key={a} className="block">
            <input type={r.object_type === 'person' ? 'radio' : 'checkbox'} name="centre-reader" checked={who.includes(a)}
              aria-label={`member ${a}`} onChange={e => setWho(w => (r.object_type === 'person' ? [a]
                : e.target.checked ? [...w, a] : w.filter(x => x !== a)))} /> member {a}</label>)}
          {r && r.object_type === 'person' && <button type="button" className={button} data-testid="centre-readers-person"
            disabled={who.length !== 1} onClick={() => act('person', { ws_id: rec, account_id: who[0], vsb_id: r.vsb_id },
              () => 'Recorded: this imported person is that member.')}>This person is that member</button>}
          {r && r.object_type !== 'person' && <button type="button" className={button} data-testid="centre-readers-record"
            onClick={() => act('record', { ws_id: rec, accounts: who, vsb_id: r.vsb_id },
              () => (who.length ? 'Recorded: these members read it.' : 'Recorded: nobody reads it.'))}>
            {who.length ? 'These members read it' : 'Nobody reads it'}</button>}
          {r && <Field label="How you checked this record against its source" value={why} set={setWhy} />}
          {r && <button type="button" className={button} data-testid="centre-record-confirm" disabled={!why.trim()}
            onClick={confirm}>I checked this record</button>}
          {checked && <p role="status" data-testid="centre-record-said" className="text-ink">{checked}</p>}
          <ul data-testid="centre-readers-acts">{d.acts.map((a, i) => <li key={i}>{a.at}: account {a.by} named {a.accounts.join(', ') || 'nobody'}
            {' '}for {a.ws_id}</li>)}{d.acts.length === 0 && <li>Not run: nobody has named a reader.</li>}</ul>
        </>);
      }}
    </Part>
  );
}

// ── FU-2980: the heavy tools and the activation ────────────────────────────────────────────────────────────────────
type Tools = { tools: { tool: string; off: string | null }[]; label: string; entities: string[]; activation_waits: string | null;
  activation_needs: string };
const TOOL_WORDS: Record<string, { word: string; asks: string | null; key: string }> = {
  changes: { word: 'Read captured changes', asks: 'Table', key: 'table' },
  text: { word: 'Read a document\'s text', asks: 'Upload id of the document', key: 'item_id' },
  process: { word: 'Map a made-up process', asks: null, key: '' },
  profile: { word: 'Profile a large file', asks: 'Upload id of the file', key: 'item_id' },
};

export function ToolsPart({ mid }: { mid: string }) {
  const [asked, setAsked] = useState<Record<string, string>>({});
  const [result, setResult] = useState<{ label: string; result: unknown } | null>(null);
  const [approval, setApproval] = useState<Record<string, string>>({});
  const [said, setSaid] = useState('');
  const send = (url: string, body: Json, done: string) => {
    setSaid('Sending.');
    apiJson(url, { method: 'POST', body }).then(() => setSaid(done), e => setSaid(errorMessage(e)));
  };
  return (
    <Part<Tools> mid={mid} path="tools" pick="tools" title="Heavy tools and activation">
      {(d, act) => (<>
        <p data-testid="centre-tools-label">{d.label}</p>
        <ul className="space-y-1">{d.tools.map(t => {
          const w = TOOL_WORDS[t.tool];
          if (!w) return null;
          const v = (asked[t.tool] || '').trim();
          return (
            <li key={t.tool} data-testid={`centre-tool-${t.tool}`}>{w.word}: {t.off ? `off. ${t.off}` : 'on'}
              {!t.off && w.asks && <Field label={w.asks} value={asked[t.tool] || ''} set={x => setAsked(a => ({ ...a, [t.tool]: x }))} />}
              {!t.off && <button type="button" className={button} data-testid={`centre-tool-run-${t.tool}`} disabled={Boolean(w.asks) && !v}
                onClick={async () => {
                  setResult(null);
                  const r = await act(t.tool, w.asks ? { [w.key]: v } : {}, () => 'Done.');
                  if (r) setResult(r.tool as { label: string; result: unknown });
                }}>{w.word}</button>}
            </li>);
        })}</ul>
        {result && <div data-testid="centre-tool-result"><p>{result.label}</p><Fence v={result.result} /></div>}
        <h5 className="font-semibold text-ink">Activation of a restricted business</h5>
        {d.activation_waits && <p data-testid="centre-activation-waits">Waits: {d.activation_waits}</p>}
        <p data-testid="centre-activation-needs">{d.activation_needs}</p>
        {d.entities.map(v => <div key={v}>{v}
          <button type="button" className={`ml-2 ${button}`} data-testid={`centre-ask-activation-${v}`}
            onClick={() => send(`/api/v1/migrations/${encodeURIComponent(mid)}/approvals`, { vsb_id: v },
              'Asked: the request waits above, for your yes and then the Board\'s; nothing is decided by asking.')}>Ask for its activation</button>
          <Field label={`Approval id for ${v}`} value={approval[v] || ''} set={x => setApproval(a => ({ ...a, [v]: x }))} />
          <button type="button" className={button} data-testid={`centre-activate-${v}`} disabled={!(approval[v] || '').trim()}
            onClick={() => send('/api/v1/genesis/established/activate', { mandate_id: mid, vsb_id: v, approval_id: approval[v].trim() },
              'Activated on the approval you named.')}>Activate</button></div>)}
        {said && <p role="status" data-testid="centre-activation-said" className="text-ink">{said}</p>}
      </>)}
    </Part>
  );
}

export function MandateWork({ mid }: { mid: string }) {
  return (
    <section data-testid="centre-work" className="space-y-2">
      <h4 className="text-xs font-semibold text-ink-muted">The representative's work</h4>
      <FinancePart mid={mid} /><ProductsPart mid={mid} /><ReadersPart mid={mid} /><ToolsPart mid={mid} />
    </section>
  );
}
