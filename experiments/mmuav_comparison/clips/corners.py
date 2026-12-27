import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
from pathlib import Path
import numpy as np
from mmuav_eval.clip import Clip
O=Path('D:/mmuav_work/outputs/20261224-1525_compare_40')
for name,cam,s,st,g in(('B','rgb','0335',1421,2),('D','ir','0335',101,1),('C','ir','0408',881,1)):
    c=Clip(O,cam,s,st,g); H=360 if cam=='rgb' else 512; W=640; stops={e['frame'] for e in c.events}
    F=range(c.start,c.end+1)
    main={}; every={}
    for f in F:
        mark=f-(f-1)%20
        ids={t:{c.res[t][0][g].get(m) for m in(mark,mark+20)}-{None} for t in c.tr}
        M=[b[1:] for t in c.tr for b in c.tracks[t].get(f,[]) if b[0] in ids[t]]; A=[b[1:] for t in c.tr for b in c.tracks[t].get(f,[])]
        L=[b for b in c.gt.get(f,[])] if (f-1)%20==0 else []
        main[f]=M+[b[1:] for b in L if b[0]==g]; every[f]=A+[b[1:] for b in L]
    miss=[f for f in F if not main[f]]
    P=np.array([c.view[f] for f in F]); d=np.linalg.norm(np.diff(P,axis=0),axis=1)
    print(f'== {name} drone centre x {P[:,0].min():.0f}-{P[:,0].max():.0f} y {P[:,1].min():.0f}-{P[:,1].max():.0f}; per-frame move median {np.median(d):.1f}, 95% {np.percentile(d,95):.1f}, max {d.max():.1f} px; moves >8 px: {(d>8).sum()}; frames without a box {len(miss)}')
    print('   largest moves at',[(int(F[i+1]),round(float(d[i]),1)) for i in np.argsort(d)[::-1][:10]])
    for w,h in((192,144),(160,120),(128,96)):
        for k,(x0,y0) in {'TL':(8,8),'TR':(W-w-8,8),'BL':(8,H-h-8),'BR':(W-w-8,H-h-8)}.items():
            hit=lambda b,p,q=0:b[0]-p<x0+w and b[0]+b[2]+p>x0 and b[1]-p-q<y0+h and b[1]+b[3]+p>y0
            m=[f for f in F if any(hit(b,3) for b in main[f])]; t=[f for f in F if any(hit(b,3,16) for b in main[f])]; a=[f for f in F if any(hit(b,3,16) for b in every[f])]
            ci=[f for f in stops if hit((c.view[f][0]-26,c.view[f][1]-26,52,52),3)]
            print(f'   {w}x{h} {k}: drone/boxes {len(m)}, with ID number {len(t)}, any drone {len(a)}, red circle {len(ci)}',(m[:3]+['..']+m[-3:]) if m else '')
