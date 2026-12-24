import sys,time,multiprocessing as mp
sys.path.insert(0,'D:/mmuav_work/drones_tracker')
def w(name,bar,q,secs):
    from mmuav_eval.detect import Detector
    from mmuav_eval.sequences import load_sequence, images
    d=Detector(); s=load_sequence(name); it=images(s.frames['rgb'],s.frames['ir'])
    for _ in range(10): a=next(it); d.predictor.inference(*a,d.timer)
    bar.wait(); t=time.time(); n=0
    for a in it:
        o=d.predictor.inference(*a,d.timer); d.boxes(o[0],o[2]); d.boxes(o[1],o[3]); n+=1
        if time.time()-t>secs: break
    q.put(n/(time.time()-t)); 
if __name__=='__main__':
    names=['0373','0067','1811','0064','0049','0562']; c=mp.get_context('spawn')
    for k in (1,3,6):
        b=c.Barrier(k); q=c.Queue(); ps=[c.Process(target=w,args=(names[i],b,q,8)) for i in range(k)]
        [p.start() for p in ps]; r=[q.get() for _ in ps]; [p.join() for p in ps]
        print(k,'processes:',round(sum(r),1),'frames per second',flush=True)
