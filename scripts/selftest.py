from timeline import validate,map_time
from review import rank
import json,copy
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=dict(width=480,strict=True,segments=[[0,6,1],[6,6,2],[6,11,1]],anchors=[dict(name='test',source=6,segment=1,visual=6)],teams=dict(a='W',b='W',c='R'),colors=dict(W='#FFFFFF',R='#FF0000'),tracks={k:[[i/4,x,100] for i in range(53)] for k,x in zip('abc',[50,130,230])},events=[[0,13,'ring',key,[k]] for k,key in zip('abc','WWR')]+[[0,13,'link','W',['a','b']]])
validate(p,13,16/9)
assert map_time(p['segments'],7,2)==9
for name in ['team','lost','time','late','xy']:
 a=copy.deepcopy(p)
 if name=='team':a['events'][3][4]=['a','c']
 if name=='lost':del a['tracks']['a'][-3:]
 if name=='time':a['anchors'][0]['voice']=6.3
 if name=='late':a['events'][1][1]=14
 if name=='xy':a['tracks']['b'][0][1]=501
 try:validate(a,13,16/9)
 except ValueError as e: print(name,e)
 else:raise Exception(name)
d=json.loads((root/'references/production.md').read_text().split('```json')[1].split('```')[0])
assert rank(d)[0]['total']==75.5

print('OK: timeline, validation, ranking')
