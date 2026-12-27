// G168 (FU-3060; AP-22, P17.21) - THE TASKS OUTSIDE PARTIES SENT, FOR THE PERSON THEY WAIT FOR, AND THE VIEW EACH CARRIES.
//
// GET /api/v1/a2ui/arrivals names the person's own tasks in the platform's words only. While receiving work from outside
// is switched off (it is, until the Owner switches it on) nothing is drawn. A view is asked for only when the person
// presses for it, is checked by the server at that moment, and is drawn by OutsideView alone: inside a frame with no
// script, form, address or session, under this page's own words saying who sent it. Its one acting button files the
// person's approval first and is decided in Change Control. It is never mounted on a trusted page (OutsideView refuses there).
import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { apiJson, errorMessage } from '../../lib/api';
import { TARGET } from './A2UISurface';
import { OutsideView, type OutsideArrival } from './OutsideView';

export interface OutsideTask {
  task_id: string; peer: string; entity: string | null; made_at: string | null; waits: boolean; said: string;
  carries_view: boolean;
}
interface Tasks { on: boolean; said: string; total: number; tasks: OutsideTask[] }

const small = 'text-xs text-ink-muted leading-relaxed';
const LINK = `${TARGET} text-xs font-bold text-accent underline`;

const Task = ({ task }: { task: OutsideTask }) => {
  const navigate = useNavigate();
  const [arrival, setArrival] = useState<OutsideArrival | null>(null);
  const [said, setSaid] = useState('');
  const base = `/api/v1/a2ui/arrivals/${encodeURIComponent(task.task_id)}`;

  const show = () => {
    setSaid('');
    apiJson<{ arrival: OutsideArrival | null }>(base)
      .then(r => { setArrival(r.arrival); if (!r.arrival) setSaid('It carries no view.'); })
      .catch(e => { setArrival(null); setSaid(errorMessage(e)); });
  };
  const act = (action: string) => {
    setSaid('');
    apiJson<{ said: string }>(`${base}/action`, { method: 'POST', body: { action } })
      .then(r => setSaid(r.said)).catch(e => setSaid(errorMessage(e)));
  };

  return (
    <li className="rounded-xl border border-subtle bg-overlay p-3 space-y-2" data-testid="outside-task">
      <p className="text-xs text-ink break-words">
        From the outside party <code>{task.peer}</code>{task.entity ? <>, for your entity <code>{task.entity}</code></> : null}
        {task.made_at ? `, received ${task.made_at}` : ''}.
      </p>
      <p className={small} data-testid="outside-task-said">{task.said}</p>
      <div className="flex flex-wrap gap-3">
        {task.waits && <Link to="/change-control" className={LINK}>Decide it in Change Control</Link>}
        {task.carries_view && (arrival
          ? <button type="button" className={LINK} onClick={() => setArrival(null)}>Close the view</button>
          : <button type="button" className={LINK} onClick={show}>Show the view it sent</button>)}
      </div>
      {arrival && <OutsideView arrival={arrival} onOpen={navigate} onAct={act} />}
      {said && <p role="status" className={small} data-testid="outside-task-answer">{said}</p>}
    </li>
  );
};

export const OutsideTasks: React.FC = () => {
  const [tasks, setTasks] = useState<Tasks | null>(null);
  const [unread, setUnread] = useState('');
  useEffect(() => {
    //  review of G168: a sign-in or a sign-out in this tab takes the last person's tasks, and any view they opened, off
    //  the screen at once, and an answer to the last person's reading never lands after it (another tab's is App's)
    let asked = 0;
    const read = () => {
      const n = ++asked;
      setTasks(null); setUnread('');
      apiJson<Tasks>('/api/v1/a2ui/arrivals')
        .then(t => { if (n === asked) setTasks(t); }).catch(e => { if (n === asked) setUnread(errorMessage(e)); });
    };
    read();
    window.addEventListener('ws:identity', read);
    return () => { asked = -1; window.removeEventListener('ws:identity', read); };
  }, []);

  if (unread) return <p role="status" className={small} data-testid="outside-tasks-unread">Work from outside parties could not be read: {unread}</p>;
  if (!tasks || !tasks.on) return null;
  return (
    <section aria-labelledby="outside-tasks-h" data-testid="outside-tasks">
      <h2 id="outside-tasks-h" className="text-xs font-semibold text-accent-2">Work from outside parties</h2>
      <p className={small} data-testid="outside-tasks-said">{tasks.said}</p>
      {tasks.total > tasks.tasks.length && <p className={small}>{tasks.tasks.length} of {tasks.total} are listed: each sender's newest.</p>}
      <ul className="mt-2 space-y-2">{tasks.tasks.map(t => <Task key={t.task_id} task={t} />)}</ul>
    </section>
  );
};

export default OutsideTasks;
