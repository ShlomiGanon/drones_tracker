import sys,time,os,subprocess
from pathlib import Path
R='D:/mmuav_work/temp/resume'; cmd=[sys.executable,'-m','mmuav_eval.cli','track','--tracker','mmasort','--out',R,'--fixed-list','1','--workers','1']
f=lambda c:Path(R)/f'mmasort/tracks_scored/{c}/0793.txt'
p=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); t=time.time()
while not any(f(c).exists() for c in('rgb','ir')) and time.time()-t<90: time.sleep(.05)
time.sleep(1.5); subprocess.run(['taskkill','/F','/T','/PID',str(p.pid)],capture_output=True)
done=[c for c in('rgb','ir') if f(c).exists()]; m={c:f(c).stat().st_mtime_ns for c in done}; print('finished when stopped:',done)
r=subprocess.run(cmd,capture_output=True,text=True); print(r.stdout.strip().splitlines()[-1])
print('finished file untouched:',all(f(c).stat().st_mtime_ns==m[c] for c in done))
for c in('rgb','ir'): print(c,'same as uninterrupted run:',f(c).read_bytes()==Path(f'D:/mmuav_work/outputs/20261224-1525_compare_40/mmasort/tracks_scored/{c}/0793.txt').read_bytes())
