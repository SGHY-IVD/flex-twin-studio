"""Compare all catalogued root placements against the unoccupied, visible chassis."""
from pathlib import Path
import json,re
from functools import lru_cache
import numpy as np
from data import load,triangles,matrices
from mount_scan import compare_faces,topfaces
from scan import D,BASE
from fix import patch

def run(corrected):
    m=json.loads((D.parents[1]/'lab07/assembly/mounts.json').read_text())
    key='R05/device/flex';d,b=load(BASE/(key+'.glb'))
    if corrected:d,b=patch(d,b,key)
    nodes=d['nodes'];roots={}; instance={}
    def tag(i,owner=''):
        n=nodes[i]
        owner=n.get('extras',{}).get('fdt_instance_id',owner)
        special=n.get('extras',{}).get('fdt_source_node_name',n['name'])
        if special in ('WINDOW_R_LOWER','FRONT_DOOR_CLEAR_PC_LOWER','TOP_TRANSPARENT_ACCESS_PANEL'):owner=special
        instance[i]=owner
        for j in n.get('children',[]):tag(j,owner)
    for r in d['scenes'][d.get('scene',0)]['nodes']:tag(r)
    xyz,tags,local,desc=triangles(d,b)
    flat=np.ptp(xyz[:,:,1],axis=1)<.00025;q=xyz[flat];t=tags[flat]
    own=np.array([instance[x[0]] for x in desc])
    movable={'flat96','tip_holder','tips','deep96','head'}
    @lru_cache(maxsize=20)
    def chassis(hidden):
        enabled=~np.isin(own,list(hidden));keep=enabled[t];return q[keep],t[keep],desc,None
    def tile(slot):return f'tile_{int(slot[1])-1}_{"DCBA".index(slot[0])}'
    count=0;records=[]
    for key,f in m['fixtures'].items():
        for slot in f['at']:
            hidden=set(movable)
            if f.get('replace'):
                for s in [slot,*f.get('hideExtraTiles',[])]:hidden.add(tile(s))
            for prop,node in [('topWindow','TOP_TRANSPARENT_ACCESS_PANEL'),('sideWindow','WINDOW_R_LOWER'),('frontHalf','FRONT_DOOR_CLEAR_PC_LOWER')]:
                if f.get(prop):hidden.add(node)
            ofs=f.get('absolute') or (np.array(m['cutouts'][slot])+f.get('offset',[0,0,0])).tolist()
            for part in [key,*f.get('helpers',[])]:
                result=compare_faces(chassis(tuple(sorted(hidden))),topfaces(part,corrected),ofs)
                if result:records.append(dict(fixture=key,part=part,slot=slot,pairs=result))
            count+=1
    return dict(scanned=count,flags=records,condition='Deck fixtures are tested in an empty device. Catalog hide-tile and replacement panel policies applied.')
if __name__=='__main__':
 import sys
 p='after' if 'after' in sys.argv else 'before'
 r=run(p=='after');(D/('fixtures_'+p+'.json')).write_text(json.dumps(r,ensure_ascii=False,separators=(',',':')))
 print('root placements',r['scanned'], 'flagged',len(r['flags']))
