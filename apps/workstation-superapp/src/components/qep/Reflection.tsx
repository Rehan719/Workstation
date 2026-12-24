// G50 (W1912; P6.6 clauses 3-4) - REFLECTION FOR ADULTS, in the Quran studio: scholar-approved reflection prompts, the
// adult's own private writing, and the Fitrah reflection aid. Every prompt and every aspect is drawn as the server
// sends it (only what a scholar on the roster approved; the empty list said as empty); the page writes no religious
// text of its own. The adult's writing and their words on the Fitrah aid are theirs alone: kept only after sign-in,
// never scored, counted or compared (the aid shows no number at all), exportable as a file and deletable (one entry or
// everything). A sign-out drops everything shown. Built, held from the public (H51, H13). Semantic tokens only: reads
// in light and dark.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { AskPerson } from '../AskPerson';
import { ENTRY_WORDS } from '../../lib/deleteWords';   // G58 (FU-2703) - one entry's delete asked by its words

type Prompt = { prompt_id: string; theme: string; text: string; where?: string; approved?: string };
type Draft = { text?: string; band: string; withheld_because: string; prompt_id?: string; aspect_id?: string };
type Prompts = { prompts: Prompt[]; themes: string[]; said: string; drafts?: Draft[]; delivered?: string };
type Entry = { entry_id: string; written_at: string; text?: string; prompt_id?: string | null };
type Writing = { writing: Entry[]; private: string; kept_here: boolean; sign_in: string | null };
type Aspect = { aspect_id: string; text: string; scholar: string; where?: string };
type Mine = { entry_id: string; written_at: string; words: string };
type Fitrah = { aspects: Aspect[]; said: string; empty: boolean; never: string; forms: { self_report: string; vision: string };
  yours: (Mine & { aspect_id: string })[]; by_aspect: Record<string, Mine[]>; drafts?: Draft[]; kept_here: boolean;
  sign_in: string | null; delivered?: string };

const head = 'text-xs font-semibold text-highlight';
const small = 'text-xs text-ink-muted leading-relaxed';
const field = 'w-full bg-surface border border-strong rounded px-2 py-1 text-xs text-ink';
const act = 'text-xs font-bold text-accent underline disabled:text-ink-muted disabled:no-underline';
const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

