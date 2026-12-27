import json,time
from pathlib import Path
R=['KalmanFilter_OFF','Association1_OFF','Association3_OFF']; S=Path('D:/mmuav_work/temp/watch_last.txt'); last=int(S.read_text()) if S.exists() else 0; bad=0
while True:
    try: P=[json.loads(Path(f'D:/mmuav_work/ablation_work/{r}/progress.json').read_text()) for r in R]
    except Exception: time.sleep(3); continue
    d=sum(p['done'] for p in P); n=sum(p['total'] for p in P); pc=100*d/n; f=sum(len(p['failures']) for p in P)
    if int(pc)//10>last or f>bad:
        last=int(pc)//10; bad=f; S.write_text(str(last)); print(f"New runs {pc:.0f}%, about {max(p['seconds_left'] or 0 for p in P)/60:.0f} min left. "+", ".join(f"{r.split('_')[0]} {p['sequences_done']}/121" for r,p in zip(R,P))+f", {f} failures",flush=True)
    if d>=n or f>10: break
    time.sleep(4)
