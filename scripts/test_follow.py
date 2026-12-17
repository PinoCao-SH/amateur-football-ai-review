from highlights import *
from ground_ring import stamp
import tempfile
with tempfile.TemporaryDirectory() as tmp:
 r=Path(tmp)
 src=r/'in.mp4'
 run('-f','lavfi','-i','color=c=green:s=320x180:r=24:d=3','-f','lavfi','-i','sine=duration=3',src)
 write(r/'possible.json',[dict(seconds=1)])
 cut=dict(hit=0,confirmed=True,start=0,end=3,reason='test',radius=18,kit='#FF2020',spans=[[[i/4,60+10*i,112] for i in rg] for rg in [range(5),range(8,13)]])
 write(r/'cuts.json',[cut])
 sys.argv=['test',str(src),str(r),str(r/'out.mp4'),'--confirmed',str(r/'cuts.json')]
 main()
 v=cv.VideoCapture(str(r/'out.mp4'))
 for i in range(72):
  ok,frame=v.read();assert ok
  yy,xx=np.where(frame[:,:,2]>155)
  if 24<=i<48:assert not len(xx)
  else:assert len(xx)>20 and abs(xx.mean()-60-10*i/6)<5
 assert len(info(r/'out.mp4'))==2
 print('OK 72 frames, audio, movement, gap, reentry')
