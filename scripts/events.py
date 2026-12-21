"""Evidence-backed player reels. All times are source seconds."""
import argparse
from collections import Counter, defaultdict
import glob
import json
import math
from pathlib import Path
import re
import subprocess as sp
import tempfile
import time

from PIL import Image, ImageDraw, ImageFont

DEFENSE = "抢断 拦截 解围 封堵 补位 扑救".split()
TYPES = DEFENSE + "接球 推进 传球 关键传球 助攻 进球 射门 跑位".split()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def label(value):
    return isinstance(value, str) and value.strip() and value.isprintable()


def compile_events(data, duration):
    roster = data['players']
    require(isinstance(roster, dict), 'players')
    for k, v in roster.items():
        require(re.fullmatch('[0-9]{1,3}', k) and str(int(k)) == k and
                label(v) and len(v) <= 12, '号码或昵称有误')
    seen, last, accepted, pending = set(), {}, [], []
    totals = defaultdict(Counter)
    for e in sorted(data['events'], key=lambda x: x['at']):
        key, p, kind = e['id'], e.get('player'), e['type']
        require(label(key) and key not in seen, '事件编号重复或为空')
        seen.add(key)
        a, t, b = e['start'], e['at'], e['end']
        require(all(type(x) in (int, float) and math.isfinite(x) for x in (a,t,b))
                and 0 <= a <= t < b <= duration, key+' 时间越界')
        if e['status'] == 'rejected':
            continue
        if e['status'] == 'pending':
            pending.append(e)
            continue
        require(e['status'] == 'confirmed' and p in roster and kind in TYPES
                and label(e.get('identity')) and label(e.get('evidence')), key+' 缺少核验信息')
        require(t - last.get(p, -10) >= 1, key+' 疑似同一动作重复计数，请复核')
        last[p] = t
        if 'award' in e:
            require(label(e['award']) and len(e['award']) <= 8, key+' 奖项须为1到8个字')
        totals[p][kind] += 1
        accepted.append(dict(e, count=totals[p][kind], name=roster[p]))
    return dict(scope='所选片段已核实事件', totals=dict(totals), events=accepted, pending=pending)


def groups(events):
    result = defaultdict(list)
    for e in events:
        result['team'].append(e)
        result['player-'+e['player']].append(e)
        if e['type'] in DEFENSE:
            result['defense'].append(e)
    return result


def windows(events):
    spans = []
    for e in sorted(events, key=lambda x: x['start']):
        if spans and e['start'] <= spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], e['end'])
            spans[-1][2].append(e)
        else:
            spans.append([e['start'], e['end'], [e]])
    return spans


def card(e, dest, font):
    img = Image.new('RGBA', (840, 180))
    d = ImageDraw.Draw(img)
    mint = '#70f3bf'
    d.rounded_rectangle((0,0,839,179), 24, '#0a1929f5')
    d.rounded_rectangle((18,18,162,161), 16, mint)
    def write(x,y,s,size,width,color,anchor='lm'):
        while size >= 16:
            ft = ImageFont.truetype(font, size)
            if ft.getlength(s) <= width:
                d.text((x,y), s, font=ft, fill=color, anchor=anchor)
                return
            size -= 2
        raise ValueError('请缩短昵称')
    write(90,87,e['player'],84,130,'#0a1929','mm')
    write(196,56,e['name'],50,315,'white')
    write(196,125,'片段累计   /   '+e['type']+'  '+str(e['count'])+' 次',34,430,'#b3c6d7')
    write(805,60,e['type']+'  +1',48,284,mint,'rm')
    if e.get('award'):
        write(805,125,e['award'],30,205,mint,'rm')
    else:
        d.line((646,126,803,126),fill=mint,width=6)
    img.save(dest)


def ff(*args):
    sp.run(['ffmpeg','-nostdin','-loglevel','error','-n',*map(str,args)],check=True)


