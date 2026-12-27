# Runs OGAA OFF and ADFM OFF from start to scores and saves the finished files to F:\saved at every 10%. The same command continues a stopped run.
#   python run_ogaa_adfm.py            everything: 40 sequences, partial scores, the other 81, final scores
#   python run_ogaa_adfm.py backup "text"   one backup now
import hashlib,json,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
D=Path('D:/mmuav_work'); F=Path('F:/saved'); W=D/'ablation_work'; O=D/'outputs/20261224-2038_ablation_121'; C=D/'drones_tracker'; N=D/'notes'
RUNS=('OGAA_OFF','ADFM_OFF'); STATE=N/'ogaa_adfm_state.json'; LOG=W/'OGAA_ADFM_run.log'; BRANCH='feature/mmuav-comparison'; WORKERS=4
CMD='cd /d D:\\mmuav_work\\drones_tracker && .venv\\Scripts\\python.exe experiments\\mmuav_comparison\\ablation\\run_ogaa_adfm.py'
sha=lambda b: hashlib.sha256(b).hexdigest()
now=lambda: time.strftime('%d %b %Y %H:%M')
S=json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {'copied':{},'done':[],'problems':[],'last_good':'none yet','status':'','next':'','finished':False}
def store(): STATE.write_text(json.dumps(S,indent=1),encoding='utf-8')
def progress():
    p=W/'progress_OGAA_ADFM.json'
    for _ in range(20):
        try: return json.loads(p.read_text())
        except Exception:
            if not p.exists(): break
            time.sleep(.2)
    return {'percent':0,'seconds_left':None,'failures':[],'sequences_done':0}
def seqs(root,r,c):   # sequences with detections and both track files
    a=[{p.stem.removesuffix('_'+c) for p in (root/r/'detections').glob(f'*_{c}.npz')}]+[{p.stem for p in (root/r/'tracker'/k/c).glob('*.txt')} for k in('tracks_full','tracks_scored')]
    return set.intersection(*a)
def files():          # only complete files: a sequence counts when its marker exists for both runs
    ok=set.intersection(*({p.stem for p in (W/r/'done').glob('*.json')} for r in RUNS)); out=[]
    for r in RUNS:
        out+=[W/r/'config.json',W/r/'tracker/all_events.csv']
        for s in sorted(ok): out+=[W/r/f'done/{s}.json']+[W/r/x for c in('rgb','ir') for x in(f'detections/{s}_{c}.npz',f'tracker/tracks_full/{c}/{s}.txt',f'tracker/tracks_scored/{c}/{s}.txt')]
        out+=[O/r/x for x in('config.json','SCORES.md','summary.csv','per_sequence.csv')]
    out+=[LOG,W/'progress_OGAA_ADFM.json',O/'runs_OGAA_ADFM.json',O/'scores_OGAA_ADFM.json',O/'checks/ogaa_adfm_off.txt']
    if (O/'scores_OGAA_ADFM.json').exists(): out+=[O/'ABLATION.md',O/'ABLATION.csv']
    return ok,[p for p in out if p.exists()]
def put(src,rel):     # returns (new or changed, bytes, good)
    b=src.read_bytes(); h=sha(b); dst=F/rel
    if S['copied'].get(rel)==h: return rel,h,0,True
    for _ in range(2):
        try:
            dst.parent.mkdir(parents=True,exist_ok=True); dst.write_bytes(b)
            if sha(dst.read_bytes())==h: return rel,h,len(b),True
        except OSError: time.sleep(2)
    return rel,h,len(b),False
def bundle():
    g=lambda *x: subprocess.run(['git','-C',str(C),*x],capture_output=True,text=True)
    head=g('rev-parse',BRANCH).stdout.strip(); n=g('rev-list','--count',f'origin/{BRANCH}..{BRANCH}').stdout.strip(); f=D/'temp/new_commits.bundle'
    if n=='0': return None
    if S.get('bundle')!=head or not f.exists():
        r=g('bundle','create',str(f),f'origin/{BRANCH}..{BRANCH}')
        if r.returncode: raise RuntimeError('bundle: '+r.stderr)
        S['bundle']=head
    return f
def page():
    p=progress(); m='\n'
    t=[f"# Progress: MMA-SORT with OGAA OFF and with ADFM OFF\n\n**{'FINISHED' if S['finished'] else 'NOT FINISHED'}**\n","| | |\n| --- | --- |",f"| Status | {S['status']} |",f"| Percent | {p['percent']}% |"]
    for r in RUNS: t.append(f"| {r}, sequences on F: | "+', '.join(f"{n} {len(seqs(F/'ablation_work',r,c))} of 121" for c,n in(('rgb','colour'),('ir','thermal')))+' |')
    t+=[f"| Last good backup | {S['last_good']} |",'','Both runs are switched off at inference, not retrained.','','## What was done','',*(f'- {x}' for x in S['done']),'','## Problems','',*([f'- {x}' for x in S['problems']] or ['None so far.']),'','## How to continue','',S['next'],'']
    b=m.join(t).encode(); (F/'PROGRESS.md').write_bytes(b); return (F/'PROGRESS.md').read_bytes()==b
