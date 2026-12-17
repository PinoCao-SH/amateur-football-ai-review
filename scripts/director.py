"""Render a reviewed, constant-frame-rate soccer clip. See references/director.md."""
import argparse
import glob
import json
import subprocess as sp
import tempfile
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from ground_ring import stamp


def ease(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3-2*x)


def interp(rows, t):
    a = np.asarray(rows, float)
    return np.array([np.interp(t, a[:, 0], col) for col in a.T[1:]])


def captions(text, width, font):
    paths = glob.glob('/System/Library/AssetsV2/*/*/AssetData/PingFang.ttc')
    if not font and not paths:
        raise ValueError('Specify a Chinese font with font and font_index')
    size = width // 30
    while size > 8:
        ft = ImageFont.truetype(font or paths[0], size, index=cfg.get('font_index', 0 if font else 7))
        if ft.getlength(text) < width*.91:
            return ft
        size -= 1
    raise ValueError('Shorten caption')


def annotate(raw, i, pause, age):
    t = i/fps
    f = cv.cvtColor(raw, cv.COLOR_BGR2RGB)
    r,g,b = cv.split(f.astype(np.int16))
    turf = (g >= r-2) & (g > b+5) & (g > 40)
    span = next((s for s in spans if s[0][0] <= t <= s[-1][0]), None)
    if span:
        foot = interp(span,t)
        blocked = any(start <= t < end for start,end in cfg.get('hidden',[]))
        for track in cfg.get('others',[]):
            if track[0][0]<=t<=track[-1][0]:
                dx,dy = (foot-interp(track,t))/[radius*1.8,radius*.95]
                blocked |= dx*dx+dy*dy < 1
        if blocked:
            span = None
            last_visible_start[0] = (i+1)/fps
    if span:
        foot = interp(span,t)
        offset = interp(pan,t)
        start = max(t-cfg.get('trail',1.5),span[0][0],last_visible_start[0])
        line = [interp(span,s)+offset-interp(pan,s) for s in np.linspace(start,t,36)]
        distance = 0.
        for a,z in zip(line,line[1:]):
            length = np.linalg.norm(z-a)
            if length < .01:
                continue
            for d in np.arange(0,length,2):
                if (distance+d) % (w*.017) < w*.009:
                    cv.circle(f,tuple(np.int32(a+(z-a)*d/length)),max(1,w//600),kit,-1,cv.LINE_AA)
            distance += length
        stamp(f,*foot,cfg.get('radius',w*.021),t,kit,mask=~turf)
    if pause:
        poly = np.int32(pause['zone'] + (interp(pan,t)-interp(pan,pause['at'])))
        a = np.array(pause['ball'],float)
        z = np.array(pause['target'],float)
        layer = f.copy()
        cv.fillConvexPoly(layer,poly,(244,50,47),cv.LINE_AA)
        opacity = .54*ease((age+.4)/.4)
        f = cv.addWeighted(f,1-opacity,layer,opacity,0)
        progress = ease((age-.16)/(pause['hold']*.48))
        if progress > .07:
            tip = a+(z-a)*progress
            for color,th in [((53,42,25),7),((255,222,122),4)]:
                cv.arrowedLine(f,tuple(np.int32(a)),tuple(np.int32(tip)),color,
                               max(1,round(th*w/1280)),cv.LINE_AA,
                               tipLength=min(.45,w*.018/np.linalg.norm(tip-a)))
    f[~turf] = raw[~turf,::-1]
    x,y,zoom = camera[i]
    f = cv.warpAffine(f,np.float32([[zoom,0,w/2-x*zoom],[0,zoom,h/2-y*zoom]]),(w,h))
    for begin,end,text,font in titles:
        if begin <= t < end:
            im = Image.fromarray(f)
            mask = Image.new('L',im.size)
            ImageDraw.Draw(mask).text((w/2,h*.78),text,font=font,anchor='mm',fill=255)
            alpha = ease(min(t-begin,end-t)/.32)
            im.paste((10,15,20),(0,0,w,h),mask.filter(ImageFilter.GaussianBlur(5)).point(lambda v:v*alpha))
            im.paste((255,250,241),(0,0,w,h),mask.point(lambda v:v*alpha))
            f = np.asarray(im)
    return f.tobytes()


def mux(video, output, count):
    cmd = ['ffmpeg','-v','error','-n','-i',video,'-i',args.src]
    has_audio = sp.check_output(['ffprobe','-v','error','-select_streams','a:0',
                                  '-show_entries','stream=index','-of','csv=p=0',args.src]).strip()
    if has_audio:
        filters = []
        last = 0
        for end,hold in list(stops.items())+[(count,0)]:
            duration = (end-last)/fps
            filters.append(f'[1:a:0]aresample=48000,asetpts=PTS-STARTPTS,apad,atrim=start={last/fps}:duration={duration},asetpts=PTS-STARTPTS,afade=in:d=0.015,afade=out:st={max(0,duration-.015)}:d=0.015,apad=pad_dur={hold/fps}[p{len(filters)}]')
            last = end
        chain = ''.join(f'[p{k}]' for k in range(len(filters)))
        cmd += ['-filter_complex',';'.join(filters)+f';{chain}concat=n={len(filters)}:v=0:a=1[a]','-map','[a]','-c:a','aac']
    sp.run(cmd+['-map','0:v','-c:v','copy','-movflags','+faststart',output],check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('src','plan','output'):
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    cfg = json.loads(args.plan.read_text(encoding='utf8'))
    cap = cv.VideoCapture(str(args.src))
    fps = cap.get(cv.CAP_PROP_FPS)
    w,h,n = [int(cap.get(k)) for k in (3,4,7)]
    if not cap.isOpened() or min(w,h,n,fps)<=0 or w%2 or h%2 or args.output.exists():
        raise ValueError('Need readable CFR clip with even dimensions and a new output path')
    spans = cfg['spans']
    pan = cfg.get('pan',[[0,0,0]])
    kit = list(bytes.fromhex(cfg.get('kit','#FFFFFF').lstrip('#')))
    if len(kit)!=3 or any(not 1<=z<=3 for _,z in cfg.get('zoom',[])):
        raise ValueError('Invalid color or zoom')
    prev = -1
    for span in spans:
        if len(span)<2 or span[0][0]<=prev:
            raise ValueError('Separate visible spans')
        for t,x,y in span:
            if not prev<t<=n/fps or not (0<=x<w and 0<=y<h):
                raise ValueError('Invalid foot track')
            prev=t
    titles = [(a,b,s,captions(s,w,cfg.get('font'))) for a,b,s in cfg.get('titles',[])]
    stops = {}
    cues = {}
    for p in cfg.get('pauses',[]):
        k = round(p['at']*fps)
        if not max(stops,default=0)+.4*fps<=k<n or p['hold']<1:
            raise ValueError('Check freeze timing')
        zone = np.int32(p['zone'])
        if not cv.isContourConvex(zone) or cv.pointPolygonTest(zone,tuple(p['target']),False)<0 or p['ball']==p['target']:
            raise ValueError('Aim inside a convex space from a distinct ball position')
        stops[k]=round(p['hold']*fps)
        for i in range(k-round(.4*fps),k+1):
            cues[i]=(p,(i-k)/fps)
    radius = cfg.get('radius',w*.021)
    last_visible_start = [0.]
    camera = []
    center = np.array([w/2,h/2])
    for i in range(n):
        t = i/fps
        track = next((s for s in spans if s[0][0]<=t<=s[-1][0]),None)
        z = interp(cfg.get('zoom',[[0,1]]),t)[0]
        pos = interp(track,t)-[0,h*.09] if track else center
        if not track:
            z = 1
        camera.append([*pos,z])
    kernel = max(3,round(fps*.5)//2*2+1)
    camera = cv.GaussianBlur(np.array(camera,float),(1,kernel),0)
    for k in stops:
        p = cues[k][0]
        pts = np.vstack([p['zone'],p['ball'],camera[k,:2],camera[k,:2]+[0,h*.09]])
        lo,hi = pts.min(0),pts.max(0)
        z = max(1,min(camera[k,2],*([w,h]/(hi-lo+[.12*w,.24*h]))))
        target = np.clip(camera[k,:2],hi-center/z+[.05*w,.1*h],lo+center/z-[.05*w,.1*h])
        for i in range(max(0,k-round(.4*fps)),min(n,k+round(.4*fps)+1)):
            camera[i] += (np.r_[target,z]-camera[i])*ease(1-abs(i-k)/(.4*fps))
    for row in camera:
        row[:2] = np.clip(row[:2],center/row[2],2*center-center/row[2])
    with tempfile.TemporaryDirectory() as tmp:
        video = Path(tmp)/'clip.mp4'
        cmd = ['ffmpeg','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}',
               '-r',str(fps),'-i','-','-c:v','libx264','-pix_fmt','yuv420p','-crf','16',video]
        with sp.Popen(cmd,stdin=sp.PIPE) as proc:
            for i in range(n):
                ok,raw = cap.read()
                if not ok:
                    raise ValueError(f'Missing frame {i}')
                p,age = cues.get(i,(None,0))
                for extra in range(stops.get(i,0)+1):
                    proc.stdin.write(annotate(raw,i,p,age+extra/fps))
        if proc.returncode:
            raise RuntimeError('Video encoding failed')
        mux(video,args.output,n)
