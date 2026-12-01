"""Audit registered parent/child mount transforms, including every well port."""
from pathlib import Path
import json,re
from functools import lru_cache
from collections import Counter
import numpy as np
from data import load,triangles
from scan import D,BASE,planes
from fix import patch

@lru_cache(maxsize=18)
def topfaces(key, corrected):
    d,b=load(BASE/(key+'.glb'))
    if corrected:d,b=patch(d,b,key)
    xyz,tags,local,desc=triangles(d,b)
    keep=xyz[:,:,1].ptp(axis=1)<.00025 if np.lib.NumpyVersion(np.__version__)<'2.0.0' else np.ptp(xyz[:,:,1],axis=1)<.00025
    q=xyz[keep];ta=tags[keep]
    wells=[]
    for n in d['nodes']:
        e=n.get('extras',{})
        m=re.fullmatch(r'WELL_([A-H](?:[1-9]|1[0-2]))_TOP_ANCHOR',e.get('fdt_source_node_name',n['name']))
        if m:
            p=e.get('fdt_position_mm')
            if p:wells.append((m[1],[float(z) for z in p.split(',')]))
    return q,ta,desc,wells

def compare(pk,ck,ofs,corrected):
    return compare_faces(topfaces(pk,corrected),topfaces(ck,corrected),ofs)
def compare_faces(parent,child,ofs):
    pts,pc,pd,_=parent;c,cc,cd,_=child;c=c+[ofs[0],ofs[2],-ofs[1]]
    if not len(c) or not len(pts):return []
    lo=c.min(axis=(0,1))-.025;hi=c.max(axis=(0,1))+.025
    ix=((pts.max(axis=1)>=lo)&(pts.min(axis=1)<=hi)).all(axis=1)
    p=pts[ix];pc=pc[ix]
    if not len(p):return []
    lo=p.min(axis=(0,1))-.025;hi=p.max(axis=(0,1))+.025
    ix=((c.max(axis=1)>=lo)&(c.min(axis=1)<=hi)).all(axis=1);c=c[ix];cc=cc[ix]
    if not len(c):return []
    na=len(p);a,b,ar,dy,sg=planes(np.concatenate([p,c]))
    acc=Counter()
    for i,j,area,delta,same in zip(a,b,ar,dy,sg):
        if (i<na)==(j<na):continue
        pp,qq=(i,j-na) if i<na else (j,i-na)
        kind='coincident' if delta<.0003 and same else 'near' if same else 'contact'
        acc[(kind,pd[pc[pp]][3],cd[cc[qq]][3])]+=area
    return [list(k)+[round(v,4)] for k,v in acc.items() if v>=.04]

def run(corrected):
    m=json.loads((D.parents[1]/'lab07/assembly/mounts.json').read_text());audit=[];count=0
    for pk,children in m['links'].items():
        for ck,rules in children.items():
            for rule in rules:
                ports=topfaces(pk,corrected)[3] if rule.get('wellAnchors') else [(rule['port'],rule['offset'])]
                if not ports:raise ValueError((pk,ck))
                if rule.get('wellAnchors') and len(ports)!=96:raise ValueError((pk,ck,len(ports)))
                for port,ofs in ports:
                    pairs=compare(pk,ck,ofs,corrected);count+=1
                    if pairs:audit.append(dict(parent=pk,child=ck,port=port,offset=ofs,pairs=pairs))
    return dict(scanned=count,flags=audit)
if __name__=='__main__':
 import sys
 corrected='after' in sys.argv
 r=run(corrected)
 (D/('mount_after.json' if corrected else 'mount_before.json')).write_text(json.dumps(r,ensure_ascii=False,separators=(',',':')))
 print('placements',r['scanned'],'with coincident/near/contact pairs',len(r['flags']))
