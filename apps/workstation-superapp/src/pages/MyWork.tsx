import { silenceIsRight } from '../components/ReadFailures';   // W961 (FU-1181)
import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Card, Button } from '@workstation/ui';
import { Copy, Download, Trash2, Check, FolderOpen, Clock, Sparkles } from 'lucide-react';
import {
  listOutputs, removeOutput, clearOutputs, clearWorkspaceEverywhere,
  syncWorkspaceFromServer, lastSyncError, type OutputRecord,
} from '../lib/outputHistory';
import { getToken } from '../lib/auth';
import { signInNow, stillSignedIn } from '../lib/outputHistory';   // W1700 - the sign-in this page was loaded for
import { SignInChanged } from '../components/SignInChanged';   // W1700 - said when another tab's sign-in stops an act
import { AskPerson } from '../components/AskPerson';   // W1034 - clearing every saved output asks first
import { provenanceBadge, provenanceMapBadge, provenanceLine } from '../lib/api';
import { RichText } from '../components/RichText';   // W1255 - a saved output is rendered, never raw markdown

// §9 — "My Work": revisit the outputs you've generated (domain tools + journeys).
//
// Storage is two-tier (see lib/outputHistory.ts): signed in → the server-side per-user workspace,
// which follows the user across devices; auth off → localStorage only. This page used to read
// localStorage ONLY and describe itself as local-only regardless — so a signed-in user opening it on
// a second device saw an empty page while their work sat on the server, and was told, wrongly, that
// nothing had ever been stored server-side. It now pulls the workspace on mount, describes the tier
// actually in play, and clears BOTH tiers when the user clears.
export const MyWork: React.FC = () => {
  const navigate = useNavigate();
  //  W1254 - a link to one result (the Genesis page's "Open it in My Work") names it: it is opened, and said
  const [sp] = useSearchParams();
  const askedFor = sp.get('item');
  const [records, setRecords] = useState<OutputRecord[]>([]);
  const [openId, setOpenId] = useState<string | null>(askedFor);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncError, setSyncError] = useState('');
  const [askingClear, setAskingClear] = useState(false);   // W1034
  //  W1700 - THE PERSON THIS PAGE WAS LOADED FOR. A page left open while another tab of this browser signs in as someone
  //  else (the tabs share this storage, and this page is told nothing) still shows the last person's records, and "Clear
  //  all" cleared whoever was signed in when it was clicked: this browser's copy of the next person's work and, by its
  //  DELETE, their server workspace. A remove acted for them too. Each act now asks first, before anything is done,
  //  whether the person signed in now is the one this page was loaded for (lib/outputHistory.ts's stillSignedIn: the
  //  same token, or one issued to the same account, read through lib/sameSignIn.ts); when not, it does nothing and says
  //  why, with a link that reloads the page.
  const [loadedFor] = useState(signInNow);
  const [signInMoved, setSignInMoved] = useState(false);
  const stillTheirs = (): boolean => {
    const theirs = stillSignedIn(loadedFor);
    setSignInMoved(!theirs);
    return theirs;
  };

  const signedIn = (() => { try { return !!getToken(); } catch { return false; } })();

  const refresh = () => setRecords(listOutputs());
  useEffect(() => {
    let cancelled = false;
    refresh();
    // Pull the server-side workspace before rendering a verdict about what the user has. Without
    // this the page reports "no saved outputs" for work that exists.
    if (signedIn) {
      setSyncing(true);
      syncWorkspaceFromServer()
        .then(() => { if (!cancelled) { refresh(); setSyncError(lastSyncError()); } })
        .catch(() => { if (!cancelled) setSyncError(lastSyncError() || 'Could not reach your workspace.'); })
        .finally(() => { if (!cancelled) setSyncing(false); });
    }
    const h = () => refresh();
    window.addEventListener('ws:output-history', h);
    return () => { cancelled = true; window.removeEventListener('ws:output-history', h); };
  }, [signedIn]);

  //  W1254 - the result a link was made for is brought into view once it is listed
  const askedListed = !!askedFor && records.some(r => r.id === askedFor);
  useEffect(() => {
    if (askedListed) document.getElementById(`work-${askedFor}`)?.scrollIntoView?.({ block: 'center' });
  }, [askedListed]);

  const clearAll = async () => {
    if (!stillTheirs()) return;   // W1700 - first, before anything is cleared
    // Clearing must reach the tier the work actually lives in, or it comes back on the next sync.
    if (signedIn) {
      try { await clearWorkspaceEverywhere(); } catch { setSyncError(lastSyncError() || 'Could not clear your server workspace.'); }
    } else {
      clearOutputs();
    }
    refresh();
  };

  // W485 (sweep S7.8) — THE LABEL LEAVES WITH THE TEXT. The provenance was rendered as a DOM badge
  // only, so a downloaded or copied .md — a whole Genesis journey, every call floor-served — left the
  // platform with nothing saying what composed it. The same fact the badge shows is prepended to the
  // exported text, because outside this page nobody can see the badge.
  const provenanceHeader = (rec: OutputRecord): string => provenanceLine(
    rec.provenance?.served_by as any,
    (rec.provenance as any)?.any_external ?? rec.provenance?.is_external,
    rec.ts,
  );

  const copy = async (rec: OutputRecord) => {
    try { await navigator.clipboard.writeText(provenanceHeader(rec) + rec.output); setCopiedId(rec.id); setTimeout(() => setCopiedId(null), 1500); } catch { silenceIsRight('the button shows Copied only when the copy succeeded, so a failed copy is seen as no confirmation')(); }
  };
  const download = (rec: OutputRecord) => {
    const slug = rec.title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '') || 'output';
    const blob = new Blob([provenanceHeader(rec) + rec.output], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = `${slug}.md`;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-8 pb-16">
      <header className="flex flex-col @[480px]:flex-row @[480px]:justify-between @[480px]:items-end gap-4">
        <div>
          <p className="text-[10px] font-black uppercase tracking-[0.3em] text-aura mb-2">Workstation IDBO · Your History</p>
          <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-white uppercase italic">My Work</h1>
          <p className="text-slate-500 font-bold mt-2 max-w-2xl leading-relaxed">
            The outputs you&rsquo;ve generated — revisit, copy, download or remove them.{' '}
            {signedIn
              ? 'Saved to your account workspace on the server, so they follow you across devices and browsers.'
              : 'Saved locally in this browser (not on a server), so nothing is lost on navigation.'}
          </p>
          {syncing && (
            <p className="text-[10px] font-bold text-slate-600 mt-1">Checking your workspace…</p>
          )}
          {syncError && (
            <p role="alert" className="text-[10px] font-bold text-vital mt-1">
              Workspace sync failed — showing what is stored in this browser. {syncError}
            </p>
          )}
          {/* W1700 - an act this page did not make, because who is signed in changed since it was loaded */}
          {signInMoved && <SignInChanged />}
          {/* W1254 - the result a link was made for: opened below, or said not to be here, with what that means */}
          {askedFor && (
            <p role="status" data-testid="mywork-asked" className="text-[11px] font-bold text-sky-300 mt-2 leading-relaxed">
              {(() => {
                const rec = records.find(r => r.id === askedFor);
                if (rec) return `Opened below: ${rec.title.replace(/[.!?]+$/, '')}.`;
                if (syncing) return 'Looking for the result you were sent here for…';
                return 'The result you were sent here for is not in My Work. If its journey is still running on the '
                  + 'Genesis page, it appears here once it finishes. If that page was reloaded or closed before it '
                  + 'finished, the result was not saved, and the journey can be run again.';
              })()}
            </p>
          )}
        </div>
        {records.length > 0 && (
          <Button type="button" onClick={() => setAskingClear(true)}
            variant="outline" className="text-[10px] border-slate-800 text-slate-400 shrink-0">
            <Trash2 size={14} /> Clear all
          </Button>
        )}
      </header>
      {/* W1034 - clearing every saved output cannot be undone, and it ran on one click with no question (W968's
          ruling: an act that cannot be undone is not performed on a general yes) */}
      {askingClear && (
        <AskPerson question={`Clear all ${records.length} saved output${records.length === 1 ? '' : 's'}?`} kind="confirmation"
          options={[
            { id: 'clear', label: 'Clear them all', differs: signedIn ? 'every saved output is removed from this browser and from your workspace on the server' : 'every saved output is removed from this browser', undo: 'it cannot be undone: the outputs are kept nowhere else' },
            { id: 'keep', label: 'Keep them', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
          ]}
          typeBack={{ optionId: 'clear', text: 'clear all', label: 'Type "clear all" to clear them' }}
          onChoose={id => { setAskingClear(false); if (id === 'clear') void clearAll(); }} />
      )}

      {/* Do not assert "nothing saved" while the workspace pull is still in flight — that verdict
          was wrong for every signed-in user on a device that had not synced yet. */}
      {records.length === 0 && syncing ? (
        <Card className="p-10 text-center border-dashed border-slate-800">
          <Clock size={28} className="mx-auto text-slate-700 mb-3" />
          <p className="text-slate-500 font-black uppercase tracking-widest text-xs">Loading your workspace…</p>
        </Card>
      ) : records.length === 0 ? (
        <Card className="p-12 text-center border-dashed border-slate-800">
          <FolderOpen className="mx-auto text-slate-700 mb-4" size={44} />
          <p className="text-slate-500 font-black uppercase tracking-widest text-xs mb-2">No saved outputs yet</p>
          <p className="text-slate-600 text-xs max-w-md mx-auto mb-6">
            Run a domain tool or a Genesis journey, and your results will appear here automatically.
          </p>
          <div className="flex items-center justify-center gap-3 flex-wrap">
            <Button type="button" onClick={() => navigate('/domains')} className="bg-aura text-sovereign text-xs"><Sparkles size={14} /> Open Domains</Button>
            <Button type="button" onClick={() => navigate('/genesis')} variant="outline" className="text-xs border-slate-800 text-slate-300">Start a Genesis</Button>
          </div>
        </Card>
      ) : (
        <div className="space-y-3">
          {records.map(rec => {
            //  W1255 - a prior version opened keeps its item open: it closed the item, so no prior version could be read
            const open = openId === rec.id || (openId ?? '').startsWith(`${rec.id}-v`);
            return (
              <Card key={rec.id} id={`work-${rec.id}`} className={`p-5${rec.id === askedFor ? ' border-sky-500/40' : ''}`}>
                <div className="flex items-center justify-between gap-3 flex-wrap">
                  <button type="button" onClick={() => setOpenId(open ? null : rec.id)} className="flex items-center gap-3 min-w-0 text-left flex-1">
                    <div className="w-9 h-9 rounded-xl bg-aura/10 flex items-center justify-center shrink-0"><Sparkles size={15} className="text-aura" /></div>
                    <div className="min-w-0">
                      <p className="font-black text-white text-sm truncate">{rec.title}</p>
                      <p className="text-[9px] font-black uppercase tracking-widest text-slate-600 flex items-center gap-2 mt-0.5">
                        <Clock size={9} /> {new Date(rec.ts).toLocaleString()}
                        {rec.domain ? <span className="text-slate-500">· {rec.domain}</span> : null}
                        {rec.provenance ? (() => { const sb: any = rec.provenance?.served_by; const b = (sb && typeof sb === 'object') ? provenanceMapBadge(sb, (rec.provenance as any)?.any_external ?? rec.provenance?.is_external) : provenanceBadge(sb, rec.provenance?.is_external); return <span className={`px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>· {b.label}</span>; })() : null}
                        {/* W337 — refinement history is visible: the latest text IS the record; priors kept */}
                        {(rec.refineCount ?? 0) > 0 ? <span className="text-aura">· v{(rec.refineCount ?? 0) + 1} ({rec.versions?.length ?? 0} prior kept)</span> : null}
                      </p>
                    </div>
                  </button>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <button type="button" onClick={() => copy(rec)} aria-label="Copy" className="text-[8px] font-black uppercase px-2 py-1 rounded bg-slate-800 text-slate-300 hover:text-white flex items-center gap-1">
                      {copiedId === rec.id ? <Check size={11} className="text-emerald-400" /> : <Copy size={11} />}
                    </button>
                    <button type="button" onClick={() => download(rec)} aria-label="Download" className="text-[8px] font-black uppercase px-2 py-1 rounded bg-slate-800 text-slate-300 hover:text-white flex items-center gap-1"><Download size={11} /></button>
                    {/* W303 - any saved work can become a venture: the bridge carries the OUTPUT */}
                    <button type="button" aria-label="Commercialise via Genesis" onClick={() => { const sid = `seed_${Date.now().toString(36)}`; try { sessionStorage.setItem(`ws_genesis_${sid}`, JSON.stringify({ title: rec.title, domain: rec.domain, input: rec.input || rec.title, output: rec.output })); } catch { silenceIsRight('the seed handed to the Genesis journey is browser storage is a per-browser convenience that nothing else depends on')(); } navigate(`/genesis?seed=${sid}${rec.domain ? `&domain=${encodeURIComponent(rec.domain)}` : ""}`); }} className="text-[8px] font-black uppercase px-2 py-1 rounded bg-highlight/15 text-highlight hover:bg-highlight/25 flex items-center gap-1"><Sparkles size={11} /> Venture</button>
                    <button type="button" onClick={() => { if (!stillTheirs()) return; removeOutput(rec.id); refresh(); }} aria-label="Remove" className="text-[8px] font-black uppercase px-2 py-1 rounded bg-slate-800 text-slate-400 hover:text-vital flex items-center gap-1"><Trash2 size={11} /></button>
                  </div>
                </div>
                {rec.input && (
                  <p className="text-[10px] text-slate-600 italic mt-3 line-clamp-2">Asked: {rec.input}</p>
                )}
                {open && (
                  <>
                    {/* W1255 - the saved output, rendered by the shared renderer: set in a <pre> as it was saved, it reached
                        the reader as raw markdown. What the person asked is shown as typed, above. */}
                    <div data-testid="mywork-output" className="mt-3 text-[11px] text-slate-300 leading-relaxed bg-slate-950 border border-slate-900 rounded-xl p-4 max-h-[420px] overflow-y-auto space-y-1">
                      <RichText text={rec.output} />
                    </div>
                    {/* §9 (W-versions) — the prior refinement versions were STORED but unviewable;
                        each is now readable + copyable (newest prior first). */}
                    {(rec.versions?.length ?? 0) > 0 && (
                      <div className="mt-2 space-y-1.5">
                        <p className="text-[8px] font-black uppercase tracking-widest text-slate-600">Prior versions ({rec.versions!.length})</p>
                        {rec.versions!.slice().reverse().map((v, i) => {
                          const label = `${rec.id}-v${rec.versions!.length - 1 - i}`;
                          const vopen = openId === label;
                          return (
                            <div key={label} className="border border-slate-900 rounded-lg">
                              <div className="flex items-center justify-between px-3 py-1.5">
                                <button type="button" onClick={() => setOpenId(vopen ? rec.id : label)}
                                  className="text-[9px] font-black uppercase text-slate-400 hover:text-aura">
                                  v{rec.versions!.length - 1 - i} · {new Date(v.refinedAt).toLocaleString()}
                                </button>
                                {/* W485 (refutation) — the THIRD copy path: a prior version leaves the
                                    platform exactly as the latest one does, so it carries the same label. */}
                                <button type="button" aria-label="Copy this version"
                                  onClick={() => { try { navigator.clipboard.writeText(provenanceHeader(rec) + v.output); } catch { silenceIsRight('the button shows Copied only when the copy succeeded, so a failed copy is seen as no confirmation')(); } }}
                                  className="text-[8px] font-black uppercase text-slate-500 hover:text-aura">Copy</button>
                              </div>
                              {vopen && (
                                <div data-testid="mywork-version-output" className="text-[10px] text-slate-400 leading-relaxed bg-slate-950 rounded-b-lg p-3 max-h-[300px] overflow-y-auto space-y-1"><RichText text={v.output} /></div>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </>
                )}
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};