//  the adult's export, handed to them as a file on this device (nothing is sent anywhere)
export function saveFile(name: string, doc: unknown): boolean {
  try {
    const blob = new Blob([JSON.stringify(doc, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = name; a.click();
    URL.revokeObjectURL(url);
    return true;
  } catch { return false; }
}

const Drafts: React.FC<{ drafts?: Draft[] }> = ({ drafts }) => (drafts && drafts.length > 0 ? (
  <ul data-testid="reflection-drafts" className="space-y-1">
    {drafts.map((d, i) => (
      <li key={i} className={small}><span className="font-bold text-ink">{d.band}</span>: {d.text} ({d.withheld_because})</li>
    ))}
  </ul>
) : null);

export const Reflection: React.FC<{ signedIn: boolean }> = ({ signedIn }) => {
  const [prompts, setPrompts] = useState<Prompts | null>(null);
  const [writing, setWriting] = useState<Writing | null>(null);
  const [fitrah, setFitrah] = useState<Fitrah | null>(null);
  const [held, setHeld] = useState<Record<string, string>>({});
  const [theme, setTheme] = useState('');
  const [text, setText] = useState('');
  const [promptId, setPromptId] = useState('');
  const [aspect, setAspect] = useState('');
  const [words, setWords] = useState('');
  const [msg, setMsg] = useState('');
  const [asking, setAsking] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);   // G58 (FU-2703) - the entry's address, asked first
  const signIn = useRef(0);      // an answer that comes back after a sign-out is dropped

  const load = useCallback(() => {
    const at = signIn.current;
    const take = <T,>(url: string, set: (x: T | null) => void, key: string) => apiJson<T>(url)
      .then(x => { if (at === signIn.current) { set(x); setHeld(h => ({ ...h, [key]: '' })); } })
      .catch(e => { if (at === signIn.current) { set(null); setHeld(h => ({ ...h, [key]: said(e) })); } });
    void take<Prompts>(`/api/v1/qep/reflection/prompts${theme ? `?theme=${encodeURIComponent(theme)}` : ''}`, setPrompts, 'prompts');
    void take<Writing>('/api/v1/qep/reflection/writing', setWriting, 'writing');
    void take<Fitrah>('/api/v1/qep/reflection/fitrah', setFitrah, 'fitrah');
  }, [theme]);
  useEffect(() => { if (signedIn) load(); }, [signedIn, load]);
  useEffect(() => {
    if (signedIn) return;
    signIn.current += 1;
    setPrompts(null); setWriting(null); setFitrah(null); setHeld({}); setText(''); setWords(''); setMsg(''); setPromptId(''); setAspect(''); setAsking(false);
  }, [signedIn]);

  const send = async (url: string, method: 'POST' | 'DELETE', body?: object, done?: string) => {
    setMsg('');
    const at = signIn.current;
    try {
      const r = await apiJson<{ said?: string }>(url, { method, body });
      if (at !== signIn.current) return;
      setMsg(done ?? r.said ?? '');
      load();
      return true;
    } catch (e) { if (at === signIn.current) setMsg(said(e)); return false; }
  };
  const exportMine = async () => {
    setMsg('');
    try {
      const doc = await apiJson('/api/v1/qep/reflection/mine/export');
      setMsg(saveFile('my-reflection-records.json', doc) ? 'Your records were saved as a file on this device.' : 'The file could not be saved on this device.');
    } catch (e) { setMsg(said(e)); }
  };

  if (!signedIn) return null;
  return (
    <section data-testid="qep-reflection" aria-labelledby="qep-reflection-head" className="space-y-3 p-2 rounded border border-subtle">
      <HoldMark id="H51 H13" />
      <h3 id="qep-reflection-head" className={head}>Reflection</h3>
      {prompts?.delivered && <p data-testid="reflection-delivered" className={small}>{prompts.delivered}</p>}

      <div data-testid="reflection-prompts" className="space-y-1">
        <h4 className="text-xs font-bold text-ink">Reflection prompts</h4>
        {held.prompts && <p data-testid="reflection-prompts-held" className={small}>{held.prompts}</p>}
        {prompts && (
          <>
            <label className={small}>Theme{' '}
              <select data-testid="reflection-theme" value={theme} onChange={e => setTheme(e.target.value)} className="bg-surface border border-strong rounded text-xs text-ink">
                <option value="">every theme</option>
                {prompts.themes.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
            </label>
            <p data-testid="reflection-prompts-said" className={small}>{prompts.said}</p>
            <ul className="space-y-1">
              {prompts.prompts.map(p => (
                <li key={p.prompt_id} data-testid="reflection-prompt" className="text-xs text-ink">
                  {p.text} <span className="text-ink-muted">({p.approved})</span>{' '}
                  <button type="button" className={act} onClick={() => setPromptId(p.prompt_id)}>Write on this</button>
                </li>
              ))}
            </ul>
            <Drafts drafts={prompts.drafts} />
          </>
        )}
      </div>

      <div data-testid="reflection-writing" className="space-y-1">
        <h4 className="text-xs font-bold text-ink">Your private writing</h4>
        {held.writing && <p data-testid="reflection-writing-held" className={small}>{held.writing}</p>}
        {writing && (
          <>
            <p data-testid="reflection-private" className={small}>{writing.private}</p>
            {!writing.kept_here && <p data-testid="reflection-sign-in" className={small}>{writing.sign_in}</p>}
            {writing.kept_here && (
              <form className="space-y-1" onSubmit={e => { e.preventDefault(); void send('/api/v1/qep/reflection/writing', 'POST', promptId ? { text, prompt_id: promptId } : { text }).then(ok => { if (ok) { setText(''); setPromptId(''); } }); }}>
                <label className={small}>{promptId ? 'Your words on the chosen prompt' : 'Your words'}
                  <textarea data-testid="reflection-text" value={text} maxLength={4000} rows={3} onChange={e => setText(e.target.value)} className={field} />
                </label>
                <button type="submit" data-testid="reflection-keep" disabled={!text.trim()} className={act}>Keep privately</button>
              </form>
            )}
            <ul className="space-y-1">
              {writing.writing.map(w => (
                <li key={w.entry_id} data-testid="reflection-entry" className="text-xs text-ink">
                  <span className="text-ink-muted">{w.written_at}</span> {w.text}{' '}
                  <button type="button" data-testid="reflection-entry-delete" className={act} onClick={() => setDeleting(`/api/v1/qep/reflection/writing/${encodeURIComponent(w.entry_id)}`)}>Delete</button>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>

      <div data-testid="reflection-fitrah" className="space-y-1">
        <h4 className="text-xs font-bold text-ink">The Fitrah reflection aid</h4>
        {held.fitrah && <p data-testid="reflection-fitrah-held" className={small}>{held.fitrah}</p>}
        {fitrah && (
          <>
            <p data-testid="reflection-fitrah-said" className={small}>{fitrah.said}</p>
            <p data-testid="reflection-fitrah-never" className={small}>{fitrah.never}</p>
            {fitrah.aspects.length > 0 && fitrah.kept_here && (
              <form className="space-y-1" onSubmit={e => { e.preventDefault(); void send('/api/v1/qep/reflection/fitrah', 'POST', { aspect_id: aspect, words }).then(ok => { if (ok) setWords(''); }); }}>
                <p className={small}>{fitrah.forms.self_report}</p>
                <label className={small}>Aspect{' '}
                  <select data-testid="fitrah-aspect" value={aspect} onChange={e => setAspect(e.target.value)} className="bg-surface border border-strong rounded text-xs text-ink">
                    <option value="">choose an aspect</option>
                    {fitrah.aspects.map(a => <option key={a.aspect_id} value={a.aspect_id}>{a.text} ({a.scholar})</option>)}
                  </select>
                </label>
                <textarea data-testid="fitrah-words" value={words} maxLength={2000} rows={2} onChange={e => setWords(e.target.value)} className={field} />
                <button type="submit" data-testid="fitrah-keep" disabled={!aspect || !words.trim()} className={act}>Keep privately</button>
              </form>
            )}
            {Object.keys(fitrah.by_aspect).length > 0 && (
              <div data-testid="fitrah-looking-back" className="space-y-1">
                <p className={small}>{fitrah.forms.vision}</p>
                {Object.entries(fitrah.by_aspect).map(([aid, rows]) => (
                  <div key={aid}>
                    <p className="text-xs font-bold text-ink">{fitrah.aspects.find(a => a.aspect_id === aid)?.text ?? aid}</p>
                    <ul>
                      {rows.map(r => (
                        <li key={r.entry_id} data-testid="fitrah-entry" className="text-xs text-ink">
                          <span className="text-ink-muted">{r.written_at}</span> {r.words}{' '}
                          <button type="button" data-testid="fitrah-entry-delete" className={act} onClick={() => setDeleting(`/api/v1/qep/reflection/fitrah/${encodeURIComponent(r.entry_id)}`)}>Delete</button>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            )}
            <Drafts drafts={fitrah.drafts} />
          </>
        )}
      </div>

      {(writing?.kept_here || fitrah?.kept_here) && (
        <div className="flex gap-3">
          <button type="button" data-testid="reflection-export" className={act} onClick={() => void exportMine()}>Save all my records as a file</button>
          <button type="button" data-testid="reflection-delete-all" className={act} onClick={() => setAsking(true)}>
            Delete all my records
          </button>
        </div>
      )}
      {asking && (
        <AskPerson question="Delete all your private records here?" kind="confirmation"
          options={[
            { id: 'delete', label: 'Delete them all',
              differs: 'your private writing, your words on the Fitrah aid and your deeds log are removed from this platform',
              undo: 'it cannot be undone: nothing is kept to restore them (save them as a file first if you want a copy)' },
            { id: 'keep', label: 'Keep them', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
          ]}
          typeBack={{ optionId: 'delete', text: 'delete my records', label: 'Type "delete my records" to delete them' }}
          onChoose={id => { setAsking(false); if (id === 'delete') void send(`/api/v1/qep/reflection/mine?confirm=${encodeURIComponent('delete my records')}`, 'DELETE'); }} />
      )}
      {deleting && (
        <AskPerson question="Delete this entry of your private records?" kind="confirmation"
          options={[
            { id: 'delete', label: 'Delete it', differs: 'this entry is removed from this platform',
              undo: 'it cannot be undone: nothing is kept to restore it (save your records as a file first if you want a copy)' },
            { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
          ]}
          typeBack={{ optionId: 'delete', text: ENTRY_WORDS, label: `Type "${ENTRY_WORDS}" to delete it` }}
          onChoose={id => { const at = deleting; setDeleting(null); if (id === 'delete') void send(`${at}?confirm=${encodeURIComponent(ENTRY_WORDS)}`, 'DELETE'); }} />
      )}
      {msg && <p role="status" data-testid="reflection-msg" className={small}>{msg}</p>}
    </section>
  );
};
