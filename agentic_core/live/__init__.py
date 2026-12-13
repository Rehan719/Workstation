"""THE DOMAIN-NEUTRAL LIVE CORE (P9.8 clause 1, seam 22; built by W2213, merged round G17 (R08), the first of W1916 and
W2213 to start; the vision's live sessions (W1916) reuse it).

rooms.py - one process's live rooms: who has joined (opaque peer ids, never shown as account ids), the signalling
mailboxes that carry a browser's offer, answer and host candidates to another browser, the mesh cap, the children's
safeguard, and the connectivity counts. It carries NO MEDIA: media goes browser to browser on the platform's own network
with host candidates only; there is no relay, no media server, no STUN or TURN server (ICE_SERVERS is empty), so
nothing here or in a browser that follows it contacts an outside host. It knows nothing of organisations, meetings or
religion: a room is a key the caller gives (its domain and its id) and the caller's own gate decides who may join.
"""
