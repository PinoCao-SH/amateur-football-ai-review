"""Compile source-time cues to edit time, validate shot plan before rendering."""
def require(ok,msg):
    if not ok:raise ValueError(msg)
def map_time(parts,t,segment):
    cursor=0
    for i,(a,b,rate) in enumerate(parts):
        require(0<=a<=b and rate>0,'invalid segment')
        if segment==i:
            require(a<=t<=b,'anchor outside segment')
            return cursor+(t-a)/rate
        cursor+=(b-a)/rate if b>a else rate
    raise ValueError('unknown segment')
def validate(c,duration,aspect):
    w=c['width'];h=w/aspect
    for name,ks in c['tracks'].items():
        require(ks and all(a[0]<b[0] for a,b in zip(ks,ks[1:])),'key order '+name)
        for t,x,y in ks:require(0<=x<w and 0<=y<h and t>=0,'outside frame '+name)
    times=c.get('segments')
    if times:
        require(abs(sum((b-a)/r if b>a else r for a,b,r in times)-duration)<.08,'edit duration')
        for i,(a,b,r) in enumerate(times):map_time(times,b,i)
    for anchor in c.get('anchors',[]):
        t=map_time(times,anchor['source'],anchor['segment'])
        for key in ('visual','voice'):
            if key in anchor:require(abs(anchor[key]-t)<=.15,'sync '+anchor['name'])
    teams=c.get('teams',{})
    for a,b,kind,team,ids,*opts in c['events']:
        require(0<=a<b<=duration+.04 and team in c['colors'],'time/color')
        require(len(ids)>={'zone':3,'link':2,'run':2,'pass':2,'guide':2}.get(kind,1),'anchors')
        if kind=='link':require(len({teams[x] for x in ids if x in teams})<=1,'opponents linked')
        if kind=='ring' and ids[0] in teams:require(teams[ids[0]]==team,'wrong team')
        for name in ids:
            ks=c['tracks'][name]
            require(ks[0][0]<=a and ks[-1][0]>=b-.001,'track coverage '+name)
            if c.get('strict'):
                for u,v in zip(ks,ks[1:]):
                    if u[0]<b and v[0]>a and u[1:]!=v[1:]:
                        require(v[0]-u[0]<=.35,'sparse track '+name)
                if kind in ('link','ring'):require(name in teams,'missing team')
