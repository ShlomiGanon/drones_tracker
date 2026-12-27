import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
import cv2,numpy as np
from mmuav_eval.sequences import load_sequence,read_image
from mmuav_eval.events import *
S=load_sequence('0062')
def movers(cam,a,b,th):
    I=np.stack([read_image(p) for p in S.frames[cam][a-1:b]]); G=(I.min(3) if cam=='rgb' else I[...,0]).astype(np.int16)
    gt=boxes_by_frame(label_file(cam,'0062'),labels=True); m=[f for f in range(a//20*20-19,b+21,20) if f in gt]; out=[]
    for i in range(len(G)):
        lo=max(0,min(i-20,len(G)-41)); d=np.abs(G[i]-np.median(G[lo:lo+41:2],axis=0)); f=a+i
        c=[np.interp(f,m,[gt[k][0][j]+gt[k][0][j+2]/2 for k in m]) for j in(1,2)]; d[max(int(c[1])-22,0):int(c[1])+22,max(int(c[0])-22,0):int(c[0])+22]=0
        q=np.unravel_index(d.argmax(),d.shape)
        if d[q]>th:
            n,l,st,_=cv2.connectedComponentsWithStats((d>max(d[q]*.4,th*.6)).astype(np.uint8)); k=l[q]; out.append((f,int(q[1]),int(q[0]),int(d[q]),tuple(int(v) for v in st[k,2:5])))
    return I,out
rows=[]
for cam,th in(('rgb',14),('ir',7)):
    I,o=movers(cam,1285,1350,th); print(cam,'labels in the window',sorted({len(v) for f,v in boxes_by_frame(label_file(cam,'0062'),labels=True).items() if 1081<=f<=1440}),'\n (frame,x,y,contrast,(w,h,area))',o)
    t=[]
    for f,x,y,*_ in o[::max(1,len(o)//10)][:10]:
        im=cv2.copyMakeBorder(I[f-1285],16,16,16,16,cv2.BORDER_REPLICATE)[y:y+32,x:x+32].astype(float); im=np.clip((im-im.min())*255/max(im.max()-im.min(),20),0,255).astype(np.uint8); im=cv2.resize(im,(190,190),interpolation=cv2.INTER_NEAREST); cv2.putText(im,str(f),(3,14),0,.5,(0,0,255),1); t.append(im)
    t+=[np.zeros((190,190,3),np.uint8)]*(10-len(t)); rows.append(np.hstack(t))
    if cam=='rgb':
        g=boxes_by_frame(label_file(cam,'0062'),labels=True); print('drone label sizes w,h',[(f,round(g[f][0][3]),round(g[f][0][4])) for f in(1281,1301,1321,1341)])
cv2.imwrite('D:/mmuav_work/notes/img/dot.png',np.vstack(rows))
