"""One command to produce reviewable football reels. Dependencies: OpenCV, NumPy, ffmpeg."""
from pathlib import Path
import argparse, json, subprocess as sp, hashlib, sys
import cv2 as cv
import numpy as np
from review import info,write

def run(*args):
    sp.run(['ffmpeg','-nostdin','-v','error','-n',*map(str,args)],check=True)
def prep(src,root):
    f=Path(src);sig=[str(f.resolve()),f.stat().st_size,f.stat().st_mtime_ns]
    cache=root/'source.json';video=root/'proxy.mp4';audio=root/'a.raw'
    if cache.exists():
        if json.loads(cache.read_text())!=sig:raise ValueError('Different source. Use a new directory.')
    else:
        if video.exists() or audio.exists():raise FileExistsError('unverified cache')
        write(cache,sig)
    streams=info(src);vid=next(x for x in streams if x['codec_type']=='video')
    duration=float(vid['duration'])
    if not video.exists():
        tail=['-map','0:a:0','-ac','1','-ar','8000','-af','aresample=8000,asetpts=N/SR/TB','-f','s16le',audio] if any(x['codec_type']=='audio' for x in streams) else []
        run('-i',src,'-map','0:v:0','-vf','fps=3,scale=384:216:flags=fast_bilinear','-c:v','libx264','-preset','ultrafast','-crf','16','-g','9',video,*tail)
    return duration
def scan(root,duration):
    v=cv.VideoCapture(str(root/'proxy.mp4'))
    metrics=[];prev=None;views=[]
    while True:
        ok,f=v.read()
        if not ok:break
        views.append(cv.resize(f,(24,14),interpolation=cv.INTER_AREA)[2:10])
        a=cv.resize(f,(192,108))[14:100]
        g=cv.cvtColor(a,cv.COLOR_BGR2GRAY)
        if prev is None:prev=g
        # Best translation removes most broadcast camera motion.
        costs=cv.matchTemplate(g,prev[4:-4,18:-18],cv.TM_SQDIFF)
        x,y=cv.minMaxLoc(costs)[2]
        d=cv.absdiff(g[y:y+78,x:x+156],prev[4:-4,18:-18])
        motion=np.minimum(d,55).mean()
        grass=(a[:,:,1].astype(float)>a[:,:,2]*1.09)&(a[:,:,1]>a[:,:,0])
        activity=((d>30)&grass[y:y+78,x:x+156]).mean()
        metrics.append((motion,activity,abs(x-18),grass.mean()))
        prev=g
    v.release()
    if abs(len(metrics)/3-duration)>1:raise ValueError('proxy incomplete; use a new output directory')
    data=np.array(metrics);audio=np.zeros(len(data))
    if (root/'a.raw').exists():
        raw=np.memmap(root/'a.raw',dtype='<i2',mode='r')
        sections=np.arange(len(data)+1)*8000//3
        for j,(a,b) in enumerate(zip(sections,sections[1:])):
            if a<len(raw):audio[j]=np.log1p(np.std(raw[a:b]))
    np.save(root/"views.npy",np.array(views,dtype="float32"))
    np.savez(root/'metrics.npz',data=data,audio=audio)
    return data,audio
def rank_motion(data,audio):
    def avg(x,k):return np.convolve(x,np.ones(min(k,len(x)))/min(k,len(x)),'same')
    def z(x):return ((x-np.median(x))/(np.std(x)+.001)).clip(-2,3)
    flow,live,pan,grass=data.T
    crowd=z(avg(audio,4)-avg(audio,90))+.35*z(avg(audio,6))
    base=.35*z(avg(flow,6))+.65*z(avg(live,7))+.4*z(avg(pan,10))
    score=.62*avg(base,12)+.38*np.roll(base,7)+.95*np.roll(crowd,-3)-.4*np.maximum(0,z(avg(pan,4))-1)
    score[:24]=score[-18:]=-20
    score[grass<.17]=-20
    return score
def select(score,n,gap=24):
    ids=[]
    for j in np.argsort(-score):
        if score[j]<=-19:break
        if all(abs(i-j)>=gap*3 for i in ids):ids.append(int(j))
        if len(ids)>=n:break
    return ids
def sheet(root,ids,name):
    v=cv.VideoCapture(str(root/'proxy.mp4'))
    for k in range(0,len(ids),20):
        rows=[]
        for j in ids[k:k+20]:
            imgs=[]
            for off in (-8,0,6):
                v.set(1,max(0,j+off));ok,f=v.read()
                if ok:imgs.append(cv.resize(f,(208,117)))
                else:imgs.append(np.zeros((117,208,3),np.uint8))
            row=np.hstack(imgs);cv.putText(row,str(round(j/3,1)),(3,109),0,.52,(0,255,255),2)
            rows.append(row)
        while len(rows)%2:rows.append(np.zeros_like(rows[0]))
        cv.imwrite(str(root/f'{name}-{k//20}.jpg'),np.hstack([np.vstack(rows[::2]),np.vstack(rows[1::2])]))
    v.release()