def backup(what):
    t=time.time()
    try:
        ok,todo=files(); jobs=[(p,p.relative_to(D).as_posix()) for p in todo]; b=bundle()
        if b: jobs.append((b,'code_not_pushed/new_commits.bundle'))
        with ThreadPoolExecutor(12) as x: res=list(x.map(lambda j:put(*j),jobs))
        new=[r for r in res if r[2]]; bad=[r[0] for r in res if not r[3]]
        for rel,h,_,good in res:
            if good: S['copied'][rel]=h
        count={(r,c):len(seqs(F/'ablation_work',r,c)) for r in RUNS for c in('rgb','ir')}
        wrong=[f'{r} {c}: {n} on F:, {len(ok)} on D:' for (r,c),n in count.items() if n!=len(ok)]
        text=f"{len(new)} files, {sum(r[2] for r in new)/1e6:.1f} MB"
        if bad or wrong: raise RuntimeError(f"{len(bad)} files not correct after two tries {bad[:3]}; {wrong}")
        S['last_good']=now(); S['done'].append(f"{now()}: backup {what}: {text}, all read back from F: and correct (SHA256); {len(ok)} finished sequences for each run and camera, the same as on D:"); msg=f'backup OK ({text})'
    except Exception as e:
        S['problems'].append(f'{now()}: backup {what} FAILED: {e}. It is tried again at the next backup.'); msg=f'BACKUP PROBLEM: {e}'
    store()
    try:
        if not page(): msg+='; PROGRESS.md is not correct on F:'
    except OSError as e: msg+=f'; PROGRESS.md could not be written: {e}'
    return msg+f', {time.time()-t:.0f} s'
def call(*x,log=LOG):
    with open(log,'a',encoding='utf-8') as f:
        f.write(f"\n=== {now()} {' '.join(x)}\n"); f.flush()
        return subprocess.Popen([str(C/'.venv/Scripts/python.exe'),'-m','mmuav_eval.ablation_network',*x],cwd=C,stdout=f,stderr=subprocess.STDOUT)
def stage(first):
    seen=set(progress()['failures'])
    for attempt in range(3):
        p=call('run','--work',str(W),'--first',str(first),'--workers',str(WORKERS))
        while True:
            code=p.poll(); q=progress(); ten=int(q['percent']//10)*10
            S['status']=f"Step 3: running, first {first} sequences of the list"
            if ten>S.get('ten',0):
                S['ten']=ten; m=backup(f'at {ten}%'); left=q['seconds_left']
                print(f"{q['percent']:.0f}% | {q['sequences_done']} of 121 sequences | about {(left or 0)/3600:.1f} h left | failures: {len(q['failures'])} | {m}",flush=True)
            for n in set(q['failures'])-seen: seen.add(n); S['problems'].append(f'{now()}: sequence {n} failed, it is tried again'); print(f'FAILED sequence {n}, see {LOG}',flush=True)
            if code is not None: break
            time.sleep(5)
        if code==0: return
        S['problems'].append(f'{now()}: the run ended with code {code} (try {attempt+1} of 3)'); store(); print(f'run ended with code {code}, try {attempt+1} of 3',flush=True); seen=set()
    S['status']='STOPPED: the run failed three times'; print(backup('after a failure')); sys.exit('STOPPED: the run failed three times')
def main():
    S['next']=f'Run this again; finished sequences are skipped:\n\n```\n{CMD}\n```\n\nIf D: is lost: restore the code with `code_not_pushed/new_commits.bundle` (needs commit d010a72 from GitHub), get the weights and images as in `outputs/README.txt`, copy `ablation_work` back and run the same command.'
    if len(sys.argv)>1: print(backup(sys.argv[2])); return
    stage(40)
    if not S.get('part'):
        if call('score','--work',str(W),'--out',str(O),'--first','40','--workers','4').wait(): S['problems'].append(f'{now()}: scoring of the 40 sequences failed, see the log'); print('SCORING OF THE 40 FAILED',flush=True)
        else: S['part']=True
        S['status']='Step 3: 40 of 121 sequences scored (partial)'; print('40 SEQUENCES FINISHED AND SCORED (partial, 40 of 121) |',backup('with the partial scores, 40 of 121'),flush=True)
    stage(121)
    code=call('score','--work',str(W),'--out',str(O),'--first','121','--workers','14','--six',str(D/'temp/ablation_six'),'--check',str(N/'ogaa_adfm_check.txt')).wait()
    if code: S['problems'].append(f'{now()}: final scoring failed, see the log')
    S['status']='Step 4: '+('final scoring FAILED' if code else 'all 121 sequences scored; the final check of F: is still to do'); S['next']='Remaining: the text of ABLATION.md, README and SHA256SUMS on F:, and the final check of all files on F:.'
    print(f'ALL SEQUENCES FINISHED, final scoring code {code} |',backup('with the final scores'),flush=True)
if __name__=='__main__': main()
