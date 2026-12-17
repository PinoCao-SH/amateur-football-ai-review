"""Perspective team marker. RGB input, radius in output pixels."""
import numpy as np

def stamp(frame,x,y,r,t,color,ratio=.38,tilt=-.055,mask=None):
    if r<=0 or not 0<ratio<=1:raise ValueError('invalid ring')
    h,w=frame.shape[:2]
    a,b=max(0,int(x-2.5*r)),max(0,int(y-2.5*r))
    roi=frame[b:int(y+2.5*r+1),a:int(x+2.5*r+1)]
    Y,X=np.indices(roi.shape[:2],dtype=float)
    X+=a-x;Y+=b-y
    v=(Y-tilt*X)/ratio
    d=np.hypot(X,v)/r
    rgb=roi.astype(float)
    # Use a supplied foreground matte when available. Fallback for green turf.
    if mask is not None:
        keep=mask[b:b+len(roi),a:a+roi.shape[1]]>0
    else:
        grass=(rgb[:,:,1]>rgb[:,:,0]+9)&(rgb[:,:,1]>rgb[:,:,2])
        keep=(Y<.06*r)&(abs(X)<.27*r)&~grass
    def over(c,alpha):
        rgb[:]+= (c-rgb)*np.clip(alpha,0,1)[:,:,None]
    over([255,255,222],.56*np.exp(-d*d*1.32)+.21*np.exp(-d*d*.47))
    for j in range(4,-1,-1):
        q=v-j*max(.38,r/65)/ratio
        rad=np.hypot(X,q)
        angle=(np.degrees(np.arctan2(q,X))-144*t-5)%60
        edge=np.minimum(np.minimum(rad-.73*r,1.04*r-rad),(np.minimum(angle,60-angle)-3.8)*r*.014)
        light=.93-.055*np.sin(angle*.052+q*1.625/r)+.064*np.cos((rad/r-.75)*21.45)
        face=np.clip(np.array(color)*light[:,:,None]+[0,4,8],0,255)
        side=np.array(color)*.52+[10,20,34]
        over([29,38,44] if j==4 else side if j else face,np.clip(.8*edge+.5,0,1)*(.65 if j==4 else 1))
    roi[~keep]=np.rint(rgb[~keep]).clip(0,255).astype('uint8')
