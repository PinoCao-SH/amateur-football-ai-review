"""Validated, direction-normalized CSV to self-contained heatmap SVGs and JSON.
Requires numpy and opencv-python. One frame per sample time, one track per segment.
"""
import argparse
import base64
import csv
import json
import math
from pathlib import Path
from collections import defaultdict, Counter
from html import escape
import cv2
import numpy as np

def render(points, length, width, sigma, name):
    nx, ny = round(length*5), round(width*5)
    hist = np.histogram2d(points[:,1], points[:,0], bins=(ny,nx),
                          range=((-width/2,width/2),(-length/2,length/2)))[0]
    blur = cv2.GaussianBlur(hist,(0,0),sigmaX=sigma*nx/length,sigmaY=sigma*ny/width,borderType=cv2.BORDER_CONSTANT)
    h = round(900*width/length)
    density = cv2.resize(blur,(900,h),interpolation=cv2.INTER_CUBIC)
    scale = np.percentile(density,99.83) or density.max()
    t = np.clip(density/scale,0,1)**.74
    palette = [[35,104,66],[50,156,60],[110,198,37],[207,223,25],[255,205,23],[254,116,16],[241,42,24],[210,26,22]]
    rgb = np.stack([np.interp(t,[0,.085,.24,.44,.6,.74,.92,1],channel) for channel in zip(*palette)],axis=2)
    raw = cv2.imencode('.png',rgb[:,:,::-1].astype(np.uint8))[1]
    src = base64.b64encode(raw).decode()
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 {h}" width="900" height="{h}">
<title>{escape(name)}</title><image width="900" height="{h}" href="data:image/png;base64,{src}"/>
<g fill="none" stroke="white" stroke-width="2.5" opacity=".85">
<rect x="10" y="10" width="880" height="{h-20}"/><path d="M450 10V{h-10}"/>
<circle cx="450" cy="{h/2}" r="{h*.145}"/>
<path d="M10 {h*.23}h130v{h*.54}H10M890 {h*.23}h-130v{h*.54}H890"/>
</g><g fill="#071b2e" opacity=".91">
<rect x="284" y="21" width="332" height="60" rx="30"/>
<rect x="112" y="{h-71}" width="180" height="50" rx="12"/><rect x="608" y="{h-71}" width="180" height="50" rx="12"/>
</g><path fill="#F5C451" d="M474 47h79V34l36 17-36 17V55h-79Z"/>
<g fill="white" font-family="PingFang SC, sans-serif" font-weight="bold" font-size="32" text-anchor="middle">
<text x="387" y="62">进攻方向</text><text x="202" y="{h-35}">本方半场</text>
<text x="698" y="{h-35}">对方半场</text></g></svg>'''

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('csv',type=Path)
    ap.add_argument('-o',type=Path,required=True)
    ap.add_argument('--size',nargs=2,type=float,required=True,metavar=('L','W'))
    ap.add_argument('--teams',nargs=2,default=[])
    ap.add_argument('--min-visible',type=int,default=2)
    ap.add_argument('--sigma',type=float,default=1.5)
    ap.add_argument('--distance-fps',type=float,help='Opt in for verified metric trajectories only')
    args=ap.parse_args()
    length,width=args.size
    fps=args.distance_fps
    if not (1<width<=length<=200 and width/length>=.32 and 0<args.sigma<width and args.min_visible>=1):
        ap.error('Check dimensions, smoothing and visibility threshold')
    if fps is not None and not 0<fps<=240:
        ap.error('Invalid sampling rate')
    groups=defaultdict(list)
    with args.csv.open(encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            role,track=row['role'].strip(),row['track'].strip()
            t,x,y=map(float,(row['video_sec'],row['x_right'],row['y_down']))
            if not (role and track and math.isfinite(t) and t>=0 and abs(x)<=length/2 and abs(y)<=width/2):
                raise ValueError(f'Invalid sample: {row}')
            groups[role].append((track,t,x,y))
    if not groups or len(set(args.teams))!=len(args.teams) or not set(args.teams)<=groups.keys():
        ap.error('Missing data or unknown team labels')
    times=None
    if args.teams:
        times=set.intersection(*[{t for t,n in Counter(r[1] for r in groups[g]).items() if n>=args.min_visible} for g in args.teams])
        if not times:
            ap.error('No comparable team frames')
    results={}
    for i,(role,rows) in enumerate(groups.items(),1):
        team=role in args.teams
        if len({(r[0] if team else None,r[1]) for r in rows})!=len(rows):
            raise ValueError(f'Duplicate player/time in {role}. Resolve before rendering.')
        rows=sorted(r for r in rows if not team or r[1] in times)
        xy=np.array([r[2:] for r in rows])
        opp=round(float((xy[:,0]>0).mean()*100),1)
        result=dict(n=len(rows),opposition_pct=opp,own_or_halfway_pct=round(100-opp,1),svg=f'pitch_{i:02}.svg')
        if team:
            result['paired_frames']=len(times)
        elif fps:
            dist=seconds=0.
            for (a,t,x,y),(b,u,v,w) in zip(rows,rows[1:]):
                dt=u-t
                if a!=b or dt<=0 or dt>2.01/fps:
                    continue
                ds=math.hypot(v-x,w-y)
                if ds>6.5*dt:
                    continue
                seconds+=dt
                if ds>=.45*dt:
                    dist+=ds
            if seconds:
                result.update(visible_minutes=round(seconds/60,1),visible_km=round(dist/1000,1))
        results[role]=result
    args.o.mkdir(parents=True,exist_ok=True)
    for role,result in results.items():
        xy=np.array([r[2:] for r in groups[role] if role not in args.teams or r[1] in times])
        (args.o/result['svg']).write_text(render(xy,length,width,args.sigma,role),encoding='utf-8')
    (args.o/'stats.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':
    main()
