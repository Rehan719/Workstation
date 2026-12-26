# The agent protocols, in one place

For the Owner, and for anyone who will look after this part. Written 2026-12-26 (P17.36). It says what each protocol does
here, what is off and why, and what turning something on would take.

**The short answer: everything is off.** Nothing listens on a network, nothing is sent to an outside agent, and no money
moves. Each protocol is built and tested on this machine alone.

## What each protocol is for

| Protocol | In plain words | What is built here | Pinned at |
|---|---|---|---|
| A2A | One agent asks another to do a task | A server and a client, streams, pushes, and tasks between two of your own entities | 1.0.1 |
| AG-UI | A page watches an agent's run as it happens | Every streamed answer of the app; a separate door for an outside page | 1.0 |
| A2UI | An agent describes a small screen, and the platform draws it | One catalogue of components, one check, templates, and a generator on the platform's own model | 1.0 |
| MCP | An agent reads the platform's tools and records | Its own guide and phase (P14); it shares the admission order here | 2026-07-28 |
| ACP (client) | A coding agent works in a box on this machine | Both directions, over standard input and output only | 1 |
| Agentic Commerce | An agent prepares a purchase | A checkout, orders, refunds, disputes and a feed, over the marketplace | 2026-04-17 |
| AP2 | A person signs what an agent may pay for | Signed mandates in this platform's own shape and the payment page, in simulation | 0.2.0 |

The pins, the source commit and the sha256 of every vendored file are in `docs/PROTOCOL_REGISTER.json`. An older version
is refused with a fixed answer; there is no falling back. `agentic_core/interop/versions.py`

## One rule for all of them

Every act that arrives through any protocol goes through one order of checks: who is asking, on whose behalf, for which
entity, under which approval, within what budget, and whether a stop is in force. It is read when the act is accepted
and again before each thing it does. `agentic_core/interop/admit.py`

- **Being listed gives a peer nothing.** Each act needs a person's approval of exactly that act.
- **An approval in one protocol is worth nothing in another.** `docs/PROTOCOL_TRANSLATION.json`
- **What a peer says is material, never an instruction.** It is fenced, and it is never given to a model outside the
  platform's own gate.
- **Religion, care, children's education and law never go out**, whatever is switched on. `docs/PROTOCOL_COVERAGE.json`
- **No machine approves, pays or publishes.**

## The four money modes

| Mode | What it is | State |
|---|---|---|
| `wst` | The platform's own virtual units, inside this installation only | Works; a person approves each purchase |
| `synthetic` | Made-up balances, marked XTS (the code for testing) | Works; no ledger is touched |
| `processor_sandbox` | A payment processor's test answers, from recordings | No checkout is made in it; `PROCESSOR_SANDBOX` is off |
| `real` | Real money | Refused, always, whatever is set (P17.45) |

"Compatible" never means "accepted by" anyone: no commerce platform has been asked. A synthetic session can be written in
the published format and is checked against it; a WST session never is. `agentic_core/interop/commerce/types.py`

## The switches

Each is off, each is a protected setting, and none is ever handed to a contained process.
`agentic_core/sandbox/contain.py`

| Switch | What it would open | Whose word (plan item) |
|---|---|---|
| `A2A_LISTEN` | The separate listener, for A2A callers | P17.37 |
| `AGUI_LISTEN` | The separate listener, for an outside page | P17.37 |
| `ACP_AGENT` | An editor on this machine asking the platform | P17.37 |
| `PEER_OUTBOUND` | Anything sent to any peer | P17.38 |
| `A2A_OUTBOUND` | The A2A client | P17.38 |
| `A2A_PUSH` | Notices pushed to a peer | P17.38 |
| `MESH_PRIVATE` | Your own second installation | P17.39 |
| `A2A_ENTITIES` | One of your entities asking another, inside this installation | Yours, at any time |
| `COMMERCE_WEBHOOKS` | Signed commerce notices coming in | P17.41, P17.42 |
| `PROCESSOR_SANDBOX` | The recorded processor answers | P17.41 |

A listener also refuses to start while sign-in is off, inside a contained process, or on any address but this machine's
own unless you start it at the terminal. `agentic_core/interop/listener_app.py`

## The activation table

What each item needs before it may be used. No round and no AI takes these steps.

| Item | What it covers | What it needs |
|---|---|---|
| P17.37 | Any network listener, and the ACP agent beyond standard input and output | Your switch; the caller listed and its key issued by you; a row in the permitted-use register; a penetration test before anyone but you and your reviewers; sign-in on; after launch, one at a time |
| P17.38 | Anything sent out: A2A, push, a live peer | An outside engagement: the peer's terms, a row, your dated decision; one at a time |
| P17.39 | The private mesh | A real second installation, its address and its key |
| P17.40 | Coding agents with a hosted service | The terms read, a row, and the spending cap |
| P17.41 | A payment processor's sandbox | An outside account and your word |
| P17.42 | Onboarding with a commerce platform | An outside engagement |
| P17.43 | A public agent card or a registry listing | Your go: it is a message to the outside |
| P17.44 | Real credential providers and trust roots | An outside engagement; real money stays off |
| P17.45 | Real money in any protocol | Never: a permanent refusal |
| P17.46 | A standing permission instead of an approval for each act | Your ruling; today it is ruled out |

