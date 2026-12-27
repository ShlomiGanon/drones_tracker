import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
import cv2,numpy as np
from mmuav_eval.sequences import load_sequence,read_image
from mmuav_eval.events import *
S=load_sequence('0921'); P=S.frames['ir']; n=len(P); print('frames',n)
# follow the point; predict by a line through the last positions
pts=[(1,404.,218.)]; miss=0
for f in range(5,min(n,1200),4):
    A=np.array(pts[-12:]); px,py=(A[-1,1:]+(np.polyfit(A[:,0],A[:,1:],1)[0]*(f-A[-1,0]) if len(A)>3 else np.array([.25,-.1])*(f-A[-1,0])))
    im=np.mean([read_image(P[k-1])[...,0].astype(float) for k in (f-1,f,f+1) if k<=n],axis=0); x0,y0=int(px)-4,int(py)-4
    if x0<4 or y0<4 or x0>625 or y0>495: break
    w=im[y0-4:y0+13,x0-4:x0+13]; h=(w-cv2.medianBlur(w.astype(np.uint8),5))[4:13,4:13]; q=np.unravel_index(h.argmax(),h.shape)
    if h[q]>6: pts.append((f,float(x0+q[1]),float(y0+q[0]),float(h[q]))[:3]); miss=0
    else:
        miss+=1
        if miss>25: break
print('point',[tuple(map(int,p)) for p in pts[::12]],'last',pts[-1])
g=boxes_by_frame(label_file('ir','0921'),labels=True); print('second drone thermal',[(f,[tuple(map(round,b)) for b in v[1:]]) for f,v in sorted(g.items()) if len(v)>1][:3])
row=[]
for f in (1,121,241,371):
    q=min(pts,key=lambda p:abs(p[0]-f)); im=read_image(P[q[0]-1]); c=im[max(int(q[2])-40,0):int(q[2])+40,int(q[1])-60:int(q[1])+60]; c=cv2.resize(c,(480,320),interpolation=cv2.INTER_NEAREST); cv2.putText(c,f'{q[0]} as shown',(4,16),0,.5,(0,255,255),1); row.append(c)
C=S.frames['rgb']; row2=[]
for f in (341,381,401,420):
    c=read_image(C[f-1])[60:180,460:640]; c=cv2.resize(c,(480,320),interpolation=cv2.INTER_NEAREST); cv2.putText(c,f'colour {f}',(4,16),0,.5,(0,0,255),1); row2.append(c)
row3=[]
for f in (341,381,401,420):
    c=read_image(P[f-1])[60:240,460:640]; c=np.clip(c.astype(float)*2,0,255).astype(np.uint8); c=cv2.resize(c,(480,320),interpolation=cv2.INTER_NEAREST); cv2.putText(c,f'thermal {f} x2 bright',(4,16),0,.5,(0,255,255),1); row3.append(c)
cv2.imwrite('D:/mmuav_work/notes/img/point0921.png',np.vstack([np.hstack(r) for r in(row,row2,row3)]))
