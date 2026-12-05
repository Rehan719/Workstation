"""ATS's home: the platform's autonomous technical support as an actor (P8, W2101 onward).

agentic_core/support stays the service desk (a person's tickets, their answers and confirmations). This package is
the actor that will one day look after the platform itself, and the first thing built for it is how it is STOPPED and
what it may do:

  mode.py    the ATS mode (OFF / OBSERVE / PROPOSE / ACT_LOW), read from the platform's suspension record
             (organism_suspension.json, scopes "ats" and "loop"); the stop, which needs no approval and reads nothing of
             Change Control; require(), which every ATS action calls before it starts and between its steps; and the
             one applier Change Control calls to raise the mode (a security_change the Board ratified).
  fence.py   the modules ATS and the service desk never import: the simulated "self-repair" classes.
  __main__   `python -m agentic_core.ops stop [--reason TEXT]` and `python -m agentic_core.ops status`, the Owner's
             commands on the machine.

Nothing here raises its own mode, approves a change or edits a permission or a hold.
"""
