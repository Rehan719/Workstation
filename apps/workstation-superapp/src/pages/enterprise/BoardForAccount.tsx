import React from 'react';
import { BoardOfDirectors } from './BoardOfDirectors';
import { useIdentity } from '../../lib/useIdentity';   // who is signed in, from the session
import { seesAdminPages } from '../../lib/roles';

//  W2407 first-impression pass (2026-12-05; the page audit's B4) - THE BOARD IS THE ADMINISTRATOR'S. Every route under
//  /api/v1/board answers only an administrator (require_admin, app_mvp.py); the Board tab asked four of them for any
//  account and drew three red banners. It is drawn once the session says an administrator (or sign-in off, the one
//  person); any other account is told whose it is, and nothing under /api/v1/board is asked
export const BoardForAccount: React.FC = () => {
  const identity = useIdentity();
  if (!identity) return <p data-testid="board-reading" className="text-xs text-slate-500">Reading the session…</p>;
  if (seesAdminPages(identity)) return <BoardOfDirectors />;
  return (
    <div data-testid="board-administrators" className="p-8 rounded-2xl border border-slate-800 space-y-2">
      <h2 className="text-lg font-black text-white uppercase tracking-tight">The Board is the administrator's</h2>
      <p className="text-xs text-slate-400 font-bold leading-relaxed">
        The Board's charter, its status, the changes waiting for its ratification and the Chief's instructions are
        read and set by the platform's administrator alone, so nothing of the Board is shown to this account.
      </p>
    </div>
  );
};
