import sys,json,copy; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
A=Path(open('D:/mmuav_work/temp/ablation_dir.txt').read().strip()); B=Path('D:/mmuav_work/outputs/20261224-1715_compare_121'); M=A/'Motion_Re-ID_OFF'
from mmuav_eval.common import fixed_list
from mmuav_eval.run import expected_length
def rows(p):
    o={}
    for l in open(p):
        q=l.strip().split(','); o.setdefault(int(q[0]),set()).add((q[1],*q[2:7]))
    return o
def part2(j):
    cam,s,event=j
    from mmuav_eval import authors
    authors.prepare(); _,args=authors.settings()
    from tracker.ma_sort_event import MASORT
    from tracker.ma_sort2_event import MASORT2
    from mmuav_eval.adapters.base import track_rows,LINE
    from mmuav_eval.detect import load_detections,detection_file
    from mmuav_eval.sequences import load_sequence,images
    args=copy.copy(args); args.use_event_3=event; t=(MASORT if cam=='rgb' else MASORT2)(args,frame_rate=30); q=load_sequence(s); out=[]
    for n,(d,(im,ev)) in enumerate(zip(load_detections(detection_file(B,s,cam)),images(q.frames[cam],q.frames['event'])),1):
        if len(d): out+=[LINE.format(n,*r) for r in track_rows(t.update(d.copy(),im,ev))]
    want=(B/'mmasort' if event else M)/'tracks_full'/cam/f'{s}.txt'
    return cam,s,event,''.join(out)==want.read_text(),type(t).__module__,t.use_event_3
if __name__=='__main__':
    diff={}
    for cam in('rgb','ir'):
        F=L=G=T=0; D=[]
        for s in fixed_list(121):
            a,b=rows(M/'tracks_full'/cam/f'{s}.txt'),rows(B/'mmasort/tracks_full'/cam/f'{s}.txt'); T+=expected_length(s)
            d=[f for f in range(1,expected_length(s)+1) if a.get(f,set())!=b.get(f,set())]
            if d:
                g=[f for f in d if {x[1:5] for x in a.get(f,())}!={x[1:5] for x in b.get(f,())}]; lab=[f for f in d if f%20==1]
                D.append((s,len(d),len(g),lab[:30],len(lab),d[0],d[-1])); F+=len(d);G+=len(g);L+=len(lab)
        diff[cam]=[x[0] for x in D]
        print(f'{cam}: {len(D)} of 121 sequences differ; {F} of {T} frames differ, {G} of them in the boxes, the others only in the ID number; labelled frames that differ: {L}')
        for x in D: print('    sequence %s: %d frames differ, %d in the boxes; labelled frames %s; first %d last %d'%(x[0],x[1],x[2],(x[3],x[4]),x[5],x[6]))
    S=json.load(open('D:/mmuav_work/ablation_work/invalid_first_try_switch_ignored/outputs/all_scores.json'))
    for cam in('rgb','ir'):
        a,b=S[f'full_{cam}'],S[f'Motion_Re-ID_OFF_{cam}']
        print(cam,'total',{k:(round(a['total'][k],4),round(b['total'][k],4),round(b['total'][k]-a['total'][k],6)) for k in a['total']})
        for s in diff[cam]: print('   ',s,{k:(round(a['per_sequence'][s][k],4),round(b['per_sequence'][s][k]-a['per_sequence'][s][k],4)) for k in('HOTA','MOTA','IDF1','IDSW')})
    from mmuav_eval.run import make_adapter
    from mmuav_eval.mmasort.tracker import make_tracker
    c=json.load(open(M/'config.json')); tool=make_adapter(c['entry']['slug'],c['entry']); full=make_adapter('mmasort')
    for cam in('rgb','ir'):
        t=tool.make(cam,tool.args,tool.on,frame_rate=30); f=full.classes[cam](full.args,frame_rate=30)
        print(cam,'Motion OFF run:',type(t).__mro__[1].__module__,'use_event_3 =',t.use_event_3,'| full model:',type(f).__module__,'use_event_3 =',f.use_event_3)
    J=[(c,s,e) for c in('rgb','ir') for s in diff[c]+(['0335'] if c=='rgb' else []) for e in(False,)]+[('rgb',s,True) for s in diff['rgb']]
    with ProcessPoolExecutor(4) as p:
        for r in p.map(part2,J): print("authors' own class %s, %s %s, use_event_3 = %s: identical to our %s file: %s"%(r[4],r[0],r[1],r[5],'full model' if r[2] else 'Motion OFF',r[3]))
