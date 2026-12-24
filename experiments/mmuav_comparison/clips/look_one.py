import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
from pathlib import Path
import cv2,numpy as np
from mmuav_eval.sequences import load_sequence,read_image
from mmuav_eval.events import *
from mmuav_eval.clip import full_boxes,COLOURS
from mmuav_eval.run import track_file
O=Path('D:/mmuav_work/outputs/20261224-1715_compare_121')
W=[('ir','0281',1161,1550),('rgb','0281',1101,1460),('ir','0789',1821,2180),('ir','0794',1801,2220),('ir','0920',301,660),('ir','0921',1,420),('rgb','0062',1081,1440)]
for cam,s,a,b in W:
    P=load_sequence(s).frames[cam]; gt=boxes_by_frame(label_file(cam,s),labels=True); oc='ir' if cam=='rgb' else 'rgb'; og=boxes_by_frame(label_file(oc,s),labels=True)
    fs=[a+20*round(k*(b-a-19)/20/5) for k in range(6)]; tiles=[]
    for f in fs:
        im=read_image(P[f-1]); _,x,y,w,h=gt[f][0]; cx,cy=int(x+w/2),int(y+h/2); H,Wd=im.shape[:2]
        x0,y0=min(max(cx-32,0),Wd-64),min(max(cy-24,0),H-48); z=cv2.resize(im[y0:y0+48,x0:x0+64],(192,144),interpolation=cv2.INTER_CUBIC)
        im=im.copy(); cv2.rectangle(im,(int(x)-6,int(y)-6),(int(x+w)+6,int(y+h)+6),(0,255,255),1); im[-144:,:192]=z; cv2.putText(im,str(f),(6,24),0,.8,(0,255,0),2); tiles.append(im)
    cv2.imwrite(f'D:/mmuav_work/notes/img/one_{cam}_{s}.png',np.vstack([np.hstack(tiles[:3]),np.hstack(tiles[3:])]))
    evs={t:[(e['frame'],e['event'],e['old'],e['new']) for e in match_sequence(gt,boxes_by_frame(track_file(O,t,cam,s,'tracks_scored')))[1] if a<e['frame']<=b] for t in main_trackers()}
    print(cam,s,a,b,evs,'| other camera >1 drone at',[f for f in range(a,b+1,20) if len(og.get(f,[]))>1])
