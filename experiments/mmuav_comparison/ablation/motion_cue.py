import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
import numpy as np
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
O=Path('D:/mmuav_work/outputs/20261224-1715_compare_121')
def go(j):
    cam,s=j
    from mmuav_eval import authors
    authors.prepare(); _,args=authors.settings()
    from tracker import matching
    from mmuav_eval.mmasort.tracker import make_tracker
    from mmuav_eval.sequences import load_sequence,images
    from mmuav_eval.detect import load_detections,detection_file
    last={}; rec=[]; e0,m0,l0,i0=matching.embedding_distance,matching.motion_distance,matching.linear_assignment,matching.iou_distance
    def e(t,d,*a,**k): r=e0(t,d,*a,**k); last['e']=r.copy(); return r
    def m(t,d,*a,**k): r=m0(t,d,*a,**k); last['m']=r.copy(); return r
    def i(t,d,*a,**k): r=i0(t,d,*a,**k); last['i']=r.copy(); return r
    def l(c,thresh):
        if thresh==.7 and c.size:
            near=last['i']<=.9; rec.append((int(near.sum()),int((near&(last['m']>.4)).sum()),int((near&(last['m']>.4)&(last['e']<=.2)).sum()),float(last['m'][near].max()) if near.any() else 0))
        return l0(c,thresh)
    matching.embedding_distance,matching.motion_distance,matching.linear_assignment,matching.iou_distance=e,m,l,i
    q=load_sequence(s); D=load_detections(detection_file(O,s,cam)); t=make_tracker(cam,args,('KF','AREID','MREID','A1','A2','A3','TB'),30)
    for d,(im,ev) in zip(D,images(q.frames[cam],q.frames['event'])):
        if len(d): t.update(d.copy(),im,ev)
    r=np.array(rec) if rec else np.zeros((0,4)); return cam,s,len(r),*[int(x) for x in r[:,:3].sum(0)],round(float(r[:,3].max()),3) if len(r) else 0
if __name__=='__main__':
    J=[tuple(x.split()) for x in open('D:/mmuav_work/temp/motion_diff.txt').read().replace('.txt','').splitlines()][:3]+[('rgb','0335'),('ir','0408'),('rgb','0062'),('ir','0789')]
    print('camera, sequence, frames with new tracks, near pairs, motion rejects, motion rejects where appearance accepts, largest motion distance')
    with ProcessPoolExecutor(3) as p:
        for x in p.map(go,J): print(x)
