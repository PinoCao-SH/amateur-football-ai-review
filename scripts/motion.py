"""Render one CFR shot with timed, keyframed overlays. Python 3, Pillow, FFmpeg."""
import json, math, subprocess as sp, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageColor, ImageFont

def pos(keys,t):
    if not keys[0][0]<=t<=keys[-1][0]: return None
    for (a,x,y),(b,u,v) in zip(keys,keys[1:]):
        if a<=t<=b:
            f=(t-a)/(b-a)
            return x+(u-x)*f,y+(v-y)*f
    return keys[0][1:]

def draw(frame,t,c):
    w,h=frame.size
    S=4
    scale=w/c['width']
    k=scale*S
    pts={i:tuple(round(x*k) for x in p) for i,keys in c['tracks'].items() if (p:=pos(keys,t))}
    def px(n):return max(1,round(k*n))
    size=w*S,h*S
    layer=Image.new('RGBA',size)
    d=ImageDraw.Draw(layer)
    zoom=[]
    for a,b,kind,team,ids,*opts in c['events']:
        if not a<=t<b or any(i not in pts for i in ids):continue
        P=[pts[i] for i in ids]
        x,y=P[0]
        fade=min(1,(t-a)/.14,(b-t)/.18)
        grow=min(1,(t-a)/.42)
        color=ImageColor.getrgb(c['colors'][team])
        def ink(alpha=255,rgb=color):return (*rgb,round(alpha*fade))
        dark=ink(205,(6,17,29))
        if kind=='zoom':
            zoom.append((x//S,y//S,color,fade))
        elif kind=='beam':
            for j in range(48):
                z=px(125*j/48)
                r=px(19+j*.18)
                d.rectangle((x-r,y-z-px(3),x+r,y-z),fill=ink(90-1.85*j,(255,255,235)))
        elif kind=='zone':
            mask=Image.new('L',size)
            ImageDraw.Draw(mask).polygon(P,255)
            base=Image.new('RGBA',size,ink(33))
            pen=ImageDraw.Draw(base)
            for i in range(-size[1],size[0],px(10)):
                pen.line((i,0,i+size[1],size[1]),ink(125),px(1.3))
            layer.paste(base,mask=mask)
            d.line(P+[P[0]],ink(),px(2))
        elif kind=='ring':
            r=px((opts[0] if opts else 20)*(.72+.28*grow))
            for j in range(10,0,-1):
                q=r+px(j)
                d.ellipse((x-q,y-q*.34,x+q,y+q*.34),outline=ink(100-9*j),width=px(1))
            box=x-r,y-r*.33,x+r,y+r*.33
            d.ellipse(box,ink(48),dark,px(4))
            d.ellipse(box,outline=ink(),width=px(2.6))
            ang=(t-a)*115
            for off in (0,180):d.arc(box,ang+off,ang+off+53,ink(245,(255,255,255)),px(2))
        elif kind=='tag':
            font=ImageFont.truetype(c['font'],px(15))
            text=opts[0]
            y-=px(68)
            r=font.getlength(text)/2+px(9)
            d.rounded_rectangle((x-r,y-px(13),x+r,y+px(13)),px(4),dark)
            d.line((x-r,y+px(13),x+r,y+px(13)),ink(),px(2))
            d.text((x,y),text,ink(255,(255,255,255)),font=font,anchor='mm')
        elif kind in ('link','run','pass','guide'):
            for (x,y),(u,v) in zip(P,P[1:]):
                L=math.hypot(u-x,v-y)
                if L<1:continue
                dx,dy=(u-x)/L,(v-y)/L
                def point(s,j=0):return x+s*dx-j*dy,y+s*dy+j*dx
                end=L*grow
                dashed=kind in ('run','guide')
                arrow=kind in ('run','pass')
                stop=max(0,end-px(9)) if arrow else end
                step=px(19) if dashed else int(L)+1
                for z in range(0,int(stop),step):
                    seg=[point(z),point(min(stop,z+px(11) if dashed else stop))]
                    d.line(seg,dark,px(5))
                    d.line(seg,ink(),px(3))
                if arrow and end>px(12):
                    d.polygon([point(end),point(end-px(15),px(7)),point(end-px(11)),point(end-px(15),-px(7))],ink(),dark,width=px(.7))
        else:raise ValueError(kind)
    small=layer.resize(frame.size,Image.Resampling.LANCZOS)
    frame=Image.alpha_composite(frame.convert('RGBA'),small).convert('RGB')
    for x,y,col,f in zoom:
        r=max(1,min(w//10,h//6))
        x=max(r,min(w-r,x)); y=max(r//2,min(h-r//2,y-r//4))
        patch=frame.crop((x-r,y-r//2,x+r,y+r//2)).resize((4*r,2*r))
        ImageDraw.Draw(patch).rectangle((0,0,4*r-1,2*r-1),outline=col,width=3)
        left=12 if x>w/2 else w-4*r-12
        frame.paste(patch,(left,12),Image.new('L',patch.size,int(f*255)))
    return frame

def main(src,plan,out):
    if Path(src).resolve()==Path(out).resolve():raise ValueError('Choose a new output')
    c=json.loads(Path(plan).read_text(encoding='utf8'))
    for keys in c['tracks'].values():
        if not keys or any(a[0]>=b[0] for a,b in zip(keys,keys[1:])):raise ValueError('Check time order')
    for e in c['events']:
        if not set(e[4])<=c['tracks'].keys():raise ValueError(e)
    info=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_streams','-of','json',src]))['streams'][0]
    w,h,f=info['width'],info['height'],info['avg_frame_rate']
    num,den=map(int,f.split('/'))
    raw=['-f','rawvideo','-pix_fmt','rgb24']
    ff=['ffmpeg','-v','error']
    with sp.Popen(ff+['-noautorotate','-i',src,'-map','0:v:0','-vf','fps='+f]+raw+['-'],stdout=sp.PIPE) as dec, sp.Popen(ff+['-n']+raw+['-s',f'{w}x{h}','-r',f,'-i','-','-i',src,'-map','0:v','-map','1:a?','-c:a','aac','-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',out],stdin=sp.PIPE) as enc:
        i=0
        while buf:=dec.stdout.read(w*h*3):
            enc.stdin.write(draw(Image.frombytes('RGB',(w,h),buf),i*den/num,c).tobytes())
            i+=1
        enc.stdin.close()
        if dec.wait() or enc.wait() or not i:raise RuntimeError('Render failed')
if __name__=='__main__':main(*sys.argv[1:])
