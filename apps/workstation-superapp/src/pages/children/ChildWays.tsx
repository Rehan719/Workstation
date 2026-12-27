// G194 (FU-3594, FU-3561) - THREE OF THE OPEN PAGES, ON A CHILD'S OWN SCREENS: a complaint about what is known of them, what is
// hard to use, and what this device remembers. Child mode stands in place of every other page, so a signed-in child could open
// none of them. Every word is the server's (agentic_core/auth/child_ways.py): the ways to get help stand above each screen and
// the box to tell someone below it (ChildMode draws both), and who reads it is said before the box. Nothing typed is kept here.
import React, { useEffect, useRef, useState } from 'react';
import { ApiError, apiJson, errorMessage } from '../../lib/api';

export const WAY_IDS = ['my_information', 'hard_to_use', 'kept_here'] as const;
type Box = { name: string; about: string; ask: string; who: string; not_for_danger: string; no_names: string; grown_up: string;
  unsafe?: string; unsafe_button?: string; about_reader?: string; about_reader_who?: string };
export interface Ways { my_information: Box; hard_to_use: Box; kept_here: { name: string; about: string[] } }

const box = 'w-full rounded-xl p-2 bg-surface text-ink border border-subtle text-base';
const button = 'px-4 py-2 rounded-xl bg-accent text-accent-ink text-base font-bold disabled:opacity-60';
const said = (e: unknown) => (e instanceof ApiError && e.detail ? e.detail : errorMessage(e));

type Sent = { number: string; key?: string; said: string; keep: string };

function WriteIt({ w, to, page }: { w: Box; to: string; page: string }) {
  const [words, setWords] = useState('');
  const [busy, setBusy] = useState(false);
  const [wrong, setWrong] = useState('');
  const [sent, setSent] = useState<Sent | null>(null);
  const [about, setAbout] = useState(false);                 // it is about the grown-up who reads these: they are not shown it
  const [told, setTold] = useState('');
  const at = useRef<HTMLDivElement & HTMLParagraphElement>(null);
  useEffect(() => { if (sent || told) at.current?.focus(); }, [sent, told]);
  const send = async () => {
    if (busy) return;
    setBusy(true); setWrong('');
    try { setSent(await apiJson<Sent>(to, { method: 'POST', body: { words, ...(about ? { about_the_reader: true } : {}) } })); setWords(''); } catch (e) { setWrong(said(e)); }
    setBusy(false);
  };
  //  review 1 of G194 - the same words, the concern's way (what the box at the foot of the page does), for a child who is not safe
  const tellSomeone = async () => {
    if (busy) return;
    setBusy(true); setWrong('');
    try { setTold((await apiJson<{ said: string }>('/api/v1/child-mode/tell-someone', { method: 'POST', body: { text: words, page } })).said); setWords(''); } catch (e) { setWrong(said(e)); }
    setBusy(false);
  };
  if (told) return <p ref={at} tabIndex={-1} role="status" data-testid="child-way-told" className="p-4 rounded-2xl border border-subtle bg-surface text-base font-bold text-ink">{told}</p>;
  if (sent) {
    return (
      <div ref={at} tabIndex={-1} data-testid="child-way-sent" className="space-y-2 p-4 rounded-2xl border border-subtle bg-surface text-base text-ink">
        <p className="font-bold">{sent.said}</p>
        <p>Number: <span data-testid="child-way-number" className="font-mono break-all">{sent.number}</span></p>
        {sent.key && <p>Secret code: <span data-testid="child-way-key" className="font-mono break-all">{sent.key}</span></p>}
        <p>{sent.keep}</p>
      </div>
    );
  }
  return (
    <div className="space-y-2">
      <label className="block text-base font-bold text-ink">{w.ask}
        <textarea data-testid="child-way-words" value={words} rows={5} maxLength={2000} autoComplete="off" dir="auto"
          onChange={e => setWords(e.target.value)} className={`${box} mt-1 font-normal`} />
      </label>
      {w.about_reader && (
        <div className="space-y-1">
          <label className="flex gap-3 items-start text-base text-ink">
            <input type="checkbox" data-testid="child-way-about-reader" checked={about} onChange={e => setAbout(e.target.checked)} className="mt-1 h-5 w-5 shrink-0" />
            <span>{w.about_reader}</span></label>
          <p role="status" data-testid="child-way-about-reader-who" className="text-base font-bold text-ink">{about ? w.about_reader_who : ''}</p>
        </div>)}
      <p className="text-base text-ink-secondary">{w.no_names}</p>
      <button type="button" data-testid="child-way-send" disabled={busy || !words.trim()} onClick={() => { void send(); }} className={button}>Send</button>
      {w.unsafe && !about && (                                //  not offered for one about the reader: this way goes to them
        <div className="space-y-2 pt-2">
          <p className="text-base font-bold text-ink">{w.unsafe}</p>
          <button type="button" data-testid="child-way-unsafe" disabled={busy || !words.trim()} onClick={() => { void tellSomeone(); }} className={button}>{w.unsafe_button}</button>
        </div>)}
      {wrong && <p role="alert" data-testid="child-way-wrong" className="text-base font-bold text-ink">{wrong}</p>}
    </div>
  );
}

