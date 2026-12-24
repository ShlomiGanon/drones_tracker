"""Compare decoded video frames with the exact picture drawn for the expected source frame and for its neighbours."""
import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
from pathlib import Path
import cv2,numpy as np
from mmuav_eval.clip import Clip
O=Path('D:/mmuav_work/outputs/20261224-1715_compare_121')
for n,cam,s,a,bad in(('G_rgb_0062','rgb','0062',1081,[144]),('H_ir_0921','ir','0921',1,[385,392,417])):
    c=Clip(O,cam,s,a,1); stops=sorted({e['frame'] for e in c.events}); order=[]
    for f in range(c.start,c.end+1): order+=[f]+[f]*(30 if f in stops else 0)
    assert len(order)==450
    v=cv2.VideoCapture(str(O/'side_by_side'/n/f'{n}.mp4')); F={}
    for i in range(450):
        ok,im=v.read()
        if i in bad or i+1 in bad: F[i]=im
    for i,im in sorted(F.items()):
        f=order[i]; r={}
        for k in(f-2,f-1,f,f+1,f+2):
            d=np.array(c.draw(k,False))[...,::-1].astype(int); x=np.abs(d[80:590]-im[80:590].astype(int)); r[k]=[round(float(x[:,p*640+4:p*640+636].mean()),3) for p in range(3)]
        print(n,'video frame',i,'expected source',f,'mean difference per panel',r)
