import sys, os
sys.path.insert(0,'D:/mmuav_work/drones_tracker')
import cv2, numpy as np
from mmuav_eval import authors
authors.prepare(); authors.use_real_gmc()
from tracker import bot_sort, ma_sort_event
from mmuav_eval.detect import load_detections
from mmuav_eval.sequences import load_sequence
from pathlib import Path
s=load_sequence('0793'); out=Path('D:/mmuav_work/outputs/20261224-1525_compare_40')
d=load_detections(out/'detections/0793_rgb.npz')
k=[i for i,x in enumerate(d) if len(x)][::150][:5]
tiles=[]
for i in k:
    img=cv2.imread(str(s.frames['rgb'][i])); b=d[i][:,:4]
    a=bot_sort.get_crops(img_rgb=img,dets=b.copy())[0]; c=bot_sort.crop_targets(b[0],img); m=ma_sort_event.get_crops(img,b)[0]
    print('frame',i+1,'box',b[0].round(1),'| BoT-SORT crop (w,h)',a.shape[1::-1],'| crop from the box',c.shape[1::-1],'| same as MMA-SORT crop:',np.array_equal(c,m))
    tiles.append(np.hstack([cv2.resize(x[...,::-1],(320,240),interpolation=cv2.INTER_NEAREST) for x in (a,c)]))
cv2.imwrite('D:/mmuav_work/notes/img/crops.png',np.vstack(tiles[:3]))
rows=[]
for n,cam in (('0793','ir'),('0373','rgb'),('0067','ir'),('1811','rgb'),('0064','ir')):
    q=load_sequence(n); g=[[int(float(v)) for v in r.split(',')[:6]] for r in open(q.folder/f'gt_{cam}'/'gt.txt')]
    fs=sorted({r[0] for r in g if r[0]%20==1}); im=[]
    for f in (fs[len(fs)//5],fs[len(fs)//2],fs[4*len(fs)//5]):
        img=cv2.imread(str(q.frames[cam][f-1]))
        r=[r for r in g if r[0]==f][0]; cx,cy=r[2]+r[4]//2,r[3]+r[5]//2
        for _,_,x,y,w,h in [r for r in g if r[0]==f]: cv2.rectangle(img,(x-1,y-1),(x+w+1,y+h+1),(0,0,255),1)
        x0=min(max(cx-60,0),img.shape[1]-120); y0=min(max(cy-45,0),img.shape[0]-90)
        z=cv2.resize(img[y0:y0+90,x0:x0+120],(360,270),interpolation=cv2.INTER_NEAREST); cv2.putText(z,f'{n} {cam} f{f}',(5,18),0,.55,(0,255,255),1); im.append(z)
    rows.append(np.hstack(im))
cv2.imwrite('D:/mmuav_work/notes/img/labels.png',np.vstack(rows))