function ReadTheAnswer() {
  const [reference, setReference] = useState('');
  const [key, setKey] = useState('');
  const [got, setGot] = useState<{ said: string; answers: string[] } | null>(null);
  const [wrong, setWrong] = useState('');
  const look = async () => {
    setGot(null); setWrong('');
    try { setGot(await apiJson('/api/v1/child-mode/my-information/answer', { method: 'POST', body: { reference, key } })); setKey(''); } catch (e) { setWrong(said(e)); }
  };
  return (
    <section aria-labelledby="child-answer" className="space-y-2 pt-4">
      <h3 id="child-answer" className="text-lg font-bold text-ink">Is there an answer for me?</h3>
      <label className="block text-base text-ink">Your number
        <input data-testid="child-answer-number" value={reference} onChange={e => setReference(e.target.value)} autoComplete="off" spellCheck={false} className={`${box} font-mono`} /></label>
      <label className="block text-base text-ink">Your secret code
        <input data-testid="child-answer-key" value={key} onChange={e => setKey(e.target.value)} autoComplete="off" spellCheck={false} className={`${box} font-mono`} /></label>
      <button type="button" data-testid="child-answer-look" disabled={!reference.trim() || !key.trim()} onClick={() => { void look(); }} className={button}>Look</button>
      {wrong && <p role="alert" data-testid="child-answer-wrong" className="text-base font-bold text-ink">{wrong}</p>}
      <div role="status">{got && (
        <div data-testid="child-answer-said" className="space-y-1 text-base text-ink">
          <p className="font-bold">{got.said}</p>
          {got.answers.map((a, i) => <p key={i} dir="auto" className="whitespace-pre-wrap break-words">{a}</p>)}
        </div>)}</div>
    </section>
  );
}

export function ChildWay({ id, ways }: { id: typeof WAY_IDS[number]; ways: Ways }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, []);
  const title = <h2 ref={heading} tabIndex={-1} className="text-xl font-black text-ink">{ways[id].name}</h2>;
  if (id === 'kept_here') {
    return (
      <div data-testid="child-way-kept" className="mt-3 space-y-3">{title}
        {ways.kept_here.about.map(s => <p key={s} className="text-base text-ink">{s}</p>)}
      </div>
    );
  }
  const w = ways[id];
  return (
    <div data-testid="child-way" className="mt-3 space-y-3">{title}
      <p className="text-base text-ink">{w.about}</p>
      <p data-testid="child-way-who" className="text-base font-bold text-ink">{w.who}</p>
      <p className="text-base text-ink">{w.not_for_danger}</p>
      <WriteIt w={w} page={id} to={id === 'my_information' ? '/api/v1/child-mode/my-information' : '/api/v1/child-mode/hard-to-use'} />
      <p className="text-base text-ink-secondary">{w.grown_up}</p>
      {id === 'my_information' && <ReadTheAnswer />}
    </div>
  );
}
