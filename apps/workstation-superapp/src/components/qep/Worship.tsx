// G50 (W1913; P6.6 clauses 5-6) - WORSHIP TOOLS AND GUIDANCE FOR ADULTS, in the Quran studio.
// PRAYER TIMES are calculated HERE, on the device (lib/prayerTimes.ts), from a named method the learner chooses and a
// place the learner types (latitude, longitude, the clock's offset from UTC): the device's location is never read, no
// place name is looked up, and the place and the times are sent nowhere (the server answers the methods only).
// Reminders are shown on this page while it is open, only when turned on. THE DEEDS LOG is the adult's own words,
// private, never counted, scored or watched. DUAS AND AYAT by a chosen topic: a topic's ayat are references only, drawn
// by QuotedText through W1956's renderer (the licensed dataset's bytes, withheld while none is pinned); duas only from a
// licensed source (G65: the kept selection of Hisn al-Muslim; each dua word for word as the server sends it, with its
// reference, the credit and the link; the English beside it when the server sends it (review accounts now; the public
// once its gate opens), and a dua not yet approved by a scholar labelled as the server says (review accounts only). GUIDANCE: the approved texts of a chosen topic, drawn as the server sends them.
// The page writes no religious text of its own and voices nothing. Built, held from the public (H52, H53, H54).
// Semantic tokens only: reads in light and dark.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { calculate, clock, PRAYERS, readPlace, type Method, type Prayer } from '../../lib/prayerTimes';
import { ArabicLabel } from './ArabicLabel';
import { QuotedText } from './QuotedText';
import { AskPerson } from '../AskPerson';   // G58 (FU-2703) - a deed's delete asked by its words typed back
import { ENTRY_WORDS } from '../../lib/deleteWords';

type Rule = { rule_id: string; name: string; factor: number };
type Times = { methods: Method[]; asr_rules: Rule[]; calculated: string; reminders: string; not_calculable: string;
  choice: string; confirmed: string; delivered?: string };
type Deed = { entry_id: string; day: string; words: string };
type Deeds = { deeds: Deed[]; never: string; kept_here: boolean; sign_in: string | null };
type Topic = { topic_id: string; topic: string; scholar: string; awaiting?: string };
type Dua = { dua_id: string; arabic: string; english?: string | null; source: string; reference: string; credit: string;
  link: string; awaiting?: string };
type Duas = { topics: Topic[]; ayat: { reference: string; ref: string }[]; said: string; quoted: string; duas: Dua[];
  duas_said: string; drafts?: { topic: string; band: string; withheld_because: string }[]; dua_topics?: Topic[];
  english_said?: string | null; dua_drafts?: { topic: string; band: string; withheld_because: string }[] };
type Guidance = { topics: string[]; texts: { guidance_id: string; text: string; approved?: string }[]; said: string;
  drafts?: { text: string; band: string; withheld_because: string }[] };

const head = 'text-xs font-semibold text-accent-2';
const small = 'text-xs text-ink-muted leading-relaxed';
const field = 'max-w-full bg-surface border border-strong rounded px-2 py-1 text-xs text-ink';
const act = 'text-xs font-bold text-accent underline disabled:text-ink-muted disabled:no-underline';
const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));
export const NAMES: Record<Prayer, string> = { fajr: 'Fajr', sunrise: 'Sunrise', dhuhr: 'Dhuhr', asr: 'Asr', maghrib: 'Maghrib', isha: 'Isha' };

