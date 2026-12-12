import React from 'react';
import { useStore } from '@workstation/shared';

export const RealmSelector = () => {
  const { currentRealm, setCurrentRealm } = useStore();

  const realms = ['UNIFIED', 'LEARNER', 'DEVELOPER', 'ENTERPRISE', 'SCHOLAR'] as const;

  return (
    <div className="flex gap-4 p-2 rounded-2xl bg-overlay/80 border border-subtle w-fit backdrop-blur-xl">
      {realms.map((realm) => (
        <button
          key={realm}
          onClick={() => setCurrentRealm(realm)}
          className={`px-5 py-2.5 rounded-xl text-xs font-semibold transition-all ${
            currentRealm === realm
              ? 'bg-accent text-accent-ink shadow-xl shadow-aura/20'
              : 'text-ink-muted hover:text-ink-secondary hover:bg-surface'
          }`}
        >
          {realm}
        </button>
      ))}
    </div>
  );
};
