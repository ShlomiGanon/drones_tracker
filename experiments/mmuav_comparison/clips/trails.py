import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
import cv2,numpy as np
from concurrent.futures import ProcessPoolExecutor
from mmuav_eval.sequences import load_sequence,read_image
from mmuav_eval.events import *
W=[('ir','0281',1161,1550),('rgb','0281',1061,1460),('ir','0789',1801,2180),('ir','0794',1801,2220),('ir','0920',281,660),('ir','0921',1,420),('rgb','0062',1081,1440)]
def go(w):
    cv2.setNumThreads(1); cam,s,a,b=w; P=load_sequence(s).frames[cam]; gt=boxes_by_frame(label_file(cam,s),labels=True)
    I=np.stack([cv2.GaussianBlur(read_image(P[f-1]).min(2) if cam=='rgb' else read_image(P[f-1])[...,0],(3,3),0) for f in range(a,b+1)]).astype(np.int16)
    m=[f for f in range(a,b+21,20) if f in gt]; at=[np.interp(range(a,b+1),m,[gt[f][0][k] for f in m]) for k in(1,2,3,4)]
    n=len(I); mx=np.zeros(I.shape[1:],np.int16); tr={}; bl=[]
    for i in range(n):
        lo=max(0,i-60); bg=np.median(I[max(0,min(lo,n-121)):lo+121:8],axis=0); d=np.abs(I[i]-bg)
        x,y,ww,h=(v[i] for v in at); r=22; d[int(max(y-r,0)):int(y+h+r),int(max(x-r,0)):int(x+ww+r)]=0; mx=np.maximum(mx,d.astype(np.int16))
        k,lab,st,ce=cv2.connectedComponentsWithStats((d>(12 if cam=='rgb' else 25)).astype(np.uint8))
        for j in range(1,k):
            if 2<=st[j,4]<=400: bl.append((i,*ce[j],st[j,4]))
    # chains: a blob that is near the previous one on consecutive frames and travels
    ch=[]
    for i in range(n):
        for q in [q for q in bl if q[0]==i]:
            c=min((c for c in ch if 0<i-c[-1][0]<=4 and np.hypot(q[1]-c[-1][1],q[2]-c[-1][2])<9*(i-c[-1][0])),key=lambda c:np.hypot(q[1]-c[-1][1],q[2]-c[-1][2]),default=None)
            (c.append(q) if c else ch.append([q]))
    good=[c for c in ch if len(c)>=12 and np.hypot(c[-1][1]-c[0][1],c[-1][2]-c[0][2])>25]
    o=cv2.applyColorMap(np.clip(mx*4,0,255).astype(np.uint8),cv2.COLORMAP_INFERNO); [cv2.polylines(o,[np.array([(q[1],q[2]) for q in c],np.int32)],False,(0,255,0),1) for c in good]
    base=read_image(P[a-1+ (b-a)//2]); cv2.imwrite(f'D:/mmuav_work/notes/img/trail_{cam}_{s}.png',np.hstack([base,o]))
    return w,[(a+c[0][0],a+c[-1][0],len(c),[round(v) for v in c[0][1:3]],[round(v) for v in c[-1][1:3]],round(np.median([q[3] for q in c]))) for c in sorted(good,key=len)[::-1][:8]]
if __name__=='__main__':
    with ProcessPoolExecutor(7) as p:
        for w,g in p.map(go,W): print(w,len(g)); [print('   frames %d-%d, seen %d, from %s to %s, area %d'%x) for x in g]
