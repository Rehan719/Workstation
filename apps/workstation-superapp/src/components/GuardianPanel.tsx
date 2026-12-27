// W1958 (P6.19; W1958 and W1959 as one round) - THE GUARDIAN'S PAGE, on the adult review account that is a made-up
// child's guardian (drawn by ReviewBand under the guardian's notices). For each child: the consent record (who, what
// for, when, how it was verified), what the guardian was told at sign-up of each AI feature (what it does, that it is
// AI-generated and not checked by a teacher or scholar, how it is calibrated, and whether it is coming), a switch for
// each feature and for keeping recordings, and withdrawal (the child's display name typed again). Below, the UK
// Children's Code's fifteen standards as headings, each with what is built and its test, and no claim that they are met.
// An answer not in this shape (no children list) draws nothing.
//
// G47 (W1920, P6.10 clause 2; FU-2838, P6.19 clause 1; hold H17) - THE GUARDIAN'S VIEW (GuardianInsights, one per
// child): the child's facts by day (the sittings and their minutes, the portions the guardian noted with the child),
// never a score, a rank or a comparison; the session limits (minutes a sitting, and a day if wanted); child mode's
// theme; a portion noted; and the child's sign-in, only through the guardian: a one-time code, or handing this
// device to the child (the child's sign-in replaces the guardian's on this device). Above, the in-app digest of the
// last seven days, never emailed or pushed. A refusal (the hold closed, another's child) draws its sentence only.
//
// W1953 (P6.16 clause 5; merged round G53) - THE ONE SWITCH for each AI feature says which feature and which child it
// turns off, and whether it is on (aria-pressed); the server turns it off at once (the child's next request asks it).
// What the guardian was told at sign-up now says, for recitation scoring, whether it can act on this machine yet (not
// installed, or no rule calibrated). The hand-over says first that the guardian signs in again to take the device back.
import React, { useCallback, useEffect, useState } from 'react';
import { HoldMark } from './HoldMark';   // G81 - this section names its hold
import { apiJson, errorMessage } from '../lib/api';
import { setRefreshToken, setToken } from '../lib/auth';

type Day = { day: string; sittings: number; minutes: number; portions: { surah: number; from_ayah: number; to_ayah: number }[] };
type Insights = {
  child: string; display_name: string; days: Day[]; theme: string; digest: string[]; not_a_score: string; sent: string;
  limits: { sitting_minutes: number; daily_minutes: number | null };
  choices: { sitting_minutes: number[]; daily_minutes: (number | null)[]; themes: string[] };
};
type Digest = { children: { child: string; display_name: string; lines: string[] }[]; not_a_score: string; sent: string };

function insightsOf(d: any): Insights | null {
  return d && Array.isArray(d.days) && d.limits && d.choices ? d : null;
}

export function GuardianDigest() {
  const [digest, setDigest] = useState<Digest | null>(null);
  useEffect(() => {
    apiJson<Digest>('/api/v1/child-mode/guardian/digest')
      .then(d => setDigest(d && Array.isArray(d.children) ? d : null)).catch(() => setDigest(null));
  }, []);
  if (!digest || digest.children.length === 0) return null;
  return (
    <section data-testid="guardian-digest" className="p-3 rounded-lg border border-subtle space-y-1">
      <p className="font-bold">The last seven days, as facts</p>
      {digest.children.map(c => c.lines.map((l, i) => <p key={`${c.child}-${i}`} data-testid="guardian-digest-line">{l}</p>))}
      <p className="text-ink-muted">{digest.not_a_score} {digest.sent}</p>
    </section>
  );
}