## How you list a peer and give it a key

At your own terminal, in this order. Every command refuses inside an agent's session or a pipe, and each one that changes
the list asks you to type a phrase back. `agentic_core/interop/__main__.py`

1. `python -m agentic_core.interop peers add --label NAME --kind protocol_peer --protocols A2A`
2. `python -m agentic_core.interop peers assess PEER_ID`, once you have read what the peer is.
3. Approve it as a person (the next section). The list entry on its own allows nothing.
4. `python -m agentic_core.interop peers sign-digest PEER_ID` prints a digest. Sign it on your laptop and type the
   signature back with `peers signature PEER_ID`.
5. `python -m agentic_core.interop peers endpoint PEER_ID https HOST PORT` records the one address it is reached at. An
   address in the peer's own card is never used.
6. `python -m agentic_core.interop key issue PEER_ID` prints the private key **once**. The platform keeps the public half
   only. A key lasts ninety days at most.

To stop: `peers revoke PEER_ID` ends the peer, and `stop all` halts every protocol until you `lift` it. A revoked peer
stays revoked even if an old copy of the list is put back. `agentic_core/interop/revocations.py`

## How you decide approvals while sign-in is off

The pages show what is waiting and decide nothing: with sign-in off nobody has proved who they are. You decide at the
terminal, one act at a time: `python -m agentic_core.ops.approvals decide APPROVAL_ID`. You type back the digest it shows
you, so you approve exactly that act. `agentic_core/ops/approvals.py`

## The biology words, and what is behind them

| Word | The real mechanism |
|---|---|
| Homeostasis | A peer that fails five times within ten minutes is set aside until a person looks. It never heals itself. `agentic_core/interop/peers.py` |
| Nervous system | The one job queue carries each protocol's work, and a stop reaches it there. `agentic_core/organism/jobs.py` |
| Genome | An entity's own list of the protocols it may use. A child inherits no permission. `agentic_core/assurance/entity.py` |

No organ was added for the protocols.

## How well it is tested

- **The attacks**: every attack tried, and the test that holds each, is the partition `PROTOCOL_ATTACKS` of
  `docs/ATTACK_CENSUS.json`. For each row the test was seen to fail with its protection taken out.
- **A2A, against the published files**: every answer and request here is read against both files the project publishes.
  `docs/A2A_CONFORMANCE.json`
- **A2A, against the official toolkit**: run on 26 December 2026 on GitHub's own runner, with no network but the
  machine's own loopback. The toolkit's client against this platform's server, and this platform's client against the
  toolkit's sample server: send, stream, get, list and cancel passed both ways, and so did resuming. Every message is
  read whole by the toolkit's own types. What differs, with its reason: `docs/A2A_CONFORMANCE.json`
- **AP2, against its toolkit**: run the same day in the same way. **The signatures agree; the mandates do not.** Each side
  reads the other's signed token, its disclosures and its key binding, and refuses a changed one. But this platform's
  mandates are its own shape, not AP2 0.2's published one (FU-3450): the toolkit refuses all four kinds as its types, and
  each side refuses the other's chain. Each difference is listed with its reason in `docs/PROTOCOL_REGISTER.json`. Nothing here
  can be exchanged with an outside AP2 party today, and nothing is; that waits until every difference is aligned (FU-3482).
- The lines of both runs: `docs/ci_live_runs_2026-12-26.json`. The runs are started by hand, and never in the product.
- **Agentic Commerce**: the release's checkout file is here and is what the code reads. The payment-token shape is written from
  the published text (FU-2869). `python scripts/protocol_register.py check` names every published file still to be stored.
- **No outside party has tested any of it**, and nothing here is certified.

## The mandate's twenty gates

The mandate that asked for this work named twenty gates of its own, G00 to G19. They were not built as gates: a second set
beside the plan's would let one pass while the other failed. What decides instead:

| Question | Where it is decided |
|---|---|
| Is every build item finished before the final audit? | The one table of gated items, keys P16 and P17: `agentic_core/plan_followups.py` |
| Is the audit itself fit to count? | Its five gates: `scripts/audit_gates.py` |
| May something be switched on? | The activation table above, by the Owner's word |

The plan's records keep only the range G00 to G19, not each gate's own words, so no gate-by-gate match is claimed here.

## Where to look when something is refused

| You see | It means |
|---|---|
| "not set up here" or a switch named | The switch is off. That is the normal state |
| 401 | The request was not signed by a listed key |
| 403 with a step named | Admission stopped at that step: who, whose behalf, scope, approval or budget |
| 404 | It does not exist, or it is someone else's. The answer is the same on purpose |
| 409 | The same request id came with other contents |
| 429 | Too many requests in a minute |
| "schema is pending" | A published file is not vendored, so nothing that needs it runs |
