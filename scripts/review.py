"""Candidate recall, editorial decisions and output QA. Python 3.9+, Pillow, numpy, FFmpeg."""
import argparse,json,subprocess as sp,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
def info(src):
    return json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',src]))['streams']
def write(p,data):
    Path(p).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False))
def scan(src,out,start=0,length=None):
    duration=float(next(x for x in info(src) if x['codec_type']=='video')['duration'])
    end=min(duration,start+length if length else duration)
    if not 0<=start<end:raise ValueError('range')
    root=Path(out);root.mkdir(parents=True,exist_ok=False)
    prev=None;values=[];tiles=[]
    cmd=['ffmpeg','-v','error','-ss',str(start),'-i',src,'-t',str(end-start),'-vf','fps=3,scale=240:136','-an','-pix_fmt','rgb24','-f','rawvideo','-']
    with sp.Popen(cmd,stdout=sp.PIPE) as proc:
        while buf:=proc.stdout.read(240*136*3):
            a=np.frombuffer(buf,np.uint8).reshape(136,240,3)
            # Remove static scoreboard edges and estimate translation before scoring motion.
            g=a[20:121:2,::2,1].astype('int16')
            score=0
            if prev is not None:
                dif=min((abs(g[3:-3,8:-8]-prev[3+y:48+y,8+x:112+x]) for x in (-6,-3,0,3,6) for y in (-2,0,2)),key=lambda x:x.mean())
                score=float(np.minimum(dif,70).mean()+.15*np.percentile(dif,92))
            prev=g
            n=len(values);values.append(score)
            if n%9==0:
                pic=Image.fromarray(a);ImageDraw.Draw(pic).text((5,112),f'{start+n/3:.1f}s',stroke_width=1,stroke_fill='black',fill='white')
                tiles.append(pic)
                if len(tiles)==24:
                    sheet(root,n//216,tiles);tiles=[]
        if proc.wait():raise RuntimeError('decode failed')
    if tiles:sheet(root,len(values)//216,tiles)
    if not values or abs(len(values)/3-(end-start))>.7:raise ValueError('incomplete scan')
    smooth=np.convolve(values,np.ones(min(5,len(values)))/min(5,len(values)),'same')
    picks=[]
    for j in range(0,len(values),90):
        block=smooth[j:j+90];ids=[]
        for k in np.argsort(-block):
            if all(abs(k-i)>=21 for i in ids):ids.append(int(k))
            if len(ids)==2:break
        for k in sorted(ids):
            t=start+(j+k)/3
            picks.append(dict(center=round(t,3),window=[max(start,round(t-8,3)),min(end,round(t+5,3))],motion=round(float(block[k]),2)))
    write(root/'scan.json',dict(source=str(src),duration=duration,range=[start,end],sample_count=len(values),coverage='full' if start==0 and end==duration else 'partial',candidates=picks))
def sheet(root,n,tiles):
    canvas=Image.new('RGB',(960,816))
    for i,im in enumerate(tiles):canvas.paste(im,(i%4*240,i//4*136))
    canvas.save(root/f'overview-{n:04}.jpg',quality=88)
def rank(data):
    seen=set()
    for x in data:
        if x['id'] in seen:raise ValueError('duplicate id')
        seen.add(x['id'])
        scores=x['scores'];t=x['T']
        if len(scores)!=6 or not all(0<=v<=10 for v in scores):raise ValueError('scores')
        if len(t)!=5 or not 0<=t[0]<t[4] or t!=sorted(t):raise ValueError('T0-T4')
        for field in ('type','finding','attack','defense','alternative','evidence','line','reason'):
            if not x[field].strip():raise ValueError(field)
        if x['decision'] not in ('入选','备选','淘汰'):raise ValueError('decision')
        x['total']=round(sum(v*w for v,w in zip(scores,[25,20,15,15,15,10]))/10,1)
    return sorted(data,key=lambda x:-x['total'])
def audit(src,out,ref):
    streams=info(src);vid=next(s for s in streams if s['codec_type']=='video')
    orig=next(s for s in info(ref) if s['codec_type']=='video')
    if (vid['width'],vid['height'])!=(orig['width'],orig['height']):raise ValueError('frame size changed')
    audio=next((s for s in streams if s['codec_type']=='audio'),None)
    dur=float(vid['duration'])
    if not audio or abs(float(audio['duration'])-dur)>.1:raise ValueError('audio duration')
    root=Path(out);root.mkdir(parents=True,exist_ok=False)
    sp.run(['ffmpeg','-v','error','-xerror','-i',src,'-vf','fps=2,scale=390:-2,tile=3x4','-q:v','3',str(root/'sheet-%04d.jpg')],check=True)
    print('Decoded, geometry and duration OK. Inspect sheets and audio manually.')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('task',choices=['scan','rank','audit']);a.add_argument('src');a.add_argument('out')
    a.add_argument('--start',type=float,default=0);a.add_argument('--length',type=float);a.add_argument('--ref')
    x=a.parse_args()
    if x.task=='scan':scan(x.src,x.out,x.start,x.length)
    elif x.task=='rank':write(x.out,rank(json.loads(Path(x.src).read_text())))
    else:audit(x.src,x.out,x.ref)
