import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
from pathlib import Path
import cv2,numpy as np
from mmuav_eval.sequences import load_sequence,read_image
from mmuav_eval.events import *
from mmuav_eval.clip import full_boxes
from mmuav_eval.run import track_file
from mmuav_eval.detect import *
O=Path('D:/mmuav_work/outputs/20261224-1715_compare_121')
def cut(cam,s,f,x0,y0,w,h,k):
    im=read_image(load_sequence(s).frames[cam][f-1])[y0:y0+h,x0:x0+w].astype(float); im=np.clip((im-im.min())*255/max(im.max()-im.min(),30),0,255).astype(np.uint8); im=cv2.resize(im,None,fx=k,fy=k,interpolation=cv2.INTER_NEAREST); cv2.putText(im,str(f),(3,14),0,.5,(0,255,255),1); return im
a=np.hstack([cut('ir','0281',f,560,200,80,80,3) for f in(1530,1536,1541,1546,1550,1553,1556,1560)])
# 0794: faint moving point left of the trees
P=load_sequence('0794').frames['ir']; I=np.stack([read_image(p)[150:185,0:165,0] for p in P[1800:2220]]).astype(np.int16); h=[]
for i in range(len(I)):
    lo=max(0,min(i-15,len(I)-31)); d=np.abs(I[i]-np.median(I[lo:lo+31:3],axis=0)); d[:, 60:][ (np.indices(d[:,60:].shape)[0]>14)]=0; q=np.unravel_index(d.argmax(),d.shape)
    if d[q]>12: h.append((1801+i,int(q[1]),int(q[0])+150,int(d[q])))
print('0794 left sky',h[:70:2])
g=[x for x in h if x[2]<175][:]; pick=g[::max(1,len(g)//8)][:8]; b=np.hstack([cut('ir','0794',f,max(x-30,0),max(y-30,0),60,60,4) for f,x,y,_ in pick])
for cam,s,a0,b0 in(('rgb','0062',1081,1440),('ir','0281',1161,1550),('ir','0794',1801,2220),('ir','0789',1821,2180),('ir','0921',1,420)):
    gt=boxes_by_frame(label_file(cam,s),labels=True); m=[f for f in range(a0,b0+21,20) if f in gt]; pos=lambda f:[np.interp(f,m,[gt[k][0][j]+gt[k][0][j+2]/2 for k in m]) for j in(1,2)]
    det=load_detections(detection_file(O,s,cam)); far=[(f,[tuple(np.round((*((d[:2]+d[2:4])/2),d[4]*d[5]),2).tolist()) for d in det[f-1] if np.abs((d[:2]+d[2:4])/2-pos(f)).max()>40 and d[4]*d[5]>.1],[round(v) for v in pos(f)]) for f in range(a0,b0+1)]
    print(cam,s,'boxes away from the drone:',[x for x in far if x[1]][:24])
    for t in main_trackers():
        T=full_boxes(track_file(O,t,cam,s)); L=[len(T.get(f,[])) for f in range(a0,b0+1)]; ids={}
        for f in range(a0,b0+1):
            for x in T.get(f,[]): ids.setdefault(x[0],[f,f,0]); ids[x[0]][1]=f; ids[x[0]][2]+=1
        print('   ',t,'frames with 0/1/2+ boxes',L.count(0),L.count(1),sum(x>1 for x in L),'ids(first,last,n)',ids)
W=max(a.shape[1],b.shape[1]); cv2.imwrite('D:/mmuav_work/notes/img/details.png',np.vstack([cv2.copyMakeBorder(x,0,4,0,W-x.shape[1],0) for x in(a,b)]))
