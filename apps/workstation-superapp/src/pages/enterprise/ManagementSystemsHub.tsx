import { SendOutside } from '../../components/SendOutside';   // FU-3771 - the person's own tick, for this one request
import React, { useState, useEffect } from 'react';
import axios from 'axios';
//  W1028 - a failed generation is said through errorMessage: axiosDetail's fallback said a refusal that gave no
//  reason as an unreachable server
import { provenanceBadge, provenanceLine, errorMessage } from '../../lib/api';
import { ReadFailures, useReadFailures } from '../../components/ReadFailures';   // W931
import { useTab } from '../../lib/useTab';   // W1031 - the tab is in the address
import { RichText } from '../../components/RichText';   // W2701 - a floor or model answer is drawn clean, never raw markdown or the floor's own notes
import { motion, AnimatePresence } from 'framer-motion';
import {
  Shield, BarChart3, FileText, Leaf, Calendar, AlertTriangle,
  Loader2, CheckCircle2, ChevronDown, ChevronUp, Plus, Download,
  type LucideIcon
} from 'lucide-react';

// ── Types ────────────────────────────────────────────────────────────────────

interface Standard { id: string; name: string; type: string; description: string }

type Tab = 'qms' | 'bms' | 'dcs' | 'ems' | 'audit' | 'risk';

const TABS: { id: Tab; label: string; icon: LucideIcon; color: string; endpoint: string }[] = [
  { id: 'qms',   label: 'QMS (ISO 9001)',   icon: Shield,        color: 'text-info',   endpoint: '/api/v1/mgmt/qms/generate'    },
  { id: 'bms',   label: 'BMS / OKRs',       icon: BarChart3,     color: 'text-ok',  endpoint: '/api/v1/mgmt/bms/generate'    },
  { id: 'dcs',   label: 'Document Control',  icon: FileText,      color: 'text-purple-400', endpoint: '/api/v1/mgmt/dcs/generate'    },
  { id: 'ems',   label: 'EMS (ISO 14001)',   icon: Leaf,          color: 'text-ok',endpoint: '/api/v1/mgmt/ems/generate'    },
  { id: 'audit', label: 'Audit Schedule',    icon: Calendar,      color: 'text-warn', endpoint: '/api/v1/mgmt/audit/schedule'  },
  { id: 'risk',  label: 'Risk Register',     icon: AlertTriangle, color: 'text-danger',    endpoint: '/api/v1/mgmt/risk-register'   },
];

// ── Shared form field component ───────────────────────────────────────────────

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-xs text-ink font-mono uppercase tracking-wider">{label}</label>
      {children}
    </div>
  );
}

function Input({ value, onChange, placeholder }: { value: string; onChange: (v: string) => void; placeholder?: string }) {
  return (
    <input
      value={value} onChange={e => onChange(e.target.value)}
      placeholder={placeholder}
      className="bg-white/5 border border-white/15 rounded-lg px-3 py-2 text-sm text-ink placeholder-white/30 focus:outline-none focus:border-white/30"
    />
  );
}

function Select({ value, onChange, options }: { value: string; onChange: (v: string) => void; options: {value:string;label:string}[] }) {
  return (
    <select
      value={value} onChange={e => onChange(e.target.value)}
      className="bg-white/5 border border-white/15 rounded-lg px-3 py-2 text-sm text-ink focus:outline-none focus:border-white/30"
    >
      {options.map(o => <option key={o.value} value={o.value} className="bg-surface">{o.label}</option>)}
    </select>
  );
}

// ── Result display ────────────────────────────────────────────────────────────

