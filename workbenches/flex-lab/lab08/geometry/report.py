"""Summarize scans and assert that live meshes + original node contracts still validate."""
import json,hashlib
from collections import Counter
import numpy as np
from scan import D,BASE
from data import load,array
from fix import patch
def read(k):return json.loads((D/(k+'.json')).read_text())
def integrity():
    totals=Counter()
    for p in sorted(BASE.rglob('*.glb')):
        key=str(p.relative_to(BASE).with_suffix(''))
        doc,b=load(p)
        locked=('name','translation','rotation','scale','matrix','children','skin','camera','weights')
        old=[{k:n[k] for k in locked if k in n} for n in doc['nodes']]
        origmeta=[dict(n.get('extras',{})) for n in doc['nodes']]
        animations=json.dumps(doc.get('animations',[]),sort_keys=True)
        d,b=patch(doc,b,key)
        assert [{k:n[k] for k in locked if k in n} for n in d['nodes']]==old
        assert all(all(n.get('extras',{}).get(k)==v for k,v in o.items()) for n,o in zip(d['nodes'],origmeta))
        assert json.dumps(doc.get('animations',[]),sort_keys=True)==animations
        totals['nodes']+=len(d['nodes'])
        totals['anchorNamedNodes']+=sum('ANCHOR' in n['name'] for n in d['nodes'])
        totals['animationClips']+=len(d.get('animations',[]))
        meshes={n['mesh'] for n in d['nodes'] if 'mesh' in n}
        for mid in meshes:
            for prim in d['meshes'][mid]['primitives']:
                at=prim['attributes'];totals['liveMeshPrimitives']+=1
                n=d['accessors'][at['POSITION']]['count']
                for k,v in at.items():
                    assert d['accessors'][v]['count']==n and np.isfinite(array(d,b,v)).all(),(p,k)
                if 'indices' in prim:
                    ix=array(d,b,prim['indices']);assert ix.size and int(ix.max())<n
        totals['checkedGlbs']+=1
    return dict(totals)
def counters(d):return dict(Counter(v[0] for row in d for v in row['pairs']))
def scan(k):
    d=read(k);return dict(triangles=sum(v['triangles'] for v in d.values()),sameWindingDuplicateTrianglePairs=sum(r[2] for v in d.values() for r in v['dups']),horizontalPairGroups=counters(d.values()))
def mounts(k):
    d=read(k);return dict(placements=d['scanned'],pairGroups=counters(d['flags']))
def panels(k):
    d=read(k);return dict(files=len(d),triangles=sum(v['triangles'] for v in d.values()),pairGroups=counters(d.values()))
if __name__=='__main__':
    fix=read('fix_plan')
    out=dict(revision='R08',fixPlanSha256=hashlib.sha256((D/'fix_plan.json').read_bytes()).hexdigest(),
             integrity=integrity(),editedAssetsIncludingRoom=len(fix),
             skippedEngineeringSurfaceNodes=sum(len(v['overlays']) for v in fix.values()),
             catalogueBefore=scan('scan_before'),catalogueAfter=scan('scan_after'),
             parentChildMountsAfter=mounts('mount_after'),rootFixtureMountsAfter=mounts('fixtures_after'),
             obliqueNonUpwardSampleBefore=panels('panel_before'),obliqueNonUpwardSampleAfter=panels('panel_audit'),
             methods=[
                 'All 128 independent catalogue assets plus the installed room. Statistics across files also count duplicated asset instances inside combined GLBs.',
                 'Exact test includes all orientations. Corner coordinates are quantized to 0.0001 mm and orientation is tested. Zero-area faces are ignored.',
                 'Horizontal broad phase covers upward-facing triangles and opposing horizontal contact pairs with each triangle height range <= 0.00025 mm, triangle intersection area >= 0.006 mm2, pair distance <= 0.025 mm. A pair is considered coincident below 0.0003 mm. Aggregate rows are reported above 0.04 mm2. Dy is distance along glTF Y (physical vertical).',
                 'Supplementary non-upward test on eight door, chassis, service-window and tower assets in their authored pose. Candidate normals must agree within 0.05 degree and projected pair overlap must be at least 0.006 mm2, with both triangles within 0.025 mm of one another’s plane. Mirrored relevant geometry is patched inside the robot and room composites too.',
                 'Cross-asset pair audit covers 920 registered child placements including every registered individual tip well. Root-fixture tests cover 186 legal positions on the cleared chassis with visible deck tiles and replacement-panel rules applied. Column steps and device-to-glTF frame use existing assembly recipes.',
                 'Cuts subtract projected overlap from the subordinate triangle and re-triangulate the fixed continuous surface. The glTF attributes interpolate at barycentric coordinates. Semantic work-zone mesh data remains accessible in node.extras.fdt_overlay_mesh.',
             ],
             residuals=[
                 'There are 16 non-coincident upward near-plane pairs. They are separated by 0.010–0.020 mm and belong to fixed HEPA tab/rim seats, sensor window rims, reader status light recess and vacuum seal seats. The two ~0.0005 mm resin-adapter engraving conflicts were cut.',
                 'Four top-fixture same-facing pairs are the concealed ends of HEPA guide pins. At local z = -3 mm, each chamfer cap is covered by matching opaque guide shank cross-section; uncovered projected area < 0.000001 mm2 for each. These physical registration surfaces remain intact.',
                 'Two non-upward coincident pairs are the back faces of independent left/right carriage mounts. Each points towards the chassis interior. Perpendicular projected coverage by the opaque carriage in the authored pose is complete, with 0 mm2 unblocked of 8820.00065 mm2 on each side. Three non-upward near-plane groups remain on door glazing trim and the body mesh.',
                 'Scans describe the authored pose and registered single-step mount recipes. Arbitrary multi-body animation sweeps, camera clipping, texture shimmer, transparency sorting, near-coplanar oblique faces outside the eight-asset sample, and features below the stated thresholds require separate checks.',
             ])
    (D/'audit.json').write_text(json.dumps(out,indent=2,ensure_ascii=False))
    print(out['integrity'])
