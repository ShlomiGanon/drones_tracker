import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
import numpy as np
O=Path('D:/mmuav_work/outputs/20261224-1715_compare_121')
def go(s):
    from mmuav_eval.sequences import load_sequence,read_image
    from mmuav_eval.events import boxes_by_frame,label_file
    q=load_sequence(s); g=boxes_by_frame(label_file('rgb',s),labels=True); n=b=0; whole=[]
    for f in sorted(g)[::4]:
        im=read_image(q.frames['event'][f-1]); H,W=im.shape[:2]; bg=np.median(im.reshape(-1,3)[::97],axis=0); ch=(np.abs(im.astype(int)-bg).max(2)>30); whole.append(ch.mean())
        for _,x,y,w,h in g[f]:
            sx,sy=W/640,H/360; c=ch[max(int(y*sy)-20,0):int((y+h)*sy)+20,max(int(x*sx)-20,0):int((x+w)*sx)+20]; n+=1; b+=c.sum()==0
    return s,n,b,float(np.median(whole)) if whole else 0,im.shape,bg.tolist()
if __name__=='__main__':
    from mmuav_eval.common import fixed_list
    with ProcessPoolExecutor(6) as p: r=list(p.map(go,fixed_list(121)))
    n,b=sum(x[1] for x in r),sum(x[2] for x in r); print('event picture around labelled drones: boxes',n,'without any event',b,f'{100*b/n:.1f}%'); print('sequences with no event at any looked-at drone',sum(x[1]==x[2] for x in r)); print([x for x in r if x[0] in('0335','0062','0789','0793','0324','1811')])
