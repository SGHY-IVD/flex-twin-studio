"""Measure wide-plate installation from exported world-space glTF triangles (mm)."""
import argparse
import json
from pathlib import Path
import numpy as np
from interface import HERE, FRAME, AXES, PLATE_THICKNESS, center_axes
from shaker_glb import read, values, worlds

SEAT_Y = -6.2
SECTION_OFFSET = 6.01   # along the short axis, clear of the U mouth


def triangles(model, names):
    doc, buf = model
    world = worlds(doc)
    parts = []
    for i, node in enumerate(doc['nodes']):
        if node.get('name') not in names:
            continue
        m = world[i]
        for p in doc['meshes'][node['mesh']]['primitives']:
            v = values(doc, buf, p['attributes']['POSITION']) @ m[:3, :3].T + m[:3, 3]
            parts.append((v * 1000)[values(doc, buf, p['indices']).reshape(-1, 3)])
    return np.concatenate(parts)


def ring(mesh, x, z, y, radius):
    verts = mesh.reshape(-1, 3)
    layer = verts[np.abs(verts[:, 1] - y) < .001][:, [0, 2]] - [x, z]
    pts = np.unique(layer[np.abs(np.linalg.norm(layer, axis=1) - radius) < .025].round(5), axis=0)
    assert len(pts) >= 12, (x, z, radius, len(pts))
    design = np.column_stack((2*pts, np.ones(len(pts))))
    xc, zc, r2 = np.linalg.lstsq(design, (pts**2).sum(1), rcond=None)[0]
    return np.array([x+xc, z+zc]), np.sqrt(r2+xc**2+zc**2)


def seat_sections(mesh, z, height):
    faces = mesh[np.max(np.abs(mesh[:, :, 1] - height), axis=1) < .001]
    faces = faces[(faces[:, :, 2].min(1) < z) & (faces[:, :, 2].max(1) > z)]
    segments = []
    for face in faces:
        xs = []
        for a,b in zip(face, np.roll(face, 1, axis=0)):
            if (a[2] < z) != (b[2] < z):
                xs.append(a[0]+(z-a[2])*(b[0]-a[0])/(b[2]-a[2]))
        if len(xs) == 2:
            segments.append(sorted(xs))
    merged = []
    for a,b in sorted(segments):
        if merged and a <= merged[-1][1]+.001:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a,b])
    return merged


def contacts(plate, host, x):
    return sum(max(0., min(b,d,x+12) - max(a,c,x-12))
               for a,b in plate for c,d in host)


def y_hits(mesh, x, z):
    a,b,c = mesh.transpose(1,0,2)
    ab,ac = b-a,c-a
    det = ab[:,0]*ac[:,2]-ab[:,2]*ac[:,0]
    det[abs(det)<1e-12] = np.nan
    dx,dz = x-a[:,0],z-a[:,2]
    u,v = (dx*ac[:,2]-dz*ac[:,0])/det,(ab[:,0]*dz-ab[:,2]*dx)/det
    keep = (u>=0)&(v>=0)&(u+v<=1)
    return np.unique((a[:,1]+u*ab[:,1]+v*ac[:,1])[keep].round(4))


def verify(files=None):
    report = {}
    for lod in (0,1):
        host = triangles(read(HERE.parent/f'bare_host/GLB/Flex_Bare_Host_LOD{lod}.glb'), {'R124_DECK_UNDERFRAME'})
        for file in (sorted((HERE/'GLB').glob('*.glb')) if files is None else files):
            if 'LOD' in file.stem and not file.stem.endswith(str(lod)):
                continue
            top = triangles(read(file), FRAME|{'CADDY_DECK_COUNTERSINKS_R12'})
            span = float(np.ptp(top[:,:,0]))
            middle = 'Col2' in file.stem
            assert abs(span-(162 if middle else 247)) < .001
            right_plate = 'Col3' in file.stem
            for col in ([2] if middle else [3] if right_plate else [1] if 'Col1' in file.stem else [1,3]):
                for idx,row in enumerate('DCBA'):
                    dz = -idx*107
                    if col == 1:
                        t, xs = top+[0,0,dz], AXES
                    elif middle:
                        t,xs = top+[164,0,dz], center_axes()+164
                    elif right_plate:
                        t,xs = top+[328,0,dz], 456-AXES[::-1]
                    else:
                        t,xs = top*[-1,1,-1]+[456,0,dz-86], 456-AXES[::-1]
                    z = dz-43.
                    sh = seat_sections(host,z+SECTION_OFFSET,SEAT_Y); sp = seat_sections(t,z+SECTION_OFFSET,-PLATE_THICKNESS)
                    ends = []
                    for x in xs:
                        bore,r = ring(t,x,z,-5.,3.)
                        receiver,rr = ring(host,x,z,SEAT_Y,2.375)
                        delta = float(np.linalg.norm(bore-receiver))
                        width = contacts(sp,sh,x)
                        assert delta < .001 and width > 8., (file,row,col,x,delta,width)
                        assert abs(r-3)<.001 and abs(rr-2.375)<.001
                        metal = y_hits(t,x+.013,z+SECTION_OFFSET)
                        saddle = y_hits(t,x+.013,z+3.6)
                        beam = y_hits(host,x+.013,z+SECTION_OFFSET)
                        assert metal.tolist()==[-PLATE_THICKNESS,0.] and saddle.tolist()==[-PLATE_THICKNESS,-5.] and beam[-1]==-6.2,(file,metal,saddle,beam)
                        ends.append({'xMm':round(bore[0],5),'zMm':round(bore[1],5),'axisOffsetMm':round(delta,6),
                                     'projectedBearingWidthMm':round(width,3),'deckHeightMm':float(metal[-1]),
                                     'bearingDepthMm':float(-metal[0]),'verticalGapMm':float(metal[0]-beam[-1])})
                    report[f'{file.stem}/hostLOD{lod}/{row}{col}']={'outerLengthMm':round(span,4),'endsByIncreasingX':ends}
    return {'units':'mm','assembly':'registered at deck top, vertical gap measured from host mesh',
            'bearingSectionOffsetFromAxisMm':SECTION_OFFSET,'cases':report}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args=parser.parse_args()
    args.output.write_text(json.dumps(verify(),indent=2)+'\n')
