"""Compile the reversible, per-triangle edit map consumed by fix.py."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
import json, numpy as np
import shapely
from data import load,triangles
from scan import planes, exact_duplicates, BASE,D

def area(poly):
    return abs(cross(poly[1]-poly[0],poly[2]-poly[0])) if len(poly)==3 else abs(sum(cross(p-poly[0],q-poly[0]) for p,q in zip(poly[1:-1],poly[2:])))
def cross(a,b):
    return a[0]*b[1]-a[1]*b[0]
def asset(path):
    d,b=load(path);nodes=d['nodes'];overlay=[n['name'] for n in nodes if 'mesh' in n and n['name'].endswith('_ZONE_MESH') and n.get('extras',{}).get('fdt_role') in ('placement-zone','lid-dock')]
    for n in nodes:
        if n['name'] in overlay:n.pop('mesh',None)
    xyz,tags,local,desc=triangles(d,b)
    detail=path.stem in ('opentrons_flex_lid_absorbance_plate_reader_module','ev_resin_tips_flex_short_adapter','ev_resin_tips_flex_tall_adapter')
    a,c,ar,dy,sg=planes(xyz,min_area=1e-7 if detail else .006)
    ia,ib=exact_duplicates(xyz,tags)
    # A small detail or engraved mark takes precedence over the continuous
    # underlying sheet. Never use a visible bias or change component origins.
    def priority(tag):
        row=desc[tag];name=row[3]
        if any(t in name for t in ('LABEL','SCREW_FACE','FASTENER','EDGE_INSERT','ROLLED_RIM','WINDOW_STOOL','NESTED_TAB','TUBE_BLOCK_24','VISION_FRAME.003')):return 0
        if any(t in name for t in ('HOUSING','SINK_CUTOUT','SPANDREL','MOUNTING_FOOT')):return 2
        return 1
    rank=[priority(i) for i in range(len(desc))]
    norm=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]);tri_area=np.linalg.norm(norm,axis=1)
    size=np.bincount(tags,weights=tri_area,minlength=len(desc))
    def score(i):return (rank[tags[i]], round(size[tags[i]],3),int(tags[i]),int(i))
    def pair(i,j): return (j,i) if score(i)<score(j) else (i,j)
    deleted=set(); cuts=defaultdict(list)
    for i,j in zip(ia,ib):
        loser,winner=pair(i,j);deleted.add(loser)
    epsilon=.001 if path.stem.startswith('ev_resin_tips_flex_') else .0003
    for i,j in zip(a[(dy<epsilon)&(sg==1)],c[(dy<epsilon)&(sg==1)]):
        if i in deleted or j in deleted:continue
        loser,winner=pair(i,j);cuts[loser].append(winner)
    mapping={}
    def add(i,ri):
        _,_,pi,name,mat=desc[tags[i]];mapping.setdefault(name,{}).setdefault(str(pi),{})[str(local[i])]=ri
    for i in deleted:add(i,[])
    # Only fixed panel joins verified against the assembly tree. Paired seat
    # and carriage groups remain complete for independent future animation.
    sample=json.loads((D/'panel_before.json').read_text())
    key=str(path.relative_to(BASE).with_suffix(''))
    if key in sample or key in ('room','R05/device/flex'):
        from panel_scan import oriented
        allow={tuple(sorted((p[1],p[2]))) for entry in sample.values() for p in entry['pairs'] if p[0]=='coincident' and 'CARRIAGE_X_MESH' not in p[1:3]}
        names={n for a in allow for n in a}
        filter_tags=np.array([v[3] in names for v in desc])
        relevant=np.flatnonzero(filter_tags[tags])
        u,v,_,dp=oriented(xyz[relevant])
        for aa,bb in zip(relevant[u[dp<.0003]],relevant[v[dp<.0003]]):
            if aa in deleted or bb in deleted:continue
            if tuple(sorted((desc[tags[aa]][3],desc[tags[bb]][3]))) not in allow:continue
            loser,winner=pair(aa,bb);cuts[loser].append(winner)
    for i,winners in cuts.items():
        axes=[c for c in range(3) if c!=int(np.argmax(np.abs(norm[i])))]
        tri=xyz[i][:,axes];poly=np.array([[0.,0.],[1.,0.],[0.,1.]])
        # Clip in barycentric space for unit-independent tolerance.
        inv=np.linalg.inv((tri[1:]-tri[0]))
        cutters=[shapely.Polygon((xyz[j][:,axes]-tri[0])@inv) for j in winners]
        region=shapely.Polygon(poly).difference(shapely.union_all(cutters,grid_size=1e-10))
        out=[]
        for piece in shapely.constrained_delaunay_triangles(region).geoms:
            t=np.array(piece.exterior.coords)[:3]
            if area(t)*tri_area[i] < 1e-7:continue
            if cross(t[1]-t[0],t[2]-t[0])<0:t=t[[0,2,1]]
            out.append(np.round(np.column_stack([1-t.sum(axis=1),t]),11).tolist())
        add(i,out)
    return str(path.relative_to(BASE).with_suffix('')),dict(overlays=overlay,cuts=mapping)

if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:d=dict(pool.map(asset,sorted(BASE.rglob('*.glb'))))
    d={k:v for k,v in d.items() if v['overlays'] or v['cuts']}
    (D/'fix_plan.json').write_text(json.dumps(d,separators=(',',':')))
    print(len(d),'changed assets',flush=True)
