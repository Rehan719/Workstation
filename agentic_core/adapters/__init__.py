"""ADAPTERS TO THINGS THE PLATFORM DOES NOT OWN, RUN OFFLINE ON RECORDED FIXTURES (merged round G39).

  recorded.py  THE ONE RECORDED-FIXTURE ADAPTER KIT (integration I12 of rounds v2): the recording format, the replay
               transport that answers only what was recorded, the two allowed wordings of a fixture's basis, the
               synthetic marker and the screen that refuses a person's record. OS-07a's separate-service kit is its
               first user; MCP-E01's connector kit (merged round G23, not built yet) is to reuse it, never a second kit
  service.py   THE SEPARATE-SERVICE KIT (OS-07a, W3016; P15.18): an outside AGPL or GPL application is a separate
               process reached over HTTP on a loopback address only, behind its own protected switch SERVICE_<NAME>,
               off; nothing of its code is imported, linked, copied or installed here
  twenty.py    the CRM adapter (OS-07c, W3018): synthetic contacts only; no path under the product's Enterprise
               licence is ever called
  agents/      THE AGENT ADAPTER KIT (merged round G27: OS-03b W3010, OS-03c W3011, AP-23's rider): coding agents run
               only inside OS-03a's box against a stub local endpoint, one switch each (AGENT_<NAME>), off; the hosted
               providers' rows admission false; the programs pinned by the Owner's sitting (1)
  erpnext.py   the ERP adapter (OS-07d, W3019): a synthetic company only, its figures checked against the native
               ledger's own reading (the incumbent), never cut over
  processor_sandbox.py  a payment processor's test API (merged round G97, AP-28, W3327): hand-written stand-ins only,
               under an explicit test key, behind PROCESSOR_SANDBOX, off; no route calls it and no money moves

Nothing here calls a model, sets a switch, sends anything anywhere but a loopback address behind a switch that is off,
or deletes anything. Every licence of an outside product stays outside this tree (service.LICENCE_BOUNDARY)."""
