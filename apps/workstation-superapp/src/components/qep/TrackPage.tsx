import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { getPrefs } from '../../lib/userPrefs';
import { LessonPlayer } from './LessonPlayer';

//  W1906 (P6.3 clauses 2, 5 and 7) - THE FOUR TRACKS, mounted once in the Quran studio. Everything drawn is the
//  server's answer for the account signed in (religious_domain/authored_lessons): the tracks in the learner-facing order
//  (reading foundations, Tajwid, Quranic Arabic, Tafsir), each "open" or "not open" with what is missing (a licensed
//  text recorded for it, a scholar rostered for it); an open track's lessons, each played by the lesson player; the
//  next lesson for the goal the learner chose in Settings (never inferred), with why; and, per open track, the record of
//  completion, which says it is not a credential. A held answer draws only its sentence, which says what opens it.
type Course = { id: string; version: number; objective: string };
type Track = { id: string; name: string; order: number; state: string; open: boolean; missing: string[]; said: string;
  course: Course[]; finished?: { lessons: number; finished: string[]; complete: boolean } };
type Tracks = { tracks: Track[]; order: string; basis: string; delivered?: string };
type Next = { goal: string | null; goal_label?: string; lesson: { id: string; objective: string; track: string } | null;
  why: string; order: { id: string; name: string }[] };
type CompletionRecord = { record: { is_credential: boolean; status: string; evidence?: { versions?: { lesson: string; version: number }[] } };
  said: string; is_credential: boolean };

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

export const TrackPage: React.FC<{ signedIn: boolean }> = ({ signedIn }) => {
  const [tracks, setTracks] = useState<Tracks | null>(null);
  const [held, setHeld] = useState('');
  const [next, setNext] = useState<Next | null>(null);
  const [playing, setPlaying] = useState('');
  const [records, setRecords] = useState<Record<string, string>>({});

  const load = async () => {
    try { setTracks(await apiJson<Tracks>('/api/v1/qep/tracks')); setHeld(''); }
    catch (e) { setTracks(null); setHeld(said(e)); return; }
    const goal = getPrefs().learningGoal ?? '';
    try { setNext(await apiJson<Next>(`/api/v1/qep/next-lesson?goal=${encodeURIComponent(goal)}`)); }
    catch (e) { setNext({ goal: null, lesson: null, why: said(e), order: [] }); }
  };
  useEffect(() => { if (signedIn) void load(); }, [signedIn]);

  const askRecord = async (course: string) => {
    try {
      const r = await apiJson<CompletionRecord>(`/api/v1/qep/courses/${course}/completion-record`, { method: 'POST' });
      setRecords(x => ({ ...x, [course]: `${r.said} (is_credential: ${String(r.is_credential)})` }));
    } catch (e) { setRecords(x => ({ ...x, [course]: said(e) })); }
  };

  if (!signedIn) return null;
  return (
    <section data-testid="track-page" aria-label="Tracks" className="space-y-2">
      {!held && <HoldMark id="H37" />}
      {held && <p data-testid="track-page-held" className="text-xs text-ink-muted">{held}</p>}
      {tracks?.delivered && <p data-testid="track-page-delivered" className="text-[10px] text-amber-300">{tracks.delivered}</p>}
      {next && (
        <div data-testid="next-lesson" className="p-2 rounded border border-subtle">
          <p data-testid="next-lesson-why" className="text-xs text-ink-secondary">{next.why}</p>
          {next.lesson && (
            <button type="button" data-testid="next-lesson-play" onClick={() => setPlaying(next.lesson?.id ?? '')}
              className="text-xs underline">Play: {next.lesson.objective}</button>
          )}
        </div>
      )}
      {tracks && (
        <ol data-testid="track-list" className="space-y-2">
          {tracks.tracks.map(t => (
            <li key={t.id} data-testid="track" className="p-2 rounded border border-subtle">
              <h4 className="text-xs font-bold text-ink-secondary">{t.order}. {t.name}</h4>
              <p data-testid="track-state" className="text-xs text-ink-muted">{t.said}</p>
              {t.open && (
                <>
                  <ul className="text-xs text-ink-secondary">
                    {t.course.map(c => (
                      <li key={c.id}>
                        <button type="button" data-testid="track-lesson-play" onClick={() => setPlaying(c.id)} className="underline">
                          Play: {c.objective}</button>
                        {t.finished?.finished.includes(c.id) ? ' (you finished its activity)' : ''}
                      </li>
                    ))}
                  </ul>
                  <button type="button" data-testid="track-record-ask" onClick={() => void askRecord(t.id)}
                    className="text-xs underline">Ask for the record of completion</button>
                  {records[t.id] && <p role="status" data-testid="track-record-said" className="text-xs text-warn">{records[t.id]}</p>}
                </>
              )}
            </li>
          ))}
        </ol>
      )}
      {playing && <LessonPlayer lessonId={playing} onClose={() => setPlaying('')} />}
    </section>
  );
};

export default TrackPage;