def draft(scan):
    """Do not turn motion scores into football facts."""
    rows = []
    for i,c in enumerate(scan['candidates']):
        a,b = c['window']
        rows.append(dict(id=f'C{i+1:04}', start=a, at=c['center'], end=b,
                         player=None, type=None, identity='', evidence='', status='pending'))
    a,b = scan['range']
    blocks = [dict(start=t,end=min(t+30,b),reviewed=False)
              for t in (a+i*30 for i in range(math.ceil((b-a)/30)))]
    return dict(source=Path(scan['source']).name, players={}, blocks=blocks, events=rows)


def summaries(events, font):
    scores = defaultdict(Counter)
    for e in events:
        scores[(e['player'],e['name'])][e['type']] += 1
    rows = []
    for (number,name),counts in scores.items():
        values = [f'{kind}  {n}' for kind,n in counts.items()]
        for i in range(0,len(values),3):
            rows.append((number,name,'    '.join(values[i:i+3])))
    for offset in range(0,len(rows),5):
        img = Image.new('RGB',(1280,720),'#0a1929')
        d = ImageDraw.Draw(img)
        def put(x,y,txt,size,color='white',width=1100):
            while size > 10:
                ft = ImageFont.truetype(font,size)
                if ft.getlength(txt) <= width:
                    d.text((x,y),txt,font=ft,fill=color,anchor='lm')
                    return
                size -= 1
            raise ValueError('数据过长')
        put(78,82,'片段回顾',54)
        put(82,149,'仅统计本片中已核实的动作',26,'#a8bcd0')
        for i,(num,name,values) in enumerate(rows[offset:offset+5]):
            y = 235+i*92
            d.line((80,y-44,1200,y-44),fill='#294158',width=2)
            put(80,y,num,40,'#70f3bf',95)
            put(190,y,name,36,width=320)
            put(560,y,values,34,width=638)
        yield img