export function GuardianInsights({ child }: { child: string }) {
  const [v, setV] = useState<Insights | null>(null);
  const [said, setSaid] = useState('');
  const [code, setCode] = useState('');
  const [portion, setPortion] = useState({ surah: '', from_ayah: '', to_ayah: '' });
  const base = `/api/v1/child-mode/guardian/${encodeURIComponent(child)}`;
  const load = useCallback(async () => {
    try { setV(insightsOf(await apiJson(`${base}/view`))); } catch (e) { setV(null); setSaid(errorMessage(e)); }
  }, [base]);
  useEffect(() => { void load(); }, [load]);
  const post = async (path: string, body?: unknown) => {
    try { const r = await apiJson(`${base}/${path}`, { method: 'POST', body }); setSaid(''); const got = insightsOf(r); if (got) setV(got); return r; }
    catch (e) { setSaid(errorMessage(e)); return null; }
  };
  const issue = async () => { const r: any = await post('code'); if (r && r.code) { setCode(r.code); setSaid(r.said); } };
  const handOver = async () => {
    const r: any = await post('hand-over');
    if (r && r.access_token) { setToken(r.access_token); setRefreshToken(r.refresh_token); }
  };
  if (!v) return said ? <p role="alert" data-testid="guardian-insights-said">{said}</p> : null;
  const n = (x: string) => Number.parseInt(x, 10);
  return (
    <div data-testid="guardian-insights" className="space-y-2 pt-2 border-t border-subtle">
      <p className="font-semibold">What {v.display_name} did, day by day</p>
      <table data-testid="guardian-days" className="text-xs w-full">
        <thead><tr><th className="text-left">Day</th><th className="text-left">Sittings</th><th className="text-left">Minutes</th><th className="text-left">Portions you noted</th></tr></thead>
        <tbody>
          {v.days.map(d => (
            <tr key={d.day}><td>{d.day}</td><td>{d.sittings}</td><td>{d.minutes}</td>
              <td>{d.portions.map(p => `surah ${p.surah}, ${p.from_ayah}-${p.to_ayah}`).join('; ')}</td></tr>
          ))}
        </tbody>
      </table>
      <p className="text-ink-muted" data-testid="guardian-not-a-score">{v.not_a_score} {v.sent}</p>
      <div className="flex flex-wrap gap-2 items-center">
        <label className="text-xs">Minutes a sitting
          <select data-testid="guardian-sitting" value={v.limits.sitting_minutes} className="ml-1 bg-surface border border-subtle rounded text-ink-secondary"
            onChange={e => { void post('limits', { sitting_minutes: n(e.target.value), daily_minutes: v.limits.daily_minutes }); }}>
            {v.choices.sitting_minutes.map(m => <option key={m} value={m}>{m}</option>)}
          </select></label>
        <label className="text-xs">Minutes a day
          <select data-testid="guardian-daily" value={v.limits.daily_minutes ?? ''} className="ml-1 bg-surface border border-subtle rounded text-ink-secondary"
            onChange={e => { void post('limits', { sitting_minutes: v.limits.sitting_minutes, daily_minutes: e.target.value ? n(e.target.value) : null }); }}>
            {v.choices.daily_minutes.map(m => <option key={String(m)} value={m ?? ''}>{m ?? 'no daily limit'}</option>)}
          </select></label>
        <label className="text-xs">Theme
          <select data-testid="guardian-theme" value={v.theme} className="ml-1 bg-surface border border-subtle rounded text-ink-secondary"
            onChange={e => { void post('theme', { theme: e.target.value }); }}>
            {v.choices.themes.map(t => <option key={t} value={t}>{t}</option>)}
          </select></label>
      </div>
      <div className="flex flex-wrap gap-2 items-center">
        {(['surah', 'from_ayah', 'to_ayah'] as const).map(k => (
          <input key={k} data-testid={`guardian-portion-${k}`} aria-label={k.replace('_', ' ')} inputMode="numeric" value={portion[k]}
            onChange={e => setPortion(p => ({ ...p, [k]: e.target.value }))} className="w-20 px-2 py-1 rounded bg-surface border border-subtle text-ink-secondary" />
        ))}
        <button type="button" data-testid="guardian-portion-note" className="px-2 py-1 rounded bg-surface-raised text-info"
          onClick={() => { void post('portions', { surah: n(portion.surah), from_ayah: n(portion.from_ayah), to_ayah: n(portion.to_ayah) }); }}>
          Note a portion practised today</button>
      </div>
      <div className="flex flex-wrap gap-2 items-center">
        <button type="button" data-testid="guardian-code" onClick={() => { void issue(); }} className="px-2 py-1 rounded bg-surface-raised text-info">Give a one-time code</button>
        <p data-testid="guardian-hand-over-said" className="w-full text-xs text-ink-muted">Handing this device to {v.display_name} signs you out on it: {v.display_name} is signed in instead, and you sign in again with your own password to take the device back.</p>
        <button type="button" data-testid="guardian-hand-over" onClick={() => { void handOver(); }} className="px-2 py-1 rounded bg-surface-raised text-info">Hand this device to {v.display_name}</button>
        {code && <span data-testid="guardian-code-shown" className="font-mono text-base">{code}</span>}
      </div>
      {said && <p role="status" data-testid="guardian-insights-said">{said}</p>}
    </div>
  );
}

