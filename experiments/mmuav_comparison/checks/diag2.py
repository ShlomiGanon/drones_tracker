import sys; sys.path.insert(0,'D:/mmuav_work/drones_tracker')
from pathlib import Path
import numpy as np, subprocess
from mmuav_eval.clip import Clip, ffmpeg
from mmuav_eval.sequences import read_image
O=Path('D:/mmuav_work/outputs/20261224-1525_compare_40'); c=Clip(O,'rgb','0335',1421,2); order=list(c.frames())
S=lambda f:read_image(c.images[f-1])[12:348,12:628,1].astype(float)
for k in (143,152,259,394):
    f,p=order[k]; raw=np.asarray(c.draw(f,p)).astype(float)
    b=subprocess.run([ffmpeg(),'-loglevel','error','-i',str(O/'side_by_side/B_rgb_0335/B_rgb_0335.mp4'),'-vf',f'select=eq(n\\,{k})','-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True).stdout
    mp=np.frombuffer(b,np.uint8).reshape(1080,1920,3).astype(float)
    P=lambda im,t:im[168:504,t*640+12:t*640+628,1]
    print('video frame',k,'expected',f)
    for n,im in(('uncompressed',raw),('mp4',mp)):
        for t in range(3):
            E=np.stack([(P(im,t)-S(g))**2 for g in(f-1,f,f+1)]).reshape(3,42,8,77,8).mean((2,4)); m=E.min(0)<150
            print(f'  {n:12} panel {t+1}: error against f-1, f, f+1 =',E[:,m].mean(1).round(3))
    print('  mp4 minus uncompressed, mean abs per panel:',[round(np.abs(P(mp,t)-P(raw,t)).mean(),2) for t in range(3)],'| panel 1 vs 2 vs 3 in the mp4, median abs:',[float(np.median(np.abs(P(mp,0)-P(mp,t)))) for t in(1,2)])
