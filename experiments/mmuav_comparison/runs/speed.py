import time, urllib.request
from concurrent.futures import ThreadPoolExecutor
U="https://www.modelscope.cn/datasets/JinjieGu/MM-UAV/resolve/master/MMMUAV.z%02d?view=false"
def run(workers, secs=14):
    end=time.time()+secs
    def one(i):
        got=0; err=0; k=0
        while time.time()<end:
            a=(200+i*300+k*4)<<20; k+=1
            try:
                r=urllib.request.urlopen(urllib.request.Request(U%(5+workers%7),headers={"Range":f"bytes={a}-{a+(4<<20)-1}"}),timeout=20)
                with r:
                    while time.time()<end:
                        b=r.read(1<<16)
                        if not b: break
                        got+=len(b)
            except Exception as e: err+=1; last=repr(e)[:80]; print("  error",last); time.sleep(1)
        return got
    t=time.time()
    with ThreadPoolExecutor(workers) as p: g=sum(p.map(one,range(workers)))
    print(f"{workers} connections: {g/1e6/(time.time()-t):.1f} MB/s",flush=True)
for w in (1,4,8,16): run(w)
