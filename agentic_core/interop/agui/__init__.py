"""Phase 17's AG-UI (the Agent-User Interaction protocol 1.0), merged round G21: AP-14 (W3313; P17.14), AP-15 (W3314;
P17.15: the app's client, apps/workstation-superapp/src/lib/agui.ts) and AP-18 (W3317; P17.17).

  events.py   the event families, written here (decision C17: no protocol library in the product's lock); a reasoning
              event is never emitted; state deltas held to S-4's rules.
  log.py      the durable per-run log, kept for ONE owner (data/agui/<owner>/<run_id>.jsonl): bounded, swept after 30
              days, removed whole by a person's erasure.
  adapter.py  the one call every streaming route answers through (the pages' form, or AG-UI with ids, the log,
              Last-Event-ID replay and a snapshot on a gap); the platform's routes to read, stop and re-check a run;
              interrupts decided only by a person through W2111 (agui.interrupt).
  remote.py   the AG-UI endpoint for an outside frontend on G13's listener app: mounted only while AGUI_LISTEN is
              exactly "true" (off), loopback only, every route signed and @admitted; a run only under the peer's
              delegation; client tools refused, only the newest user message taken.
Importing this package imports nothing."""