def render(src, events, out, font, audio, width, height, tmp):
    # Reuse the same source seconds across cuts, with no inserted freezes.
    parts = []
    w = 2*round(min(width*.42,height*.84)/2)
    for i,(a,b,items) in enumerate(windows(events)):
        b = a + max(1,round((b-a)*30))/30
        args = ['-ss',a,'-t',b-a,'-i',src]
        filters = ['[0:v]fps=30,setpts=PTS-STARTPTS[v0]']
        lanes = [0.0]*4
        for j,e in enumerate(sorted(items,key=lambda x:x['at'])):
            png = tmp / (str(j)+'.png')
            card(e,png,font)
            start = e['at']-a
            require(b-a-start >= .95,'动作后请保留至少一秒画面')
            stop = min(b-a,start+2.6)
            lane = next((k for k,x in enumerate(lanes) if x <= start),None)
            require(lane is not None,'同屏事件过多，请分段')
            lanes[lane] = stop
            args += ['-i',png]
            filters += [f'[{j+1}:v]scale={w}:-2,format=rgba[c{j}]',
                        f"[v{j}][c{j}]overlay=x='0.035*W-w*pow(max(0,1-(t-{start})/0.24),3)':"
                        f"y='0.055*H+{lane}*1.10*h':enable='between(t,{start},{stop})'[v{j+1}]"]
        if not audio:
            args += ['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
        part = tmp / f'{i}.mkv'
        ff(*args,'-filter_complex',';'.join(filters),'-map',f'[v{len(items)}]',
           '-map','0:a:0' if audio else f'{len(items)+1}:a',
           '-af','aresample=48000:async=1:first_pts=0,apad','-t',b-a,
           '-c:v','libx264','-preset','veryfast','-crf',17,'-pix_fmt','yuv420p',
           '-c:a','pcm_s16le','-ac',2,'-ar',48000,part)
        parts.append(part)
    for index,img in enumerate(summaries(events,font)):
        still = tmp/f'end{index}.png'
        img.save(still)
        part = tmp/f'end{index}.mkv'
        ff('-loop',1,'-framerate',30,'-i',still,'-f','lavfi','-i','anullsrc=r=48000:cl=stereo',
           '-t',3,'-vf',f'scale={width}:{height}:force_original_aspect_ratio=decrease,'
           f'pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1','-c:v','libx264',
           '-preset','veryfast','-crf',17,'-pix_fmt','yuv420p','-c:a','pcm_s16le',part)
        parts.append(part)
    listing = tmp/'clips.txt'
    listing.write_text(''.join(f'file {part.name}\n' for part in parts))
    ff('-f','concat','-i',listing,'-c:v','copy','-c:a','aac','-movflags','+faststart',out)


def evidence(src, events, out):
    """One timestamped strip per proposal, including manually added events."""
    try:
        import cv2
    except ImportError:
        cv2 = None
    cap = cv2.VideoCapture(str(src)) if cv2 else None
    require(cap is None or cap.isOpened(),'无法打开录像')
    try:
        for i,e in enumerate(events):
            t = e['at']
            a,b = e['start'],e['end']
            times = [max(a,t-2),max(a,t-.5),t,min(b-.05,t+.5),min(b-.05,t+2)]
            strip = Image.new('RGB',(1600,208),'#0a1929')
            d = ImageDraw.Draw(strip)
            for j,target in enumerate(times):
                if cap is None:
                    from io import BytesIO
                    raw = sp.check_output(['ffmpeg','-v','error','-ss',str(max(0,target)),
                                           '-i',str(src),'-frames:v','1','-f','image2pipe',
                                           '-vcodec','png','-'])
                    pic = Image.open(BytesIO(raw)).convert('RGB')
                else:
                    cap.set(cv2.CAP_PROP_POS_MSEC, max(0,target)*1000)
                    ok,frame = cap.read()
                    if not ok:
                        raise ValueError(f'取帧失败 {target}')
                    pic = Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
                pic.thumbnail((318,180))
                strip.paste(pic,(320*j,0))
                d.text((320*j+8,184),f'{i+1:04}   {target:.2f}s',fill='#70f3bf')
            e['strip'] = f'proof-{i+1:04}.jpg'
            strip.save(out/e['strip'],quality=91)
    finally:
        if cap is not None:
            cap.release()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('source', type=Path)
    ap.add_argument('ledger',type=Path)
    ap.add_argument('output',type=Path)
    ap.add_argument('--render',action='store_true')
    ap.add_argument('--font')
    ap.add_argument('--proof',action='store_true')
    ap.add_argument('--prepare',action='store_true')
    args = ap.parse_args()
    started = time.monotonic()
    src = args.source.resolve()
    require(not (args.prepare and (args.proof or args.render)), '先生成清单，再取证或渲染')
    if args.prepare:
        scan = json.loads(args.ledger.read_text(encoding='utf8'))
        require(Path(scan['source']).resolve()==src,'扫描源不匹配')
        with args.output.open('x',encoding='utf8') as f:
            json.dump(draft(scan),f,ensure_ascii=False,indent=2)
        return
    probe = json.loads(sp.check_output(['ffprobe','-v','error','-show_streams',
                                        '-of','json',src]))
    v = next(x for x in probe['streams'] if x['codec_type']=='video')
    audio = any(x['codec_type']=='audio' for x in probe['streams'])
    data = json.loads(args.ledger.read_text(encoding='utf8'))
    require(data['source']==src.name,'录像文件名不一致')
    result = compile_events(data,float(v['duration']))
    result.update(source=src.name, original_audio=audio,
                  unchecked=[x for x in data.get('blocks',[]) if x['reviewed'] is not True])
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    if args.proof:
        evidence(src,result['events']+result['pending'],out)
    report = out/'review.json'
    def save():
        result['seconds'] = round(time.monotonic()-started,2)
        report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    save()
    if args.render and result['events']:
        fonts = glob.glob('/System/Library/AssetsV2/*/*/AssetData/PingFang.ttc')
        font = args.font or (fonts and fonts[0])
        require(font,'请用 --font 指定中文字体')
        result['reels'] = {}
        cache = {}
        for name,items in groups(result['events']).items():
            ids = tuple(x['id'] for x in items)
            if ids not in cache:
                with tempfile.TemporaryDirectory() as temp:
                    path = out/(name+'.mp4')
                    render(src,items,path,font,audio,v['width'],v['height'],Path(temp))
                    cache[ids] = path.name
            result['reels'][name] = cache[ids]
            save()


if __name__ == '__main__':
    main()