function ResultPanel({ result, prov, expanded, onToggle }: { result: string; prov?: any; expanded: boolean; onToggle: () => void }) {
  const download = () => {
    // W490 (sweep S2.13, C7) — the floor_note shown on screen ('not model analysis. Review every
    // clause before use.') was dropped from the downloaded file, so the copy a reader keeps — and
    // may act on as a management system — said nothing about what composed it.
    const blob = new Blob([
      provenanceLine(prov?.served_by, prov?.is_external)
      + (prov?.floor_note ? `> ${prov.floor_note}\n\n` : '')
      + result,
    ], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'management_framework.txt';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="bg-white/3 border border-subtle rounded-xl overflow-hidden">
      <div className="flex items-center justify-between px-4 py-3 cursor-pointer hover:bg-white/5" onClick={onToggle}>
        {/* W475 (ledger v4 R1.2) — the header says what served the text: the floor's frame is never a green 'generated' */}
        <div className="flex items-center gap-2 text-sm font-semibold flex-wrap">
          {prov ? (() => { const b = provenanceBadge(prov.served_by, prov.is_external); return (
            <>
              <CheckCircle2 size={15} className="text-ink" />
              <span className="text-ink">Framework text</span>
              <span className={`text-xs font-black uppercase px-2 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>
            </>
          ); })() : <span className="text-ink">Result</span>}
        </div>
        <div className="flex items-center gap-2">
          <button onClick={e => { e.stopPropagation(); download(); }} className="p-1.5 rounded hover:bg-white/10 text-ink hover:text-ink">
            <Download size={13} />
          </button>
          {expanded ? <ChevronUp size={15} className="text-ink" /> : <ChevronDown size={15} className="text-ink" />}
        </div>
      </div>
      <AnimatePresence>
        {expanded && (
          <motion.div
            initial={{ height: 0 }} animate={{ height: 'auto' }} exit={{ height: 0 }}
            className="overflow-hidden"
          >
            <div className="px-4 pb-4 max-h-96 overflow-y-auto">
              {prov?.floor_note && <p className="text-xs text-warn font-semibold mb-2">{prov.floor_note}</p>}
              <div className="text-xs text-ink leading-relaxed space-y-1" data-answer><RichText text={result} /></div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// ── Tab panels ────────────────────────────────────────────────────────────────

const DOMAIN_OPTIONS = [
  { value: 'general', label: 'General' },
  { value: 'technology', label: 'Technology' },
  { value: 'healthcare', label: 'Healthcare' },
  { value: 'finance', label: 'Finance' },
  { value: 'education', label: 'Education' },
  { value: 'legal', label: 'Legal' },
  { value: 'manufacturing', label: 'Manufacturing' },
];

function QMSPanel({ onResult, onFailed }: { onResult: (r: string, prov?: any) => void; onFailed: (why: string) => void }) {
  const [org, setOrg] = useState('');
  const [domain, setDomain] = useState('general');
  const [size, setSize] = useState('small');
  const [loading, setLoading] = useState(false);

  const generate = async () => {
    if (!org.trim()) return;
    setLoading(true);
    try {
      const res = await axios.post('/api/v1/mgmt/qms/generate', { organisation_name: org, domain, size });
      onResult(res.data.framework, res.data.ai_provenance);
    } catch (e: any) {
      // Ledger cluster 2 — a failed generation must be visible, never a silent spinner-stop
      onFailed(`Nothing was generated: ${errorMessage(e)}`);
    } finally { setLoading(false); }
  };

  return (
    <div className="space-y-4">
      <p className="text-sm text-ink">Draft a Quality Management System outline (headings in the manner of ISO 9001; no edition is held or claimed): policy and objective headings, process-map and audit-programme outlines, and a certification checklist to work through. A draft frame to complete and review — not a certifiable document.</p>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <Field label="Organisation Name"><Input value={org} onChange={setOrg} placeholder="Acme Ltd" /></Field>
        <Field label="Domain"><Select value={domain} onChange={setDomain} options={DOMAIN_OPTIONS} /></Field>
        <Field label="Size"><Select value={size} onChange={setSize} options={[{value:'micro',label:'Micro'},{value:'small',label:'Small'},{value:'medium',label:'Medium'},{value:'large',label:'Large'}]} /></Field>
      </div>
      <SendOutside doors={['/api/v1/mgmt/qms/generate']} />
      <button onClick={generate} disabled={loading || !org.trim()} className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-blue-600/30 hover:bg-blue-600/50 text-info border border-info/30 font-semibold text-sm disabled:opacity-50">
        {loading ? <Loader2 size={15} className="animate-spin" /> : <Plus size={15} />}
        Generate QMS Framework
      </button>
    </div>
  );
}

function BMSPanel({ onResult, onFailed }: { onResult: (r: string, prov?: any) => void; onFailed: (why: string) => void }) {
  const [org, setOrg] = useState('');
  const [mission, setMission] = useState('');
  const [domain, setDomain] = useState('general');
  const [horizon, setHorizon] = useState('annual');
  const [loading, setLoading] = useState(false);

  const generate = async () => {
    if (!org.trim() || !mission.trim()) return;
    setLoading(true);
    try {
      const res = await axios.post('/api/v1/mgmt/bms/generate', { organisation_name: org, mission, domain, planning_horizon: horizon });
      onResult(res.data.framework, res.data.ai_provenance);
    } catch (e: any) {
      // Ledger cluster 2 — a failed generation must be visible, never a silent spinner-stop
      onFailed(`Nothing was generated: ${errorMessage(e)}`);
    } finally { setLoading(false); }
  };

  return (
    <div className="space-y-4">
      <p className="text-sm text-ink">Draft a Balanced Scorecard and OKR frame: strategic-map headings, a review cadence and a decision-rights matrix to fill in. A draft frame to complete and review — not a certifiable document.</p>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <Field label="Organisation Name"><Input value={org} onChange={setOrg} placeholder="Acme Ltd" /></Field>
        <Field label="Mission Statement"><Input value={mission} onChange={setMission} placeholder="To transform X by Y..." /></Field>
        <Field label="Domain"><Select value={domain} onChange={setDomain} options={DOMAIN_OPTIONS} /></Field>
        <Field label="Planning Horizon"><Select value={horizon} onChange={setHorizon} options={[{value:'quarterly',label:'Quarterly'},{value:'annual',label:'Annual'},{value:'3-year',label:'3 Year'}]} /></Field>
      </div>
      <SendOutside doors={['/api/v1/mgmt/bms/generate']} />
      <button onClick={generate} disabled={loading || !org.trim() || !mission.trim()} className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-green-600/30 hover:bg-green-600/50 text-ok border border-ok/30 font-semibold text-sm disabled:opacity-50">
        {loading ? <Loader2 size={15} className="animate-spin" /> : <Plus size={15} />}
        Generate BMS / OKRs
      </button>
    </div>
  );
}

function DCSPanel({ onResult, onFailed }: { onResult: (r: string, prov?: any) => void; onFailed: (why: string) => void }) {
  const [org, setOrg] = useState('');
  const [domain, setDomain] = useState('general');
  const [loading, setLoading] = useState(false);

  const generate = async () => {
    if (!org.trim()) return;
    setLoading(true);
    try {
      const res = await axios.post('/api/v1/mgmt/dcs/generate', { organisation_name: org, domain });
      onResult(res.data.framework, res.data.ai_provenance);
    } catch (e: any) {
      // Ledger cluster 2 — a failed generation must be visible, never a silent spinner-stop
      onFailed(`Nothing was generated: ${errorMessage(e)}`);
    } finally { setLoading(false); }
  };

  return (
    <div className="space-y-4">
      <p className="text-sm text-ink">Draft a Document Control System frame: taxonomy and naming conventions, a version-control and approval outline, and a retention schedule to set. A draft frame to complete and review — not a certifiable document.</p>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <Field label="Organisation Name"><Input value={org} onChange={setOrg} placeholder="Acme Ltd" /></Field>
        <Field label="Domain"><Select value={domain} onChange={setDomain} options={DOMAIN_OPTIONS} /></Field>
      </div>
      <SendOutside doors={['/api/v1/mgmt/dcs/generate']} />
      <button onClick={generate} disabled={loading || !org.trim()} className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-purple-600/30 hover:bg-purple-600/50 text-purple-300 border border-purple-500/30 font-semibold text-sm disabled:opacity-50">
        {loading ? <Loader2 size={15} className="animate-spin" /> : <Plus size={15} />}
        Generate DCS Framework
      </button>
    </div>
  );
}

function EMSPanel({ onResult, onFailed }: { onResult: (r: string, prov?: any) => void; onFailed: (why: string) => void }) {
  const [org, setOrg] = useState('');
  const [domain, setDomain] = useState('general');
  const [sector, setSector] = useState('services');
  const [loading, setLoading] = useState(false);

  const generate = async () => {
    if (!org.trim()) return;
    setLoading(true);
    try {
      const res = await axios.post('/api/v1/mgmt/ems/generate', { organisation_name: org, domain, sector });
      onResult(res.data.framework, res.data.ai_provenance);
    } catch (e: any) {
      // Ledger cluster 2 — a failed generation must be visible, never a silent spinner-stop
      onFailed(`Nothing was generated: ${errorMessage(e)}`);
    } finally { setLoading(false); }
  };

  return (
    <div className="space-y-4">
      <p className="text-sm text-ink">Draft an Environmental Management System outline (headings in the manner of ISO 14001; no edition is held or claimed): aspects- and legal-register skeletons, objectives, and an energy/carbon outline to complete with your own figures. A draft frame to complete and review — not a certifiable document.</p>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <Field label="Organisation Name"><Input value={org} onChange={setOrg} placeholder="GreenTech Ltd" /></Field>
        <Field label="Domain"><Select value={domain} onChange={setDomain} options={DOMAIN_OPTIONS} /></Field>
        <Field label="Sector"><Select value={sector} onChange={setSector} options={[{value:'services',label:'Services'},{value:'technology',label:'Technology'},{value:'manufacturing',label:'Manufacturing'},{value:'healthcare',label:'Healthcare'}]} /></Field>
      </div>
      <SendOutside doors={['/api/v1/mgmt/ems/generate']} />
      <button onClick={generate} disabled={loading || !org.trim()} className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-600/30 hover:bg-emerald-600/50 text-ok border border-ok/30 font-semibold text-sm disabled:opacity-50">
        {loading ? <Loader2 size={15} className="animate-spin" /> : <Plus size={15} />}
        Generate EMS Framework
      </button>
    </div>
  );
}

function AuditPanel({ onResult, onFailed }: { onResult: (r: string, prov?: any) => void; onFailed: (why: string) => void }) {
  const [org, setOrg] = useState('');
  const [standard, setStandard] = useState('ISO 9001');
  const [loading, setLoading] = useState(false);

  const generate = async () => {
    if (!org.trim()) return;
    setLoading(true);
    try {
      const res = await axios.post('/api/v1/mgmt/audit/schedule', { organisation_name: org, audit_standard: standard, year: new Date().getFullYear() });
      onResult(res.data.schedule, res.data.ai_provenance);
    } catch (e: any) {
      // Ledger cluster 2 — a failed generation must be visible, never a silent spinner-stop
      onFailed(`Nothing was generated: ${errorMessage(e)}`);
    } finally { setLoading(false); }
  };

  return (
    <div className="space-y-4">
      <p className="text-sm text-ink">Draft a risk-based internal audit programme frame: a risk-assessment matrix, an annual schedule outline, methodology headings and an NC-tracking process to adopt. A draft frame to complete and review — not a certifiable document.</p>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <Field label="Organisation Name"><Input value={org} onChange={setOrg} placeholder="Acme Ltd" /></Field>
        <Field label="Standard"><Select value={standard} onChange={setStandard} options={[{value:'ISO 9001',label:'ISO 9001'},{value:'ISO 14001',label:'ISO 14001'},{value:'ISO 27001',label:'ISO 27001'},{value:'ISO 45001',label:'ISO 45001'}]} /></Field>
      </div>
      <SendOutside doors={['/api/v1/mgmt/audit/schedule']} />
      <button onClick={generate} disabled={loading || !org.trim()} className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-yellow-600/30 hover:bg-yellow-600/50 text-yellow-300 border border-warn/30 font-semibold text-sm disabled:opacity-50">
        {loading ? <Loader2 size={15} className="animate-spin" /> : <Plus size={15} />}
        Generate Audit Schedule
      </button>
    </div>
  );
}

function RiskPanel({ onResult, onFailed }: { onResult: (r: string, prov?: any) => void; onFailed: (why: string) => void }) {
  const [org, setOrg] = useState('');
  const [domain, setDomain] = useState('general');
  const [context, setContext] = useState('');
  const [numRisks, setNumRisks] = useState('10');
  const [loading, setLoading] = useState(false);

  const generate = async () => {
    if (!org.trim()) return;
    setLoading(true);
    try {
      const res = await axios.post('/api/v1/mgmt/risk-register', { organisation_name: org, domain, context, num_risks: parseInt(numRisks) });
      onResult(res.data.register, res.data.ai_provenance);
    } catch (e: any) {
      // Ledger cluster 2 — a failed generation must be visible, never a silent spinner-stop
      onFailed(`Nothing was generated: ${errorMessage(e)}`);
    } finally { setLoading(false); }
  };

  return (
    <div className="space-y-4">
      <p className="text-sm text-ink">Draft a risk-register frame across the strategic, operational, financial, legal, reputational, technology, people and environmental categories — prompts and headings, not your organisation&apos;s assessed risks. A draft frame to complete and review — not a certifiable document.</p>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <Field label="Organisation Name"><Input value={org} onChange={setOrg} placeholder="Acme Ltd" /></Field>
        <Field label="Domain"><Select value={domain} onChange={setDomain} options={DOMAIN_OPTIONS} /></Field>
        <Field label="Context (optional)"><Input value={context} onChange={setContext} placeholder="Key business context..." /></Field>
        <Field label="Number of Risks"><Select value={numRisks} onChange={setNumRisks} options={['5','8','10','15','20'].map(v=>({value:v,label:`${v} risks`}))} /></Field>
      </div>
      <SendOutside doors={['/api/v1/mgmt/risk-register']} />
      <button onClick={generate} disabled={loading || !org.trim()} className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-red-600/30 hover:bg-red-600/50 text-danger border border-danger/30 font-semibold text-sm disabled:opacity-50">
        {loading ? <Loader2 size={15} className="animate-spin" /> : <Plus size={15} />}
        Generate Risk Register
      </button>
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

export const ManagementSystemsHub: React.FC = () => {
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();   // W931 - a read that fails is said
  //  W1031 - the tab is in the address (it was kept in state only, so a reload went back to QMS)
  const [tabId, chooseTab] = useTab(TABS.map(t => t.id), 'qms');
  const activeTab = tabId as Tab;
  const [standards, setStandards] = useState<Standard[]>([]);
  const [result, setResult] = useState<string | null>(null);
  const [resultProv, setResultProv] = useState<any>(null);
  const [expanded, setExpanded] = useState(true);
  //  W1031 - a failed generation is said as a failure where the form is: it was handed to the result panel, under
  //  "Result", with a Download button that saved the failure sentence as management_framework.txt
  const [failed, setFailed] = useState('');

  useEffect(() => {
    axios.get('/api/v1/mgmt/standards').then(r => setStandards(r.data.standards ?? [])).catch(noteRead('the management standards'));
  }, []);

  const handleResult = (r: string, prov?: any) => {
    setFailed('');
    setResult(r);
    setResultProv(prov ?? null);
    setExpanded(true);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleFailed = (why: string) => { setFailed(why); setResult(null); setResultProv(null); };

  const current = TABS.find(t => t.id === activeTab)!;

  return (
    <div className="p-6 space-y-6 max-w-5xl mx-auto">
      <ReadFailures failures={readFailures} />
      <div>
        <h1 className="text-2xl font-black text-ink tracking-tight flex items-center gap-3">
          <Shield size={22} className="text-info" />
          Management Systems Hub
        </h1>
        {/* W488 (sweep S2.4, C5) — the standing label called these documents finished and ready to use
            without qualification, while every
            generator on this deployment is floor-served and the API's own floor_note says "it is not model
            analysis. Review every clause before use." The page contradicted the response it renders. The
            subtitle now states the floor's terms up front, and names the server once a result carries one. */}
        <p className="text-sm text-ink mt-1">
          ISO 9001 · ISO 14001 · Balanced Scorecard · OKRs · Audit · Risk — drafted by the owned fabric.
          On the structured floor these are frames to complete, not finished documents: review every clause
          before use.
        </p>
      </div>

      {/* Standards chips */}
      {standards.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {standards.map(s => (
            <span key={s.id} className="px-2 py-0.5 rounded text-xs font-mono bg-white/5 border border-subtle text-ink">
              {s.name}
            </span>
          ))}
        </div>
      )}

      {/* Result panel */}
      <AnimatePresence>
        {result && (
          <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }}>
            <ResultPanel result={result} prov={resultProv} expanded={expanded} onToggle={() => setExpanded(e => !e)} />
          </motion.div>
        )}
      </AnimatePresence>

      {/* Tab bar */}
      <div className="flex flex-wrap gap-2">
        {TABS.map(tab => (
          <button
            key={tab.id}
            onClick={() => { chooseTab(tab.id); setResult(null); setFailed(''); }}
            className={`flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold border transition-all ${
              activeTab === tab.id
                ? 'bg-white/10 border-white/20 text-ink'
                : 'bg-white/3 border-white/8 text-ink hover:text-ink hover:bg-white/5'
            }`}
          >
            <tab.icon size={14} className={activeTab === tab.id ? tab.color : ''} />
            {tab.label}
          </button>
        ))}
      </div>

      {/* Active panel */}
      <motion.div
        key={activeTab}
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className="bg-white/5 border border-subtle rounded-2xl p-6"
      >
        <div className="flex items-center gap-2 mb-5">
          <current.icon size={18} className={current.color} />
          <h2 className="text-ink font-bold">{current.label}</h2>
        </div>
        {activeTab === 'qms'   && <QMSPanel   onResult={handleResult} onFailed={handleFailed} />}
        {activeTab === 'bms'   && <BMSPanel   onResult={handleResult} onFailed={handleFailed} />}
        {activeTab === 'dcs'   && <DCSPanel   onResult={handleResult} onFailed={handleFailed} />}
        {activeTab === 'ems'   && <EMSPanel   onResult={handleResult} onFailed={handleFailed} />}
        {activeTab === 'audit' && <AuditPanel onResult={handleResult} onFailed={handleFailed} />}
        {activeTab === 'risk'  && <RiskPanel  onResult={handleResult} onFailed={handleFailed} />}
        {failed && <p role="alert" data-testid="mgmt-generate-failed" className="mt-4 text-sm font-semibold text-danger">{failed}</p>}
      </motion.div>
    </div>
  );
};

export default ManagementSystemsHub;
