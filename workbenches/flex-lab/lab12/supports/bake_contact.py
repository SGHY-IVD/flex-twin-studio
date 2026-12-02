"""Blender background script: bake worktop visibility from the published glTF meshes."""
import json
import math
from pathlib import Path
import struct
import sys
import zlib

from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

model, destination = map(Path, sys.argv[sys.argv.index('--') + 1:])
source = model.read_bytes()
length = struct.unpack_from('<I', source, 12)[0]
doc = json.loads(source[20:20+length])
binary = memoryview(source)[28+length:]
base = -.153
distance = .16
width, height, samples = 240, 206, 96
bounds = [-.37558996093273167, -.7777119369506836, .8400137515068055, .25767743003368376]


def read(index):
    a = doc['accessors'][index]
    v = doc['bufferViews'][a['bufferView']]
    dtype = np.dtype({5126:'<f4', 5123:'<u2', 5125:'<u4'}[a['componentType']])
    columns = {'VEC3':3, 'SCALAR':1}[a['type']]
    return np.ndarray((a['count'], columns), buffer=binary, dtype=dtype,
                      offset=v.get('byteOffset', 0) + a.get('byteOffset', 0),
                      strides=(v.get('byteStride', dtype.itemsize * columns), dtype.itemsize))


def visit(i, parent):
    n = doc['nodes'][i]
    if 'matrix' in n:
        m = Matrix(np.asarray(n['matrix']).reshape(4,4).T)
    else:
        x,y,z,w = n.get('rotation', (0,0,0,1))
        m = Matrix.LocRotScale(Vector(n.get('translation', (0,0,0))),
                               Quaternion((w,x,y,z)), Vector(n.get('scale',(1,1,1))))
    transform = parent @ m
    if n['name'] == 'FLEX_BODY_MESH' or n['name'].startswith(('R12_FLEX_FOOT_', 'R12_SIDE_COVER_')):
        active.append(n['name'])
        matrix = np.asarray(transform)
        for p in doc['meshes'][n['mesh']]['primitives']:
            points = read(p['attributes']['POSITION']) @ matrix[:3,:3].T + matrix[:3,3]
            ids = (read(p['indices']) if 'indices' in p else np.arange(len(points))).reshape(-1,3)
            triangles = points[ids]
            selected = triangles[(triangles[:,:,1].min(axis=1)<base+distance)
                                 & (triangles[:,:,1].max(axis=1)>base-.001)]
            chunks.append(selected)
    for child in n.get('children', []):
        visit(child, transform)


chunks, active = [], []
for i in doc['scenes'][doc.get('scene',0)]['nodes']:
    visit(i, Matrix.Identity(4))
if sum(n.startswith('R12_FLEX_FOOT_') for n in active) != 4 or 'FLEX_BODY_MESH' not in active:
    raise ValueError('Expected Flex body and four feet in standalone R12 chassis')
points = np.concatenate(chunks).reshape(-1, 3)
tree = BVHTree.FromPolygons(points.tolist(), np.arange(len(points)).reshape(-1,3).tolist(), all_triangles=True)
directions = []
for phase in range(17):
    batch = []
    for k in range(samples):
        r = math.sqrt((k+.5)/samples)
        theta = 2*math.pi*(k*.6180339887498949+phase/17)
        batch.append(Vector((r*math.cos(theta), math.sqrt(1-r*r), r*math.sin(theta))))
    directions.append(batch)

visibility = np.ones((height,width), np.float32)
for j in range(height):
    z = bounds[1]+(j+.5)*(bounds[3]-bounds[1])/height
    for i in range(width):
        x = bounds[0]+(i+.5)*(bounds[2]-bounds[0])/width
        point = Vector((x,base-.00012,z))
        blocked = 0.
        for ray in directions[((i*547+j*499)^((i*j)*3))%17]:
            _, _, _, hit = tree.ray_cast(point,ray,distance)
            if hit is not None:
                t = hit/distance
                blocked += 1-t*t*(3-2*t)
        visibility[j,i] -= blocked/samples

p = np.pad(visibility,1,mode='edge')
result = (4*visibility+2*(p[1:-1,:-2]+p[1:-1,2:]+p[:-2,1:-1]+p[2:,1:-1])+p[:-2,:-2]+p[:-2,2:]+p[2:,:-2]+p[2:,2:])/16
pixels = np.rint(np.clip(result,0,1)*255).astype(np.uint8)[::-1]
def chunk(kind, data):
    return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data))
png = (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,0,0,0,0))
       + chunk(b'IDAT',zlib.compress(b''.join(b'\0'+row.tobytes() for row in pixels),9))+chunk(b'IEND',b''))
destination.mkdir(parents=True, exist_ok=True)
(destination/'contact.png').write_bytes(png)
(destination/'contact.json').write_text(json.dumps({'root':'FLEX_LAB_DEVICE','occluders':active,'receiver':'RESIN_SLAB',
    'xzBounds':bounds,'baseY':base,'radius':distance,'samplesPerTexel':samples,'size':[width,height],
    'triangles':len(points)//3,'encoding':'linear grayscale visibility, white = unoccluded'},indent=2)+'\n')
