import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
from pathlib import Path
import numpy as np
from mmuav_eval.clip import Clip
O=Path('D:/mmuav_work/outputs/20261224-1525_compare_40')
for name,cam,s,st,g in(('B','rgb','0335',1421,2),('D','ir','0335',101,1),('C','ir','0408',881,1)):
    c=Clip(O,cam,s,st,g); p=c.positions(); v=np.array([c.view[f] for f in range(c.start,c.end+1)]); hh=360 if cam=='rgb' else 512
    x0=np.clip(v[:,0]-32,0,640-64); y0=np.clip(v[:,1]-24,0,hh-48); acc=lambda q:np.linalg.norm(np.diff(q,2,axis=0),axis=1); ed=np.stack([x0,y0],1)
    out=(p[:,0]-p[:,2]/2<x0)|(p[:,0]+p[:,2]/2>x0+64)|(p[:,1]-p[:,3]/2<y0)|(p[:,1]+p[:,3]/2>y0+48)
    print(name,c.choice['corner'],c.inset,'covered',len(c.choice['covered_frames']),'circles',c.choice['red_circles'],'any box',c.choice['any_box_frames'],'| change of speed, px/frame: drone max',round(acc(p[:,:2]).max(),2),'zoom view max',round(acc(ed).max(),2),'| zoom speed max',round(np.linalg.norm(np.diff(ed,axis=0),axis=1).max(),2),'| drone partly outside the zoom on',[c.start+int(i) for i in np.where(out)[0]])