export const Worship: React.FC<{ signedIn: boolean }> = ({ signedIn }) => {
  const [times, setTimes] = useState<Times | null>(null);
  const [deeds, setDeeds] = useState<Deeds | null>(null);
  const [duas, setDuas] = useState<Duas | null>(null);
  const [guidance, setGuidance] = useState<Guidance | null>(null);
  const [held, setHeld] = useState<Record<string, string>>({});
  const [methodId, setMethodId] = useState('');
  const [deleting, setDeleting] = useState<string | null>(null);   // G58 (FU-2703)
  const [ruleId, setRuleId] = useState('standard');
  const [lat, setLat] = useState('');
  const [lng, setLng] = useState('');
  const [offset, setOffset] = useState('');
  const [shown, setShown] = useState<{ day: string; method: string; times: Record<Prayer, string | null> } | null>(null);
  const [placeSaid, setPlaceSaid] = useState('');
  const [remind, setRemind] = useState(false);
  const [reminder, setReminder] = useState('');
  const [day, setDay] = useState('');
  const [words, setWords] = useState('');
  const [topicId, setTopicId] = useState('');
  const [duaTopic, setDuaTopic] = useState('');
  const [topic, setTopic] = useState('');
  const [msg, setMsg] = useState('');
  const signIn = useRef(0);

  const load = useCallback(() => {
    const at = signIn.current;
    const take = <T,>(url: string, set: (x: T | null) => void, key: string) => apiJson<T>(url)
      .then(x => { if (at === signIn.current) { set(x); setHeld(h => ({ ...h, [key]: '' })); } })
      .catch(e => { if (at === signIn.current) { set(null); setHeld(h => ({ ...h, [key]: said(e) })); } });
    void take<Times>('/api/v1/qep/worship/prayer-times', setTimes, 'times');
    void take<Deeds>('/api/v1/qep/worship/deeds', setDeeds, 'deeds');
    const duaQuery = [topicId ? `topic_id=${encodeURIComponent(topicId)}` : '', duaTopic ? `dua_topic=${encodeURIComponent(duaTopic)}` : '']
      .filter(Boolean).join('&');
    void take<Duas>(`/api/v1/qep/worship/duas${duaQuery ? `?${duaQuery}` : ''}`, setDuas, 'duas');
    void take<Guidance>(`/api/v1/qep/worship/guidance${topic ? `?topic=${encodeURIComponent(topic)}` : ''}`, setGuidance, 'guidance');
  }, [topicId, duaTopic, topic]);
  useEffect(() => { if (signedIn) load(); }, [signedIn, load]);
  //  a sign-out drops everything shown or typed, the place among it, and stops the reminders
  useEffect(() => {
    if (signedIn) return;
    signIn.current += 1;
    setTimes(null); setDeeds(null); setDuas(null); setDuaTopic(''); setGuidance(null); setHeld({}); setLat(''); setLng(''); setOffset('');
    setShown(null); setRemind(false); setReminder(''); setDay(''); setWords(''); setMsg(''); setPlaceSaid('');
  }, [signedIn]);

  //  the times, calculated on this device only
  const work = () => {
    setPlaceSaid('');
    const m = times?.methods.find(x => x.method_id === methodId);
    const rule = times?.asr_rules.find(r => r.rule_id === ruleId);
    if (!m || !rule) { setPlaceSaid('Choose a method and an Asr rule.'); return; }
    const place = readPlace(lat, lng, offset);
    if (typeof place === 'string') { setPlaceSaid(place); return; }
    const now = new Date();
    const t = calculate(now.getFullYear(), now.getMonth() + 1, now.getDate(), place, m, rule.factor);
    const out = {} as Record<Prayer, string | null>;
    for (const p of PRAYERS) out[p] = clock(t[p]);
    setShown({ day: now.toDateString(), method: `${m.name}; Asr by ${rule.name}`, times: out });
  };
  //  reminders on this page while it is open, only when turned on: the next time today, by the device's clock
  useEffect(() => {
    if (!remind || !shown) return;
    const tick = () => {
      const now = new Date();
      const hm = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
      const due = PRAYERS.find(p => p !== 'sunrise' && shown.times[p] === hm);
      if (due) setReminder(`It is the time of ${NAMES[due]} (${shown.method}, calculated on this device).`);
    };
    tick();
    const id = window.setInterval(tick, 30_000);
    return () => window.clearInterval(id);
  }, [remind, shown]);

  const send = async (url: string, method: 'POST' | 'DELETE', body?: object) => {
    setMsg('');
    const at = signIn.current;
    try {
      const r = await apiJson<{ said?: string }>(url, { method, body });
      if (at !== signIn.current) return false;
      setMsg(r.said ?? ''); load(); return true;
    } catch (e) { if (at === signIn.current) setMsg(said(e)); return false; }
  };

  if (!signedIn) return null;
  const published = times?.methods.find(m => m.method_id === methodId)?.published;
  return (
    <section data-testid="qep-worship" aria-labelledby="qep-worship-head" className="space-y-3 p-2 rounded border border-subtle">
      <HoldMark id="H52 H53 H54" />
      <h3 id="qep-worship-head" className={head}>Worship tools and guidance</h3>
      {times?.delivered && <p data-testid="worship-delivered" className={small}>{times.delivered}</p>}

      <div data-testid="worship-prayer-times" className="space-y-1">
        <h4 className="text-xs font-bold text-ink">Prayer times</h4>
        {held.times && <p data-testid="worship-times-held" className={small}>{held.times}</p>}
        {times && (
          <>
            <p data-testid="worship-on-device" className={small}>{times.calculated}</p>
            <p className={small}>{times.choice} {times.confirmed}</p>
            <form className="flex flex-wrap gap-2 items-end" onSubmit={e => { e.preventDefault(); work(); }}>
              <label className={`${small} max-w-full`}>Method{' '}
                <select data-testid="worship-method" value={methodId} onChange={e => setMethodId(e.target.value)} className={field}>
                  <option value="">choose a method</option>
                  {times.methods.map(m => <option key={m.method_id} value={m.method_id}>{m.name}</option>)}
                </select>
              </label>
              <label className={`${small} max-w-full`}>Asr{' '}
                <select data-testid="worship-asr" value={ruleId} onChange={e => setRuleId(e.target.value)} className={field}>
                  {times.asr_rules.map(r => <option key={r.rule_id} value={r.rule_id}>{r.name}</option>)}
                </select>
              </label>
              <label className={small}>Latitude <input data-testid="worship-lat" value={lat} onChange={e => setLat(e.target.value)} inputMode="decimal" autoComplete="off" className={`${field} w-20`} /></label>
              <label className={small}>Longitude <input data-testid="worship-lng" value={lng} onChange={e => setLng(e.target.value)} inputMode="decimal" autoComplete="off" className={`${field} w-20`} /></label>
              <label className={small}>Clock offset from UTC (hours) <input data-testid="worship-offset" value={offset} onChange={e => setOffset(e.target.value)} inputMode="decimal" autoComplete="off" className={`${field} w-16`} /></label>
              <button type="submit" data-testid="worship-calculate" className={act}>Calculate on this device</button>
            </form>
            {/* G158 (FU-2857): the figures read so far, beside ours; none of them is used in the calculation */}
            {published && (
              <div data-testid="worship-published" className={small}>
                <p>Published figures read so far, beside this platform&rsquo;s{published.said ? `: ${published.said}` : ''}.</p>
                <ul>
                  {published.read.map(f => (
                    <li key={`${f.whose} ${f.applies}`}>{f.applies}: {[f.fajr_angle !== undefined ? `Fajr ${f.fajr_angle} degrees` : '',
                      f.isha_angle !== undefined ? `Isha ${f.isha_angle} degrees` : '',
                      f.isha_minutes !== undefined ? `Isha ${f.isha_minutes} minutes after Maghrib` : ''].filter(Boolean).join(', ')} ({f.whose}, read on {f.read_on} by {f.read_by}): {f.said}</li>
                  ))}
                </ul>
              </div>
            )}
            {placeSaid && <p role="alert" data-testid="worship-place-said" className={small}>{placeSaid}</p>}
            {shown && (
              <div data-testid="worship-times">
                <p className={small}>{shown.day}: {shown.method}</p>
                <ul>
                  {PRAYERS.map(p => (
                    <li key={p} data-testid={`worship-time-${p}`} className="text-xs text-ink">
                      {NAMES[p]}: {shown.times[p] ?? times.not_calculable}
                    </li>
                  ))}
                </ul>
                <label className={small}>
                  <input type="checkbox" data-testid="worship-remind" checked={remind} onChange={e => { setRemind(e.target.checked); setReminder(''); }} /> {times.reminders}
                </label>
                {reminder && <p role="status" data-testid="worship-reminder" className="text-xs text-ink">{reminder}</p>}
              </div>
            )}
          </>
        )}
      </div>

      <div data-testid="worship-deeds" className="space-y-1">
        <h4 className="text-xs font-bold text-ink">Your deeds log</h4>
        {held.deeds && <p data-testid="worship-deeds-held" className={small}>{held.deeds}</p>}
        {deeds && (
          <>
            <p data-testid="worship-deeds-never" className={small}>{deeds.never}</p>
            {!deeds.kept_here && <p data-testid="worship-sign-in" className={small}>{deeds.sign_in}</p>}
            {deeds.kept_here && (
              <form className="flex flex-wrap gap-2 items-end" onSubmit={e => { e.preventDefault(); void send('/api/v1/qep/worship/deeds', 'POST', { day, words }).then(ok => { if (ok) setWords(''); }); }}>
                <label className={small}>Day <input type="date" data-testid="deed-day" value={day} onChange={e => setDay(e.target.value)} className={field} /></label>
                <label className={`${small} flex-1`}>Your words <input data-testid="deed-words" value={words} maxLength={500} onChange={e => setWords(e.target.value)} className={`${field} w-full`} /></label>
                <button type="submit" data-testid="deed-keep" disabled={!day || !words.trim()} className={act}>Keep privately</button>
              </form>
            )}
            <ul>
              {deeds.deeds.map(d => (
                <li key={d.entry_id} data-testid="deed-entry" className="text-xs text-ink">
                  <span className="text-ink-muted">{d.day}</span> {d.words}{' '}
                  <button type="button" data-testid="deed-delete" className={act} onClick={() => setDeleting(d.entry_id)}>Delete</button>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>

      <div data-testid="worship-duas" className="space-y-1">
        <h4 className="text-xs font-bold text-ink">Duas and ayat by topic</h4>
        {held.duas && <p data-testid="worship-duas-held" className={small}>{held.duas}</p>}
        {duas && (
          <>
            <p data-testid="worship-duas-said" className={small}>{duas.said}</p>
            {duas.topics.length > 0 && (
              <select data-testid="worship-topic" value={topicId} onChange={e => setTopicId(e.target.value)} className={field} aria-label="Topic">
                <option value="">choose a topic</option>
                {duas.topics.map(t => <option key={t.topic_id} value={t.topic_id}>{t.topic} ({t.scholar})</option>)}
              </select>
            )}
            {duas.ayat.length > 0 && <p className={small}>{duas.quoted}</p>}
            {duas.ayat.map(a => <QuotedText key={a.ref} text={a.reference} className="text-xs text-ink" />)}
            <p data-testid="worship-duas-source" className={small}>{duas.duas_said}</p>
            {(duas.dua_topics ?? []).length > 0 && (
              <select data-testid="worship-dua-topic" value={duaTopic} onChange={e => setDuaTopic(e.target.value)} className={field} aria-label="Topic of duas">
                <option value="">choose a topic of duas</option>
                {(duas.dua_topics ?? []).map(t => <option key={t.topic_id} value={t.topic_id}>{t.topic}{t.scholar ? ` (${t.scholar})` : ''}{t.awaiting ? `, ${t.awaiting}` : ''}</option>)}
              </select>
            )}
            {duas.english_said && duas.duas.length > 0 && <p data-testid="worship-duas-english" className={small}>{duas.english_said}</p>}
            {duas.duas.map(d => (
              <div key={d.dua_id} data-testid="worship-dua">
                {d.awaiting && <p data-testid="worship-dua-awaiting" className="text-xs font-bold text-ink">{d.awaiting}</p>}
                <ArabicLabel passage={d.reference} what="The Arabic of the dua" where=" (from its licensed source)" />
                <p lang="ar" dir="rtl" aria-hidden="true" className="font-arabic text-ink">{d.arabic}</p>
                {d.english && <p data-testid="worship-dua-english" lang="en" className={small}>{d.english}</p>}
                <p data-testid="worship-dua-credit" className={small}>{d.reference}, from <a href={d.link} target="_blank" rel="noopener noreferrer" className="text-accent underline">{d.credit}</a></p>
              </div>
            ))}
            {duas.drafts && duas.drafts.map((d, i) => <p key={i} className={small}><span className="font-bold text-ink">{d.band}</span>: {d.topic} ({d.withheld_because})</p>)}
            {(duas.dua_drafts ?? []).map((d, i) => <p key={`dd${i}`} className={small}><span className="font-bold text-ink">{d.band}</span>: {d.topic} ({d.withheld_because})</p>)}
          </>
        )}
      </div>

      <div data-testid="worship-guidance" className="space-y-1">
        <h4 className="text-xs font-bold text-ink">Rights and relationships guidance</h4>
        {held.guidance && <p data-testid="worship-guidance-held" className={small}>{held.guidance}</p>}
        {guidance && (
          <>
            <p data-testid="worship-guidance-said" className={small}>{guidance.said}</p>
            {guidance.topics.length > 0 && (
              <select data-testid="worship-guidance-topic" value={topic} onChange={e => setTopic(e.target.value)} className={field} aria-label="Guidance topic">
                <option value="">choose a topic</option>
                {guidance.topics.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
            )}
            {guidance.texts.map(g => <p key={g.guidance_id} data-testid="worship-guidance-text" className="text-xs text-ink">{g.text} <span className="text-ink-muted">({g.approved})</span></p>)}
            {guidance.drafts && guidance.drafts.map((d, i) => <p key={i} className={small}><span className="font-bold text-ink">{d.band}</span>: {d.text} ({d.withheld_because})</p>)}
          </>
        )}
      </div>
      {deleting && (
        <AskPerson question="Delete this entry of your deeds log?" kind="confirmation"
          options={[
            { id: 'delete', label: 'Delete it', differs: 'this entry is removed from this platform',
              undo: 'it cannot be undone: nothing is kept to restore it' },
            { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
          ]}
          typeBack={{ optionId: 'delete', text: ENTRY_WORDS, label: `Type "${ENTRY_WORDS}" to delete it` }}
          onChoose={id => { const at = deleting; setDeleting(null); if (id === 'delete') void send(`/api/v1/qep/worship/deeds/${encodeURIComponent(at)}?confirm=${encodeURIComponent(ENTRY_WORDS)}`, 'DELETE'); }} />
      )}
      {msg && <p role="status" data-testid="worship-msg" className={small}>{msg}</p>}
    </section>
  );
};
