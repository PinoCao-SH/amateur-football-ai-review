"""Optional OpenCV helpers. One continuous view, no cuts. Results are proposals."""
import json,sys
from pathlib import Path
import cv2 as cv
import numpy as np
def project(pairs,points):
    a,b=map(lambda x:np.float32(x),zip(*pairs))
    if len(a)<4 or min(cv.contourArea(cv.convexHull(q)) for q in (a,b))<1e-6:raise ValueError('anchors')
    H,mask=cv.findHomography(a,b,0)
    if H is None:raise ValueError('singular')
    def warp(x):return cv.perspectiveTransform(np.float32(x).reshape(-1,1,2),H).reshape(-1,2)
    if np.max(np.linalg.norm(warp(a)-b,axis=1))>4:raise ValueError('check calibration')
    return warp(points).tolist()
def follow(src,box,foot,frames):
    v=cv.VideoCapture(src);fps=v.get(cv.CAP_PROP_FPS);ok,im=v.read()
    if not ok:raise ValueError('source')
    prev=cv.cvtColor(im,cv.COLOR_BGR2GRAY);mask=np.zeros_like(prev)
    x,y,w,h=box;mask[y:y+h,x:x+w]=255
    pts=cv.goodFeaturesToTrack(prev,80,.012,4,mask=mask)
    result=[[0,*foot]];status='complete'
    for i in range(1,frames):
        ok,im=v.read()
        if not ok or pts is None or len(pts)<5:status='lost';break
        g=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
        p,s,e=cv.calcOpticalFlowPyrLK(prev,g,pts,None)
        back,t,_=cv.calcOpticalFlowPyrLK(g,prev,p,None)
        good=((s*t>0)&(e<30)&(np.linalg.norm(back-pts,axis=2)<1.4)).ravel()
        delta=(p-pts)[good,0]
        if len(delta)<5:status='lost';break
        d=np.median(delta,axis=0)
        keep=np.linalg.norm(delta-d,axis=1)<3
        if keep.sum()<5 or keep.mean()<.6 or np.linalg.norm(d)>w*.45:status='ambiguous';break
        foot=np.asarray(foot)+np.median(delta[keep],axis=0)
        result.append([round(i/fps,6),*foot.tolist()])
        pts=p[good][keep];prev=g
    v.release()
    return {'status':status,'keys':result,'review':'verify feet, jersey and identity before use'}
if __name__=='__main__':
    data=json.loads(Path(sys.argv[2]).read_text())
    if sys.argv[1]=='project':out=project(**data)
    elif sys.argv[1]=='follow':out=follow(**data)
    else:raise ValueError('project or follow')
    print(json.dumps(out,ensure_ascii=False))
