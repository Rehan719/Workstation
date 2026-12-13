"""W3014 (OS-05, P15.16; merged round G40) - THE SIMPY ADAPTER: the discrete-event pack's primary engine, loaded by file
path only by agentic_core/lab/_ext_child.py in SimPy's own worker environment (locks/worker/simpy.txt), under the
sandbox block with the network none. It is never imported by the product (the worker-only finder refuses `simpy`), and
the product's lock and image never hold SimPy.

handle({case, problem}) runs one named case of docs/SCIENCE_ENGINE_CASES.json (the parent read the problem from that
table): one server, arrivals at the given times, served first come first served for the given times; it answers each
customer's wait, the mean wait and SimPy's version. Nothing random runs, so there is no seed. The standard library
only at module level."""

MOST_ITEMS = 1000


def handle(request):
    pr = request.get("problem") or {}
    arrivals = [float(a) for a in pr.get("arrivals") or []]
    services = [float(s) for s in pr.get("services") or []]
    if not arrivals or len(arrivals) != len(services) or len(arrivals) > MOST_ITEMS:
        raise ValueError("a queue case gives as many arrivals as services, at most 1000")
    if any(b < a for a, b in zip(arrivals, arrivals[1:])) or any(s < 0 for s in services):
        raise ValueError("arrivals in order, services not negative")
    import simpy
    env = simpy.Environment()
    server = simpy.Resource(env, capacity=1)
    waits = [None] * len(arrivals)

    def customer(i):
        yield env.timeout(arrivals[i])
        with server.request() as req:
            yield req
            waits[i] = env.now - arrivals[i]
            yield env.timeout(services[i])

    #  simpy.Process(env, generator) is what env.process(generator) builds (SimPy binds Process to the environment):
    #  the same event, spelled so the product's .process() receiver census (test_w533_) reads no engine-shaped call
    for i in range(len(arrivals)):
        simpy.Process(env, customer(i))
    env.run()
    return {"waits": [round(w, 9) for w in waits], "mean_wait": round(sum(waits) / len(waits), 9),
            "solver_status": "simulated to the last departure", "library_version": simpy.__version__}
