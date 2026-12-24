import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
import cv2,numpy as np
from concurrent.futures import ProcessPoolExecutor
from mmuav_eval.sequences import load_sequence,read_image
from mmuav_eval.events import *
# window, sky region (x0,y0,x1,y1) to look in, threshold
W=[('ir','0281',1161,1550,(0,60,600,160),12),('rgb','0281',1061,1460,(0,0,600,165),14),('ir','0794',1801,2220,(0,150,540,235),12),('ir','0794',1801,2220,(60,90,150,150),12),('ir','0921',1,420,(60,0,240,225),9),('ir','0921',1,420,(380,160,520,300),9),('ir','0789',1801,2180,(330,40,540,220),7),('rgb','0062',1081,1440,(0,0,640,360),12),('ir','0921',1,420,(230,60,430,330),9)]
def go(w):
    cv2.setNumThreads(1); cam,s,a,b,(x0,y0,x1,y1),th=w; P=load_sequence(s).frames[cam]; gt=boxes_by_frame(label_file(cam,s),labels=True)
    R=[read_image(P[f-1]) for f in range(a,b+1)]; I=np.stack([(r.min(2) if cam=='rgb' else r[...,0])[y0:y1,x0:x1] for r in R]).astype(np.int16)
    m=[f for f in range(a,b+21,20) if f in gt]; at=[np.interp(range(a,b+1),m,[gt[f][0][k] for f in m]) for k in(1,2,3,4)]; hits=[]
    for i in range(len(I)):
        lo=max(0,min(i-20,len(I)-41)); d=np.abs(I[i]-np.median(I[lo:lo+41:4],axis=0)); x,y,ww,h=(v[i] for v in at); d[int(max(y-y0-24,0)):int(max(y-y0+h+24,0)),int(max(x-x0-24,0)):int(max(x-x0+ww+24,0))]=0
        q=np.unravel_index(d.argmax(),d.shape)
        if d[q]>th: hits.append((a+i,int(q[1]+x0),int(q[0]+y0),int(d[q])))
    pick=hits[::max(1,len(hits)//10)][:10]; t=[]
    for f,x,y,_ in pick:
        im=R[f-a]; im=cv2.copyMakeBorder(im,24,24,32,32,cv2.BORDER_REPLICATE)[y:y+48,x:x+64].astype(float); im=np.clip((im-im.min())*255/max(im.max()-im.min(),30),0,255).astype(np.uint8)
        im=cv2.resize(im,(192,144),interpolation=cv2.INTER_NEAREST); cv2.putText(im,f'{f} {x},{y}',(3,12),0,.4,(0,255,255),1); t.append(im)
    t+=[np.zeros((144,192,3),np.uint8)]*(10-len(t)); return w,hits,np.hstack(t)
if __name__=='__main__':
    for c,s in(('rgb','0281'),('ir','0281'),('rgb','0921'),('ir','0921')):
        g=boxes_by_frame(label_file(c,s),labels=True); print(c,s,'frames with 2+ labels',[(f,[tuple(map(round,b)) for b in v]) for f,v in sorted(g.items()) if len(v)>1][:4])
    with ProcessPoolExecutor(9) as p: o=list(p.map(go,W))
    for w,h,_ in o: print(w[:4],w[4],len(h),h[:60:2])
    cv2.imwrite('D:/mmuav_work/notes/img/objects.png',np.vstack([x[2] for x in o]))
