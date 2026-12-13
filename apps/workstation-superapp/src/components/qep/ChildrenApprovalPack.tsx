import React, { useCallback, useEffect, useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { apiJson, asClause, errorMessage } from '../../lib/api';
import { downloadExport } from '../../lib/download';   // W1706 - fetched with the sign-in, the answer saved as a file
import { DecisionCard } from '../DecisionCard';   // W1798 (G14) - the pack is decided on a decision card

// W739 (P5.21, Owner ruling 2026-10-14: "I want the tools built so that the scholar can see what to approve as a
// whole") — THE CHILDREN'S TOOLS, SEEN AND DECIDED AS ONE. Everything a child could meet is in one pack: the rules
// every children's tool keeps, each tool as a child would meet it, and the learner-facing text awaiting a decision
// (listed in full below this card). One decision covers the whole pack and is bound to its fingerprint: a change to
// any part re-opens review. No children's tool opens until sign-in is on AND the current pack is approved.

interface Rule { id: string; rule: string }
interface Tool { id: string; name: string; run_by: string; what_a_child_sees: string; steps?: string[]; wording?: string[]; arabic_from?: string;
  questions?: { id: string; question: string; answers: string[] }[];   // W947 - a tool's questions, word for word
  receives?: string; retains?: string;     // W1728 - what the tool is given and what it keeps
  screen?: string }                        // W1813 - its screen, held behind the gate
//  W1813 - a learner text in the pack, drawn whole on the card (not only counted)
interface LearnerText { content_key: string; surface?: string | null; state?: string | null; body?: string | null }
interface Pack {
  pack_hash: string; state: string; basis: string; whole: string;
  sections: { rules: Rule[]; tools: Tool[]; learner_content: LearnerText[] };
  counts: { rules: number; tools: number; learner_content: number };
  children_tools: { open: boolean; basis: string };
  //  W1706 - with sign-in on, whose learner texts the pack lists (W1698): to a reader who is neither a scholar on the
  //  roster nor an administrator they are withheld, with how many there are (review 2: over a store that holds none,
  //  none is withheld, and the count is said as before)
  learner_content_withheld?: number; learner_content_basis?: string;
}

//  W1706 - THE PACK'S DOCUMENT, FETCHED WITH THE SIGN-IN. A plain link sends no Authorization header, and with sign-in
//  on the route answered it 401 to every account, the scholar's included, so what was saved was the refusal. It is
//  fetched through the token layer (lib/download.ts: the signed-in person's bearer, never a token in a URL) and saved
//  from the answer; the route reads it as it reads the pack (W1698), and a refused download is said beside the button.
const PACK_DOCUMENT = '/api/v1/scholar-review/pack.md';
const PACK_DOCUMENT_NAME = 'children-tools-approval-pack.md';

//  W1069 - `roster` is null until the panel has read it: an unread roster is not said as one with nobody on it
export const ChildrenApprovalPack: React.FC<{ roster: [string, { name: string }][] | null; chosen: string }> = ({ roster, chosen }) => {
  const [pack, setPack] = useState<Pack | null>(null);
  const [err, setErr] = useState('');
  const [msg, setMsg] = useState('');
  const [notes, setNotes] = useState('');
  const [busy, setBusy] = useState(false);
  const [deciding, setDeciding] = useState(false);   // W1798 (G14; P5.14 clause 6)
  const [downloading, setDownloading] = useState(false);   // W1706
  const [downloadErr, setDownloadErr] = useState('');
  const load = useCallback(async () => {
    try { setPack(await apiJson<Pack>('/api/v1/scholar-review/pack')); setErr(''); }
    //  W1074 - a pack that could not be read is not left on the page: the one read before stood under this sentence
    catch (e) { setPack(null); setErr(`The approval pack could not be read. ${errorMessage(e)}`); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const download = async () => {             // W1706 - with the sign-in, saved from the answer
    setDownloading(true); setDownloadErr('');
    try { await downloadExport(PACK_DOCUMENT, PACK_DOCUMENT_NAME); }
    catch (e) { setDownloadErr(`The pack's document was not downloaded. ${errorMessage(e)}`); }
    setDownloading(false);
  };

  const decide = async (decision: 'approve' | 'return') => {
    setDeciding(false);
    if (!pack) return;
    setBusy(true); setMsg('');
    try {
      await apiJson('/api/v1/scholar-review/pack/decide', { method: 'POST',
        body: { scholar_id: chosen, decision, notes, seen_hash: pack.pack_hash } });
      setMsg(decision === 'approve' ? 'The whole pack is recorded as approved.' : 'The pack is recorded as returned, with your notes.');
      setNotes(''); await load();
    //  W1074 - a refused decision reads the pack again: a pack that changed was refused with "Read it again" over
    //  the old pack, and nothing here read it again
    } catch (e) { setMsg(`Not recorded. ${errorMessage(e)}`); await load(); }
    setBusy(false);
  };

  return (
    <Card className="p-6 border-aura/30 bg-aura/5" data-testid="children-approval-pack">
      <h4 className="text-[10px] font-black uppercase tracking-widest text-aura mb-2">The children's tools — one approval pack</h4>
      {err && <p role="alert" className="text-xs text-vital font-semibold mb-2">{err}</p>}
      {pack && (<>
        <p className="text-[11px] text-slate-300 leading-relaxed" data-testid="pack-state">
          State: <span className="font-bold text-white">{pack.state.replace(/_/g, ' ')}</span> — {pack.basis}. {pack.whole}.
        </p>
        <p className="text-[11px] text-amber-400 font-semibold mt-1" data-testid="pack-gate">Children's tools: {pack.children_tools.basis}</p>
        <p className="text-[9px] text-slate-600 font-mono mt-1">pack {pack.pack_hash} · {pack.counts.rules} rules · {pack.counts.tools} tools · {typeof pack.learner_content_withheld === 'number' && pack.learner_content_withheld > 0
          ? `${pack.learner_content_withheld} learner texts, withheld from you` : `${pack.counts.learner_content} learner texts (listed below)`}</p>
        {/* W1706 - whose learner texts are listed, and why any are withheld, in the route's words (sign-in on) */}
        {pack.learner_content_basis && (
          <p className="text-[10px] text-slate-400 mt-1" data-testid="pack-learner-basis">Learner texts: {asClause(pack.learner_content_basis)}.</p>
        )}
        <button type="button" onClick={() => { void download(); }} disabled={downloading}
          className="inline-block text-[11px] text-aura font-bold underline mt-2">Download the whole pack as one document</button>
        {downloadErr && <p role="alert" data-testid="pack-download-refused" className="text-[11px] text-vital font-semibold mt-1">{downloadErr}</p>}

        <h5 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mt-4 mb-2">1. The rules every children's tool keeps</h5>
        <ul className="space-y-1">{pack.sections.rules.map(r => <li key={r.id} className="text-[11px] text-slate-300"><span className="font-bold text-white">{r.id}</span> {r.rule}</li>)}</ul>

        <h5 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mt-4 mb-2">2. The tools, as a child would meet them</h5>
        {pack.sections.tools.length === 0
          ? <p className="text-[11px] text-slate-500">No children's tool is built yet. Each one is added to this pack in the change that builds it, so nothing reaches review unseen.</p>
          : pack.sections.tools.map(t => (
            <div key={t.id} className="p-3 rounded-xl bg-slate-950 border border-slate-900 mb-2" data-testid="pack-tool">
              <p className="text-[11px] font-bold text-white">{t.name} <span className="text-slate-500 font-normal">— run by {t.run_by}</span></p>
              <p className="text-[11px] text-slate-300 mt-1">{t.what_a_child_sees}</p>
              {t.steps && <ol className="list-decimal ml-5 mt-1 text-[11px] text-slate-400">{t.steps.map((s, i) => <li key={i}>{s}</li>)}</ol>}
              {t.wording && <div className="mt-1">{t.wording.map((w, i) => <p key={i} className="text-[11px] text-slate-300 italic">“{w}”</p>)}</div>}
              {t.questions && <ul className="mt-1 space-y-0.5" data-testid="pack-tool-questions">{t.questions.map(q => <li key={q.id} className="text-[11px] text-slate-300">{q.question} <span className="text-slate-500">({q.answers.join(' / ')})</span></li>)}</ul>}
              {t.arabic_from && <p className="text-[10px] text-slate-500 mt-1">Arabic from: {t.arabic_from}</p>}
              {t.receives && <p className="text-[10px] text-slate-400 mt-1" data-testid="pack-tool-receives">What it receives: {t.receives}</p>}
              {t.retains && <p className="text-[10px] text-slate-400 mt-1" data-testid="pack-tool-retains">What it retains: {t.retains}</p>}
              {/* W1813 - to the tool's screen, which draws only the gate's sentence while the gate is closed (W1706: no
                  plain link on this card, so this is a button) */}
              {t.screen && <button type="button" onClick={() => window.location.assign(t.screen!)} className="block text-[10px] text-aura underline mt-1 text-left" data-testid="pack-tool-screen">Its screen, held until the gate opens: {t.screen}</button>}
            </div>
          ))}

        {/* W1813 - the pack's own learner texts, each drawn whole: the scholar decides on what they read here */}
        <h5 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mt-4 mb-2">3. Learner-facing text awaiting or holding a decision</h5>
        {pack.sections.learner_content.length === 0
          ? <p className="text-[11px] text-slate-500" data-testid="pack-learner-none">{typeof pack.learner_content_withheld === 'number' && pack.learner_content_withheld > 0
            ? `${pack.learner_content_withheld} learner texts, withheld from you.` : 'None is in the review store yet.'}</p>
          : pack.sections.learner_content.map(i => (
            <div key={i.content_key} className="p-3 rounded-xl bg-slate-950 border border-slate-900 mb-2" data-testid="pack-learner-text">
              <p className="text-[10px] text-slate-500 font-mono">{i.content_key} ({i.surface}) — {String(i.state ?? '').replace(/_/g, ' ')}</p>
              <p className="text-[11px] text-slate-300 whitespace-pre-wrap mt-1">{i.body}</p>
            </div>
          ))}

        <h5 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mt-4 mb-2">4. The decision on the whole pack</h5>
        {roster === null
          ? <p className="text-[11px] text-slate-500" data-testid="pack-roster-unread">The roster has not been read, so whether a decision on the pack can be recorded is not known here.</p>
          : roster.length === 0
          ? <p className="text-[11px] text-slate-500" data-testid="pack-no-scholar">No scholar is on the roster, so no decision on the pack can be recorded.</p>
          : (<>
            <textarea aria-label="Notes on the pack" value={notes} onChange={e => setNotes(e.target.value)} rows={3}
              placeholder="notes for the whole pack (what to change, if returned)"
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-white" />
            <div className="flex gap-2 mt-2">
              <Button type="button" disabled={busy || !chosen} onClick={() => setDeciding(true)} className="text-xs">Approve the whole pack</Button>
              <Button type="button" disabled={busy || !chosen} onClick={() => setDeciding(true)} className="text-xs">Return with notes</Button>
            </div>
            {deciding && chosen && (
              <DecisionCard question="Decide the whole children's pack?"
                why="the decision is the scholar's own, on the whole pack shown above; the platform neither approves nor leans either way"
                options={[{ id: 'approve', label: 'Approve the pack', differs: "the whole pack is recorded as approved by this scholar, on its fingerprint (the children's tools also wait on sign-in)", undo: 'any change to a part of the pack re-opens review; the decision stays recorded' },
                          { id: 'return', label: 'Return the pack', differs: 'the pack is recorded as returned, with the notes above', undo: 'it can be decided again once changed; the decision stays recorded' }]}
                onChoose={id => void decide(id === 'approve' ? 'approve' : 'return')} onNotNow={() => setDeciding(false)} />
            )}
            {!chosen && <p className="text-[10px] text-slate-500 mt-1">Choose the scholar the decision is entered for, below.</p>}
          </>)}
        {msg && <p role="status" className="text-[11px] text-slate-300 mt-2">{msg}</p>}
      </>)}
    </Card>
  );
};
