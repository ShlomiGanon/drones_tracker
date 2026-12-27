import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
from pathlib import Path
import numpy as np, mmuav_eval.clip as m
O=Path('D:/mmuav_work/outputs/20261224-1525_compare_40')
for name,cam,s,st,g in(('B','rgb','0335',1421,2),('D','ir','0335',101,1),('C','ir','0408',881,1)):
    c=m.Clip(O,cam,s,st,g); p=c.positions(); hh=360 if cam=='rgb' else 512; a=lambda q:np.linalg.norm(np.diff(q,2,axis=0),axis=1)
    print(name,'drone itself: change of speed 95%/max',round(np.percentile(a(p[:,:2]),95),2),round(a(p[:,:2]).max(),2))
    for pull in(.03,.1,.3,1,3):
        m.PULL=pull; v=np.array(list(c.zoom_path().values())); x0,y0=v[:,0]-32,v[:,1]-24
        off=p[:,1]-v[:,1]; cut=(p[:,1]-p[:,3]/2-13<y0).sum(); out=((p[:,0]-p[:,2]/2<x0)|(p[:,0]+p[:,2]/2>x0+64)|(p[:,1]-p[:,3]/2<y0-.01)|(p[:,1]+p[:,3]/2>y0+48)).sum()
        print('  pull',pull,'view change of speed 95%/max',round(np.percentile(a(v),95),2),round(a(v).max(),2),'| drone below middle by',round(off.min(),1),'to',round(off.max(),1),'sideways up to',round(np.abs(p[:,0]-v[:,0]).max(),1),'| number cut on',cut,'frames, drone cut on',out)
