import React, { useEffect, useState } from 'react';
import { apiJson } from '../../lib/api';
import { whoami } from '../../lib/auth';
import type { UserPrefs } from '../../lib/userPrefs';

//  W1906 (P6.3 clause 5) - THE LEARNER'S STATED GOAL, in Settings, for the accounts the tracks' hold opens for (the
//  server's answer: GET /api/v1/qep/learning-goals answers the fixed list, or the held sentence, when this draws
//  nothing). The goal is chosen from that fixed list, never inferred, and saved with the preferences by Settings' own
//  Save preferences (W1700's check first); the next-lesson suggestion is asked with it and says why.
type Goal = { id: string; label: string; tracks: string[] };

export const LearningGoalSetting: React.FC<{ prefs: UserPrefs; update: (patch: Partial<UserPrefs>) => void }> = ({ prefs, update }) => {
  const [goals, setGoals] = useState<Goal[] | null>(null);
  useEffect(() => {
    let live = true;
    //  the hold opens only for a signed-in account (agentic_core/holds.py: never with sign-in off, never signed out),
    //  so the list is asked only of a signed-in session: Settings, which everyone opens, sends no request the hold
    //  can only refuse
    whoami().then(w => (w.mode === 'authenticated' ? apiJson<{ goals: Goal[] }>('/api/v1/qep/learning-goals') : null))
      .then(r => { if (live) setGoals(r ? r.goals : null); })
      //  the held answer (or a read that failed) draws no goal control: Settings is whole without it
      .catch(() => { if (live) setGoals(null); });
    return () => { live = false; };
  }, []);
  if (!goals) return null;
  return (
    <div data-testid="learning-goal-setting" className="pt-2 border-t border-slate-800/60">
      <label htmlFor="pref-learning-goal" className="text-[9px] font-black uppercase tracking-widest text-slate-500">
        Your learning goal (the Quran platform's next-lesson suggestion)</label>
      <select id="pref-learning-goal" data-testid="pref-learning-goal" value={prefs.learningGoal ?? ''}
        onChange={e => update({ learningGoal: e.target.value || undefined })}
        className="block w-full mt-1.5 text-xs bg-slate-900 border border-slate-800 rounded-lg text-slate-300 px-3 py-2.5">
        <option value="">No goal stated</option>
        {goals.map(g => <option key={g.id} value={g.id}>{g.label} ({g.tracks.join(', then ')})</option>)}
      </select>
      <p className="text-[10px] text-slate-600 mt-1">Chosen by you from this list; nothing is inferred from what you do.</p>
    </div>
  );
};

export default LearningGoalSetting;
