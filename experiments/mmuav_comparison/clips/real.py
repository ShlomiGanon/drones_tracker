import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker'); sys.path.insert(0,'D:/mmuav_work/notes/scripts')
from pathlib import Path
import cv2,numpy as np
from mmuav_eval.sequences import load_sequence,read_image
from mmuav_eval.events import *
from mmuav_eval.clip import full_boxes
from mmuav_eval.run import track_file
from mmuav_eval.detect import *
O=Path('D:/mmuav_work/outputs/20261224-1715_compare_121')
for cam,s,a,b in(('rgb','0281',1061,1390),('rgb','0281',1081,1410),('rgb','0281',1101,1460),('ir','0920',281,640),('ir','0920',301,660),('ir','0789',1801,2160),('ir','0789',1821,2180),('rgb','0062',1081,1440),('ir','0794',1801,2220),('ir','0921',1,420),('ir','0281',1161,1550)):
    gt=boxes_by_frame(label_file(cam,s),labels=True); print('==',cam,s,a,b)
    for t in main_trackers():
        T=full_boxes(track_file(O,t,cam,s)); st,ev=match_sequence(gt,boxes_by_frame(track_file(O,t,cam,s,'tracks_scored'))); g=next(iter(gt[a]))[0]
        runs=[]
        for i in sorted({x[0] for f in range(a,b+1) for x in T.get(f,[])}):
            fs=[f for f in range(a,b+1) if any(x[0]==i for x in T.get(f,[]))]; cuts=[k for k in range(1,len(fs)) if fs[k]-fs[k-1]>1]; p=[0,*cuts,len(fs)]
            runs.append((i,[(fs[p[k]],fs[p[k+1]-1]) for k in range(len(p)-1) if fs[p[k+1]-1]-fs[p[k]]>=3 or k==0][:9]))
        print('  ',t,'matched at labels',''.join('-' if st[g][f] is None else str(st[g][f])+' ' for f in range(a,b+1,20)),'| events',[(e['frame'],e['event'][:2],e['old'],e['new']) for e in ev if a<e['frame']<=b],'| id runs',runs)
def cut(cam,s,f,x,y,r,k):
    im=read_image(load_sequence(s).frames[cam][f-1]); x0,y0=max(int(x-r),0),max(int(y-r),0); im=im[y0:y0+2*r,x0:x0+2*r].astype(float); im=np.clip((im-im.min())*255/max(im.max()-im.min(),30),0,255).astype(np.uint8); im=cv2.resize(im,(2*r*k,2*r*k),interpolation=cv2.INTER_NEAREST); cv2.putText(im,str(f),(3,14),0,.5,(0,0,255),1); return im
row1=np.hstack([cut('rgb','0062',f,x,y,20,6) for f,x,y in((1306,339,108),(1314,258,193),(1318,241,235),(1321,234,255),(1323,230,267),(1327,230,289),(1331,221,318),(1333,214,337))])
gt=boxes_by_frame(label_file('rgb','0062'),labels=True); row2=np.hstack([cut('rgb','0062',f,gt[f][0][1]+gt[f][0][3]/2,gt[f][0][2]+gt[f][0][4]/2,20,6) for f in(1081,1101,1141,1221,1301,1321,1361,1421)])
det=load_detections(detection_file(O,'0920','ir')); g=boxes_by_frame(label_file('ir','0920'),labels=True); m=list(range(281,682,20))
far=[]
for f in range(281,661):
    c=[np.interp(f,m,[g[k][0][j]+g[k][0][j+2]/2 for k in m]) for j in(1,2)]
    far+=[(f,*map(int,(d[:2]+d[2:4])/2),round(float(d[4]*d[5]),2)) for d in det[f-1] if np.abs((d[:2]+d[2:4])/2-c).max()>60 and d[4]*d[5]>.3]
print('0920 boxes away from drone',far)
row3=np.hstack([cut('ir','0920',f,max(x,20),max(y,20),20,6) for f,x,y,_ in far[::max(1,len(far)//8)][:8]]) if far else row1
cv2.imwrite('D:/mmuav_work/notes/img/real.png',np.vstack([row1,row2,cv2.copyMakeBorder(row3,0,0,0,row1.shape[1]-row3.shape[1],0) if row3.shape[1]<row1.shape[1] else row3]))
