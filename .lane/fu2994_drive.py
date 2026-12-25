"""drive.py BASE_URL OUT LABEL SCRIPTS: the instrument (scripts/release_caps_measure.py, imported unchanged), and before it
the plan's two reads asked by four callers at once of the server just started, /health asked meanwhile."""
import concurrent.futures as cf,pathlib,statistics,sys
base,out,label,scripts=sys.argv[1:5]
sys.path.insert(0,scripts)
import release_caps_measure as rcm
rcm.REQUEST_TIMEOUT[0]=120.0
left=[]; plain=rcm._http_get(base)
def get(p):
    s,t=plain(p)
    if s is None: left.append(p)
    return s,t
def together(path,n=4):
    with cf.ThreadPoolExecutor(n) as pool:
        asked=[pool.submit(get,path) for _ in range(n)]; health=[]
        while True:
            health.append(get('/health'))
            if not cf.wait(asked,timeout=.5).not_done: break
        got=[f.result() for f in asked]
    return {"route":path,"callers":n,"statuses":[s for s,_ in got],"seconds":sorted(round(t,4) for _,t in got),
            "health_meanwhile":{"asked":len(health),"answered":sum(1 for s,_ in health if rcm._answered(s)),
            "seconds_median":round(statistics.median(t for _,t in health),4),"seconds_max":round(max(t for _,t in health),4)}}
pacing=rcm.settled_then(get,rcm.pacing_between(rcm._http_pacing(base)),needed=lambda:bool(left))
first=[together('/api/v1/plan/followups'),together('/api/v1/plan')]
rec=rcm.measure(get,lambda:None,pacing,rounds=5)
rec["signed_in"]=False; rec["request_timeout_s"]=120.0
rec["held_said"]=label; rec["first_read_together"]=first
rcm.write_record(rec,pathlib.Path(out))