type Notice = { feature: string; name: string; does: string; ai?: string; calibrated?: string; now?: string; switch: string; on: boolean };
type Child = {
  child: string; display_name: string; age_band: string; who: string; when: string; how_verified: string;
  what_for: string[]; notice: Notice[]; withdrawn_at?: string | null;
};
type Heading = { n: number; heading: string; built: string; test: string };
type Page = { children: Child[]; headings: Heading[]; no_ranking: string; privacy: string; from_a_child?: string };

function pageOf(d: any): Page | null {
  return d && Array.isArray(d.children) && Array.isArray(d.headings) ? d : null;
}

export function GuardianPanel() {
  const [page, setPage] = useState<Page | null>(null);
  const [said, setSaid] = useState('');
  const [typed, setTyped] = useState<Record<string, string>>({});
  const load = useCallback(async () => {
    try { setPage(pageOf(await apiJson('/api/v1/child-mode/guardian'))); } catch { setPage(null); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  if (!page || page.children.length === 0) return null;
  const act = async (url: string, body: unknown) => {
    try { await apiJson(url, { method: 'POST', body }); setSaid(''); await load(); } catch (e) { setSaid(errorMessage(e)); }
  };
  return (
    <div data-testid="guardian-panel" className="mt-3 space-y-4 text-ink-secondary">
      <HoldMark id="H17" />
      <GuardianDigest />
      {page.children.map(c => (
        <section key={c.child} data-testid="guardian-child" className="p-3 rounded-lg border border-subtle space-y-2">
          <p className="font-bold">{c.display_name} (a made-up child, age band {c.age_band})</p>
          <p data-testid="guardian-consent">Consent recorded by {c.who} on {String(c.when).slice(0, 10)}; verified by {c.how_verified}. For: {c.what_for.join('; ')}.</p>
          {c.notice.map(n => (
            <div key={n.feature} data-testid="guardian-feature" className="pl-2 border-l border-warn/40">
              <p className="font-semibold">{n.name}: {n.on ? 'on' : 'off'} for this child</p>
              <p>{n.does}</p>
              {n.ai && <p data-testid="guardian-feature-ai">{n.ai}</p>}
              {n.calibrated && <p>{n.calibrated}</p>}
              {n.now && n.now !== 'built' && <p data-testid="guardian-feature-coming">{n.now}</p>}
              <p className="text-ink-muted">{n.switch}</p>
              <button type="button" data-testid="guardian-switch" aria-pressed={n.on}
                aria-label={`${n.name} for ${c.display_name}: ${n.on ? 'on; press to switch off' : 'off; press to switch on'}`}
                onClick={() => { void act(n.feature === 'keep_recordings'
                  ? `/api/v1/child-mode/guardian/${encodeURIComponent(c.child)}/keep-recordings`
                  : `/api/v1/child-mode/guardian/${encodeURIComponent(c.child)}/feature/${n.feature}`, { on: !n.on }); }}
                className="mt-1 px-2 py-1 rounded bg-surface-raised text-info">{n.on ? 'Switch off' : 'Switch on'}</button>
            </div>
          ))}
          <GuardianInsights child={c.child} />
          <div className="flex gap-2 items-center">
            <input data-testid="guardian-withdraw-name" value={typed[c.child] || ''} aria-label="Type the child's display name to withdraw consent"
              onChange={e => setTyped(m => ({ ...m, [c.child]: e.target.value }))} className="px-2 py-1 rounded text-slate-900" />
            <button type="button" data-testid="guardian-withdraw"
              onClick={() => { void act(`/api/v1/child-mode/guardian/${encodeURIComponent(c.child)}/withdraw`, { display_name: typed[c.child] || '' }); }}
              className="px-2 py-1 rounded bg-red-900 text-ink">Withdraw consent and erase</button>
          </div>
        </section>
      ))}
      {said && <p role="alert" data-testid="guardian-said">{said}</p>}
      {page.from_a_child && <p data-testid="guardian-from-a-child">{page.from_a_child}</p>}
      <p>{page.no_ranking} {page.privacy}</p>
      <table data-testid="childrens-code-headings" className="text-xs w-full">
        <thead><tr><th className="text-left">The Children's Code: the fifteen standards, as headings</th><th className="text-left">What is built</th><th className="text-left">Test</th></tr></thead>
        <tbody>
          {page.headings.map(h => (
            <tr key={h.n}><td>{h.n}. {h.heading}</td><td>{h.built}</td><td>{h.test}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default GuardianPanel;
