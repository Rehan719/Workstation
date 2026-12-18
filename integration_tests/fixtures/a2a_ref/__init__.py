"""W3308-W3312 (AP-09, AP-10, AP-13; merged round G32) - a HAND-WRITTEN STAND-IN for the official a2a-sdk samples.

NOT THE SDK. The official SDK samples run only in their own worker environment (locks/worker/a2a.txt), which the
Owner's sitting installs (FU-2768); until then these stand-ins, written here from the published A2A 1.0 shapes, play
the reference peer in tests: standin_server.py a sample server, standin_client.py a sample client. Both are driven
in-process (an httpx WSGI transport, a Starlette test client): nothing binds a socket or connects anywhere."""
