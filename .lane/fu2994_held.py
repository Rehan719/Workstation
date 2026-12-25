"""held.py TREE PORT OUT LABEL: uvicorn over TREE held to a 25% duty cycle (SIGCONT 25 ms, SIGSTOP 75 ms), then the instrument."""
import os,signal,subprocess,sys,threading,time,urllib.request
tree,port,out,label,inst=sys.argv[1],int(sys.argv[2]),sys.argv[3],sys.argv[4],sys.argv[5]
d=out+'.data'; os.makedirs(d,exist_ok=True)
env={**os.environ,'AI_DISABLE_LOCAL':'1','DATA_DIR':d,'WORKSTATION_DATA_DIR':d,'WORKSTATION_UEG_PATH':d+'/ueg.jsonl','PROJECTS_DIR':d+'/p','SYNTHESIS_OUTPUT_DIR':d+'/s','PROPOSALS_DIR':d+'/r','PYTHONDONTWRITEBYTECODE':'1'}
env.pop('GATEWAY_RPM',None)
p=subprocess.Popen([sys.executable,'-m','uvicorn','agentic_core.app_mvp:app','--host','127.0.0.1','--port',str(port),'--log-level','warning'],cwd=tree,env=env,start_new_session=True,stdout=open(out+'.log','w'),stderr=subprocess.STDOUT)
base=f'http://127.0.0.1:{port}'
stop=threading.Event()
try:
    for _ in range(240):
        try: urllib.request.urlopen(base+'/health',timeout=2).read(); break
        except Exception: time.sleep(.5)
    else: raise SystemExit('no boot')
    tk=os.sysconf('SC_CLK_TCK'); cpu=lambda:sum(map(int,open(f'/proc/{p.pid}/stat').read().rsplit(')',1)[1].split()[11:15]))/tk
    c0,t0=cpu(),time.time()
    def duty():
        while not stop.is_set():
            os.killpg(p.pid,signal.SIGCONT); time.sleep(.025)
            os.killpg(p.pid,signal.SIGSTOP); time.sleep(.075)
        os.killpg(p.pid,signal.SIGCONT)
    th=threading.Thread(target=duty); th.start()
    r=subprocess.run([sys.executable,os.path.dirname(__file__)+'/drive.py',base,out,label,inst])
    c1,t1=cpu(),time.time(); stop.set(); th.join()
    hwm=[l for l in open(f'/proc/{p.pid}/status') if l.startswith('VmHWM')]
    print(label[:40],'rc',r.returncode,'wall',round(t1-t0,1),'cpu',round(c1-c0,1),'share',round((c1-c0)/(t1-t0),3),hwm)
finally:
    stop.set(); time.sleep(.2)
    try: os.killpg(p.pid,signal.SIGCONT); os.killpg(p.pid,signal.SIGKILL)
    except ProcessLookupError: pass
