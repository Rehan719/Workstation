"""W3322 (AP-23; P17.22; merged round G27) - THE ACP CLIENT: Workstation drives Agent Client Protocol (version 1)
agents over their stdio, each inside OS-03a's box, started by OS-03b's adapter kit (transport `acp`).

  session.py    JSON-RPC over the agent's stdio: initialize (version 1 only; 2 refused), session/new, session/prompt,
                session/cancel; session/update mapped onto AG-UI events (AP-14) for the page; every request the agent
                makes is answered by policy, never by a model; a barred class never sent to a hosted agent
  fs_policy.py  fs/read_text_file inside the copy or the work folder (never .env, a data root or a kept module) and
                fs/write_text_file in the work folder only (never the agent's own adapter or a protected path)
  terminal.py   terminal/* only as a command of agentic_core/sandbox/commands.json, run inside the box
  cascade.py    the engineering cascade's ACP legs: ATS, labs, QMS and Change Control commissions (N03-N08) reach an
                agent through a session; each run recorded with the environment verifier's verdict; none promoted

Nothing here listens, sets a switch, sends anything outside the box, approves, pushes or promotes."""
