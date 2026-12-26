// G185 (FU-3513) - the one choice to keep the pages opened last (lib/recents.ts). Off until the person turns it on.
import React, { useEffect, useState } from 'react';
import { forgetRecents } from '../lib/recents';
import { getPrefs, setPrefs } from '../lib/userPrefs';

export const KeepRecents: React.FC = () => {
  const [on, setOn] = useState(() => getPrefs().keepRecents === true);
  useEffect(() => {
    const read = () => setOn(getPrefs().keepRecents === true);
    window.addEventListener('ws:user-prefs', read);
    return () => window.removeEventListener('ws:user-prefs', read);
  }, []);
  const choose = (keep: boolean) => {
    setPrefs({ ...getPrefs(), keepRecents: keep });
    if (!keep) forgetRecents();
    setOn(getPrefs().keepRecents === true);
  };
  return (
    <label className="flex items-start gap-3 text-sm text-ink">
      <input type="checkbox" data-testid="keep-recents" checked={on} onChange={e => choose(e.target.checked)}
        className="mt-1 h-4 w-4 shrink-0 accent-accent" />
      <span>Keep the names of the pages I opened last, and show them first in Find a page.
        <span className="block text-xs text-ink-muted">Off until you choose it. Turning it off removes the list.</span></span>
    </label>
  );
};
