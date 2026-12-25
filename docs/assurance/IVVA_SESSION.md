# The IVVA verification session (G119b, P18.12 part 2; FU-3207)

The Owner's decision 7 of 24 Dec 2026: IVVA asks for a separate verification session as a request the Owner starts.
It never starts one by itself, and a session never verifies work it built.

1. **The request.** The Owner starts an IVVA request (`POST /api/v1/ivva/start`, kind `request`). It names what to check
   (the registered checks or the slices), the exact commit (40 hexadecimal characters) and a packet of tracked files.
   The packet carries requirements and their ACCEPT clauses only. A packet that lists an answer file (a calibration's
   answer key or holdout) or a completion claim (builders' notes, blinds, reviews, the register, the plan's generated
   status, a fidelity run's verdicts) is refused. A trigger never files a request.
2. **Preparation.** The Owner's worker prepares the request on a development machine. It records the packet's digest
   and the digests of the sessions that built the work, read from the trailers of the commit and of the last commit
   to touch each packet file. Only digests are kept. If the request names the builder's session as its verifier, it
   is refused. If the builders cannot be read, no session may be recorded for it.
3. **The session.** The Owner starts a separate session on a read-only copy of the named commit. That session has no
   plan notes, reviews or builder notes, and only the request's packet. It runs the named checks, seals its record and
   returns the record's sha256 digest. The Owner then records the start
   (`python -m agentic_core.ivva.worker session-started <run> <session id>`). That record is refused when the session is
   one that built the work, and refused under an IVVA run, a service identity or a machine.
4. **The return.** The sealed record is taken back by its digest (`ivva.ingest`). Its class is kept only when its record
   kind may carry it. An outcome below E4 says "not independently verified". IVVA records evidence and decides nothing.
