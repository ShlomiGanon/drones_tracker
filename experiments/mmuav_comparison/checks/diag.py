import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
from pathlib import Path
import numpy as np, subprocess
from mmuav_eval.clip import Clip, ffmpeg
from mmuav_eval.sequences import read_image
O=Path('D:/mmuav_work/outputs/20261224-1525_compare_40'); c=Clip(O,'rgb','0335',1421,2); order=list(c.frames())
ks=[1,2,3,6,13,14,81,84,89,122]
def dec(k):
    b=subprocess.run([ffmpeg(),'-loglevel','error','-i',str(O/'side_by_side/B_rgb_0335/B_rgb_0335.mp4'),'-vf',f'select=eq(n\\,{k})','-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True).stdout
    return np.frombuffer(b,np.uint8).reshape(1080,1920,3)
def best(im,f,mode):
    r=[]
    for t in range(3):
        p=im[156+12:156+348,t*640+12:t*640+628,1].astype(float); g=range(f-3,f+4)
        E=np.stack([(p-read_image(c.images[x-1])[12:348,12:628,1])**2 for x in g]); B=E[:,:336,:616].reshape(7,42,8,77,8).mean((2,4)); m=B.min(0)<mode
        r.append(f-3+int(np.argmin(B[:,m].mean(1))))
    return r
for k in ks:
    f,p=order[k]; raw=np.asarray(c.draw(f,p)); mp=dec(k)
    print(k,'expected',f,'| before compression',best(raw,f,150),'| in the mp4',best(mp,f,150),'| neighbour frames differ by',round(float(np.abs(read_image(c.images[f-1]).astype(int)-read_image(c.images[f-2])).mean()),2))
