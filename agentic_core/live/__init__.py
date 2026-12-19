"""THE DOMAIN-NEUTRAL LIVE CORE (P9.8 clause 1, seam 22; built by W2213, merged round G17 (R08), the first of W1916 and
W2213 to start; the vision's live sessions (W1916) reuse it).

rooms.py - one process's live rooms: who has joined (opaque peer ids, never shown as account ids), the signalling
mailboxes that carry a browser's offer, answer and host candidates to another browser, the mesh cap, the children's
safeguard, and the connectivity counts. It carries NO MEDIA: media goes browser to browser on the platform's own network
with host candidates only; there is no relay, no media server, no STUN or TURN server (ICE_SERVERS is empty), so
nothing here or in a browser that follows it contacts an outside host. It knows nothing of organisations, meetings or
religion: a room is a key the caller gives (its domain and its id) and the caller's own gate decides who may join.

Merged round G52 (W1916, W1917; P6.8; FU-2718) adds the room's own parts, each in this process only and ending with
the room: screen.py (who is sharing a screen; the screen itself goes browser to browser), whiteboard.py (the whiteboard
and shared materials), captions.py (in-session chat and captions typed by people), breakout.py (breakout rooms that
never mix scopes), and share_routes.py (one set of screen and whiteboard routes each domain mounts behind its own gate).
They are imported here so each registers with the rooms' close, leave and forget hooks whichever module is used first.
"""
from agentic_core.live import breakout, captions, rooms, screen, whiteboard  # noqa: E402,F401
