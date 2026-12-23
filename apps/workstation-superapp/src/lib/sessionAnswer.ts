// G62b (FU-2256, P2.40) - THE SESSION ANSWER THE CHILD-MODE GATE READ, for what it draws. The gate (components/
// ChildModeGate) reads GET /auth/me's body (through lib/auth.ts sessionBody) before it draws the app; the review band
// inside it read the same answer again once the app was drawn. The gate now hands its answer down here, so the band
// reads it and asks nothing. undefined = the gate read nothing (no token held: the app drawn at once), and the band
// reads the session itself, through whoami's one shared read.
import { createContext } from 'react';

export const SessionAnswer = createContext<unknown>(undefined);
