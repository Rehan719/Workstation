"""THE AGENT ADAPTER KIT (merged round G27: OS-03b W3010, OS-03c W3011; P15.14, P15.20; AP-23's rider W3322).

  kit.py            the agents (the framework, the open ACP agent and the three hosted coding-agent clients), one
                    switch each (AGENT_<NAME>, off), the pinned programs (locks/worker/agents.json), the hosted
                    providers' admission (docs/PERMITTED_USE.json, admission false), the configuration refused unless
                    it points at the stub, and the box every agent runs in (OS-03a's namespace layer)
  stub_endpoint.py  the stub local endpoint: an OpenAI-compatible stand-in replaying recorded answers on the box's own
                    loopback (standard library only: it runs inside the box)
  boxed_launch.py   the box's launcher: the stub first, then the agent (standard library only)

Nothing here calls a model, sets a switch, fetches a program or reaches anything outside the box's loopback."""
