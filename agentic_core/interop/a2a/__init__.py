"""Phase 17's A2A (Agent2Agent 1.0), merged round G26: AP-07 (W3306; P17.7) and AP-08 (W3307; P17.8).

  types.py      the core types, written here from the published 1.0 shapes (decision C17: no protocol library in
                the product's lock), bounded; every message also checked against the vendored schema (its
                references resolved inside the file) and for the members the published shapes require (G93).
  jsonrpc.py    the JSON-RPC 2.0 binding: a parser, one Call per request; unknown methods never run.
  http_json.py  the HTTP+JSON binding: the same Call, from the path. gRPC is not built.
  card.py       this platform's Agent Card from the fabric's registrations the coverage matrix allows outward (none
                until AP-34), internal only; a peer's card read as fenced peer_material.
  server.py     the A2A server on G13's listener app: mounted only while A2A_LISTEN is exactly "true" (off), every
                route signed (peer_checked) and @admitted, one dispatcher authorising after parsing.
  tasks.py      a peer's task: a proposal that waits for a person's root delegation bound to its digest; one peer,
                one entity; kept as peer_material, never echoed, never to a model.
  entities.py   G42 (AP-11, W3310; P17.11): each entity's internal card, and one entity's task to another of this
                instance, in-process through the one admission order's entity lane, only under an agreement (off).
Importing this package imports nothing."""
