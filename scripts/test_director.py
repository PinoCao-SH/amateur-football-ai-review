"""End-to-end smoke test with synthetic grass, marker and on-field sound."""
import json
import subprocess as sp
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    src,plan,out = [root/x for x in ('input.mp4','plan.json','result.mp4')]
    sp.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=green:s=640x360:r=24:d=4',
            '-f','lavfi','-i','sine=duration=4:sample_rate=48000',src],check=True)
    cue = dict(hold=1.5,zone=[[80,150],[200,150],[200,220],[80,220]],ball=[450,165],target=[145,180])
    plan.write_text(json.dumps(dict(spans=[[[0,240,220],[4,320,220]]],
                    others=[[[.25,245,220],[.5,250,220]]],
                    zoom=[[0,1],[4,1.12]],pauses=[dict(at=t,**cue) for t in (1,3)])))
    sp.run([sys.executable,Path(__file__).with_name('director.py'),src,plan,out],check=True)
    v = cv2.VideoCapture(str(out))
    assert v.get(7)==168
    def frame(t):
        v.set(1,round(t*24))
        return v.read()[1]
    assert frame(.1).max()>190 and frame(.35).max()<160
    assert frame(1)[180,140,2]>90
    assert frame(1.1)[150:200,290:400,2].max()<90
    assert frame(2.2)[150:200,290:400,2].max()>190
    assert frame(2.65)[180,140,2]<50
    audio = np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',out,'-f','f32le','-']),np.float32)
    for idx,active in enumerate([True,False,False,True,True,False,True]):
        assert (np.std(audio[idx*48000+10000:idx*48000+20000])>.02)==active
    print('director OK')