def similar(root,seed,limit=80):
    # Search for appearance only. No identity inferred from team color.
    t,x,y,w,h=seed
    v=cv.VideoCapture(str(root/'proxy.mp4'));v.set(1,round(t*3));ok,f=v.read()
    if not ok:raise ValueError('seed time')
    patch=f[y:y+h,x:x+w]
    if patch.size==0:raise ValueError('seed box')
    def feature(im):
        im=cv.resize(im,(14,20),interpolation=cv.INTER_AREA)
        a=cv.cvtColor(im,cv.COLOR_BGR2GRAY).astype(float)
        return (a-a.mean())/(a.std()+1)
    ref=feature(patch)
    lab=cv.cvtColor(patch,cv.COLOR_BGR2LAB)
    med=np.median(lab.reshape(-1,3),axis=0)
    lo=np.maximum(med-[63,23,23],0).astype('uint8')
    hi=np.minimum(med+[65,23,23],255).astype('uint8')
    v.set(1,0);cands=[];i=-1
    while True:
        ok,f=v.read()
        if not ok:break
        i+=1
        mask=cv.inRange(cv.cvtColor(f,cv.COLOR_BGR2LAB),lo,hi)
        mask[:40]=0;mask[202:]=0
        for cont in cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]:
            u,b,W,H=cv.boundingRect(cont)
            if H<max(10,h*.45) or H>h*1.9 or not .34<W/H<1.7 or cv.contourArea(cont)<W*H*.38:continue
            width=round(H*w/h);cx=u+W//2
            if cx<width or cx+width>384:continue
            crop=f[b:b+H,cx-width//2:cx-width//2+width]
            similarity=(ref*feature(crop)).mean()
            cands.append((round(float(similarity),4),i,cx,b,H))
    v.release()
    hits=[]
    for s,i,u,b,H in sorted(cands,reverse=True):
        if all(abs(i-a['frame'])>=24 for a in hits):
            hits.append(dict(frame=i,seconds=round(i/3,3),x=u,y=b,height=H,similarity=s,confirmed=False))
        if len(hits)==limit:break
    write(root/'possible.json',hits)
    return hits

def render(src,cuts,out):
    import tempfile
    streams=info(src)
    audio=any(s['codec_type']=='audio' for s in streams)
    vid=next(s for s in streams if s['codec_type']=='video')
    W,H=vid['width'],vid['height']
    if not cuts:raise ValueError('No candidates')
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        for i,c in enumerate(cuts):
            args=['-ss',c['start'],'-t',round(c['end']-c['start'],4),'-i',src]
            args+=['-map','0:v:0','-map','0:a:0?']
            if 'hit' in c:
                import motion
                tracks={str(k):ks for k,ks in enumerate(c['spans'])}
                plan=dict(width=W,strict=True,tracks=tracks,teams={k:'kit' for k in tracks},
                          colors={'kit':c['kit']},events=[[ks[0][0],ks[-1][0],'ring','kit',[k],c['radius']] for k,ks in tracks.items()])
                intermediate=folder/'cut.mp4'
                run(*args,'-c:v','libx264','-preset','ultrafast','-crf',12,'-c:a','aac',intermediate)
                write(folder/'plan.json',plan)
                motion.main(intermediate,folder/'plan.json',folder/f'{i}.mp4')
                intermediate.unlink()
                continue
            run(*args,'-c:v','libx264','-preset','veryfast','-crf',18,'-pix_fmt','yuv420p','-c:a','aac','-b:a','160k',folder/f'{i}.mp4')
        (folder/'list').write_text(''.join(f'file {i}.mp4\n' for i in range(len(cuts))))
        run('-f','concat','-i',folder/'list','-c','copy','-movflags','+faststart',out)
    write(out.with_suffix('.json'),cuts)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('source');p.add_argument('cache',type=Path);p.add_argument('out',type=Path)
    group=p.add_mutually_exclusive_group()
    group.add_argument('--views',type=float,nargs='+')
    group.add_argument('--seed',type=int,nargs=5)
    group.add_argument('--confirmed',type=Path)
    p.add_argument('--count',type=int,default=6)
    a=p.parse_args();root=a.cache;root.mkdir(parents=True,exist_ok=True)
    duration=prep(a.source,root)
    if a.seed:
        if (root/'possible.json').exists():p.error('existing player search; choose another cache')
        hits=similar(root,a.seed,96)
        sheet(root,[h['frame'] for h in hits],'players')
        return
    if a.confirmed:
        hits=json.loads((root/'possible.json').read_text())
        cuts=json.loads(a.confirmed.read_text())
        for c in cuts:
            if not c.get('reason','').strip() or not c.get('kit') or not c.get('spans') or c.get('radius',0)<=0:
                p.error('need verified contribution, jersey color, positive radius and foot tracks')
            last=0
            for ks in c['spans']:
                if len(ks)<2 or ks[0][0]<last or ks[-1][0]>c['end']-c['start']+.001 or any(b[0]-a[0]>.351 for a,b in zip(ks,ks[1:])):
                    p.error('check track intervals, order and gaps')
                last=ks[-1][0]
            if c.get('confirmed') is not True or not 0<=c['hit']<len(hits) or not 0<=c['start']<=hits[c['hit']]['seconds']<c['end']<=duration:
                p.error('unverified player or invalid range')
    else:
        if not (root/'metrics.npz').exists() or not (root/'views.npy').exists():scan(root,duration)
        m=np.load(root/'metrics.npz')
        s=rank_motion(m['data'],m['audio'])
        pools=[]
        if a.views:
            views=np.load(root/'views.npy')
            for t in a.views:
                if not 0<=round(t*3)<len(s):p.error('view outside source')
                d=np.abs(views-views[round(t*3)]).mean((1,2,3))
                pools.append(select(.68*np.minimum(s,2.8)-d/5,max(20,a.count),45))
        else:pools=[select(s,max(20,a.count),30)]
        ids=[]
        for k in range(max(map(len,pools))):
            for pool in pools:
                if k<len(pool) and all(abs(j-pool[k])>=45 for j in ids):ids.append(pool[k])
        sheet(root,ids,'team')
        write(root/'team-peaks.json',[round(j/3,3) for j in ids])
        cuts=[dict(start=round(j/3-7,3),end=round(j/3+4,3),peak=round(j/3,3)) for j in sorted(ids[:a.count])]
    render(a.source,cuts,a.out)
if __name__=='__main__':main()
