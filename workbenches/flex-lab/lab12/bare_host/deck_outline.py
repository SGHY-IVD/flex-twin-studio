"""Derive the continuous deck opening from registered tile and A1 cover silhouettes (body-local mm)."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy.spatial import ConvexHull

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'deck_fit'))
from ordinary import FILES, placement
from verify import triangles,read,worlds
import tile_planar as geos

CLEARANCE_MM=json.loads((HERE.parent/'frame_alignment/measured-profiles.json').read_text())['deckOuterClearanceMm']


def offset_hull(points):
    hull=points[ConvexHull(points).vertices]
    direction=np.roll(hull,-1,axis=0)-hull
    normal=direction[:,[1,0]]*[1,-1]
    normal/=np.linalg.norm(normal,axis=1)[:,None]
    before=np.roll(normal,1,axis=0)
    return hull+CLEARANCE_MM*(normal+before)/(1+(normal*before).sum(1)[:,None])


def opening():
    host,_=read(HERE/'GLB/Flex_Bare_Host_LOD0.glb')
    body=next(i for i,n in enumerate(host['nodes']) if n['name']=='FLEX_BODY_MESH')
    to_body=np.linalg.inv(worlds(host)[body])
    tiles=[triangles(read(HERE.parent/'deck_fit/GLB'/f'{name}.glb'),{'STANDARD_CHASSIS_MESH'}).reshape(-1,3) for name in FILES]
    installed={}
    for slot in placement():
        points=tiles[slot['col']-1]+np.asarray(slot['translationM'])*1000
        local=points@to_body[:3,:3].T+to_body[:3,3]*1000
        installed[slot['slot']]=local[:,[0,2]].round(3)
    cover=triangles(read(HERE.parent/'frame_alignment/Flex_A1_Expansion_Cover.glb'),{'A1_COVER_SHEET'})
    cap=cover[:,:,[0,2]].reshape(-1,2)
    # Straight exterior runs span the narrow gaps between removable tiles.
    base=offset_hull(np.vstack(list(installed.values())))
    extension=offset_hull(np.vstack((installed['A1'],cap.round(3))))
    union=geos.merged([base,extension])
    raw=geos.as_json(geos.writer,union,0)
    shape=json.loads(geos.C.string_at(raw))
    geos.free(raw);geos.destroy(union)
    assert shape['type']=='Polygon' and len(shape['coordinates'])==1
    return shape['coordinates'][0][:-1]


if __name__=='__main__':
    Path(sys.argv[1]).write_text(json.dumps(opening()))
