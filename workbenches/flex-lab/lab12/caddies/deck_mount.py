"""Flex standard deck screw and open saddle dimensions, assembled millimetres."""

WIDE_LENGTH = 247.0
PLATE_THICKNESS = 6.0
BORE_RADIUS = 3.0
SADDLE_RADIUS = 5.0
SHELF_DEPTH = 5.0
MOUTH_FILLET = 1.0
HEAD_RADIUS = 4.02
HEAD_TOP = -1.45
BEARING = -4.98
SHANK_RADIUS = 2.04
UNDER_HEAD_LENGTH = 12.0
SHANK_END = BEARING - UNDER_HEAD_LENGTH
PILOT_RADIUS = 1.55
DRIVE_DEPTH = 2.15


def standard_screw(faces, x, z):
    """Instance the approved socket-head mesh, preserving the split normals."""
    from pathlib import Path
    import numpy as np
    from lab08.geometry.data import array, load
    doc, buf = load(Path(__file__).with_name('Flex_Deck_Socket_Head.glb'))
    prim = doc['meshes'][0]['primitives'][0]
    pos = array(doc,buf,prim['attributes']['POSITION']) + np.array([x,0,z])/1000
    normals = array(doc,buf,prim['attributes']['NORMAL'])
    start = len(faces.vertices)
    faces.vertices.extend(map(tuple,np.column_stack((pos,normals))))
    faces.indices.extend((array(doc,buf,prim['indices']).astype(int).ravel()+start).tolist())
