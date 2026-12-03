"""Machine the two existing moving-platform jaw slots to the fitted R5 closure.

Distances are millimetres in the assembled glTF coordinates. The metal carrier and
its separately machined upper rim retain their original 0.40 mm lip offset, slot
length, round returns, bore, working height and shared orbital motion.
"""
from copy import deepcopy

import numpy as np


# Existing lower notch, upper notch, and outside X tangencies, respectively.
# The R5 seated inboard rail face is tilted 3.6034 degrees. At the upper rim's
# rolling edge its x is 128.62–128.65, while the opposite jaw face stays at x=0.
LANDS = {
    'SHAKER_CARRIER_MESH': ((4.20, .20, -3.50), (123.80, 128.41, 131.50)),
    'SHAKER_MOVING_PLATFORM_RIM': ((4.60, .60, -2.88), (123.40, 128.01, 130.88)),
}


def read(doc, data, index):
    acc = doc['accessors'][index]
    view = doc['bufferViews'][acc['bufferView']]
    columns = {'VEC2': 2, 'VEC3': 3, 'SCALAR': 1}[acc['type']]
    dtype = np.dtype({5123: '<u2', 5125: '<u4', 5126: '<f4'}[acc['componentType']])
    return np.ndarray((acc['count'], columns), dtype=dtype, buffer=data,
                      offset=view.get('byteOffset', 0)+acc.get('byteOffset', 0),
                      strides=(view.get('byteStride', dtype.itemsize*columns), dtype.itemsize)).copy()


def write(doc, data, original_index, values):
    values = values.astype('<f4')
    old = doc['accessors'][original_index]
    old_view = doc['bufferViews'][old['bufferView']]
    data.extend(bytes(-len(data) % 4))
    view = {'buffer': 0, 'byteOffset': len(data), 'byteLength': values.nbytes}
    if 'target' in old_view:
        view['target'] = old_view['target']
    acc = deepcopy(old)
    acc.update(bufferView=len(doc['bufferViews']), byteOffset=0, count=len(values))
    for key, result in (('min', values.min(0)), ('max', values.max(0))):
        if key in acc:
            acc[key] = result.tolist()
    doc['bufferViews'].append(view)
    doc['accessors'].append(acc)
    data.extend(values.tobytes())
    return len(doc['accessors'])-1


def translations(doc):
    result = {}
    def walk(index, origin):
        node = doc['nodes'][index]
        origin = origin + np.array(node.get('translation', (0.,0.,0.)))*1000.
        result[node.get('name', '')] = origin
        for child in node.get('children', []):
            walk(child, origin)
    for index in doc['scenes'][doc.get('scene', 0)]['nodes']:
        walk(index, np.zeros(3))
    return result


def extension(xyz, lands):
    x, _, z = xyz.T
    # Both inner returns are translated, with their profiles and normals intact.
    # The short *straight* shoulder between each return and the fixed outside
    # corner absorbs the change. The rest of the top plate is untouched.
    axial = np.minimum(-16.+.50-z, z-(-70.-.50))
    along = np.clip(1.+axial/1.25, 0., 1.)
    dx = np.zeros(len(xyz))
    for original, fitted, outside in lands:
        sign = np.sign(outside-original)
        offset = (x-original)*sign
        outer_tangent = abs(outside-original)-.65
        weight = np.minimum(np.clip((offset+1.75)/1.25, 0., 1.),
                            np.clip((outer_tangent-offset)/(outer_tangent-1.36), 0., 1.))
        dx += (fitted-original)*weight*along
    return dx


def shift_uv(old_uv, pos, dx):
    # Preserve each original paint chart's projection axis and 16-mm texel
    # pitch. UV0/UV1 in the stock glTF share the same seam-split coordinates.
    basis = ((1,2),(2,0),(0,1))
    distances = np.column_stack([np.linalg.norm(old_uv-pos[:,axis]/.016, axis=1) for axis in basis])
    chart = distances.argmin(axis=1)
    uv = old_uv.copy()
    uv[chart==1,1] += dx[chart==1]/16.
    uv[chart==2,0] += dx[chart==2]/16.
    return uv


def apply(doc, data):
    data = data if isinstance(data, bytearray) else bytearray(data)
    if doc.get('asset', {}).get('extras', {}).get('fdtFittedSlotR5'):
        return doc, data
    origins = translations(doc)
    for name, lands in LANDS.items():
        node = next(node for node in doc['nodes'] if node.get('name') == name)
        prim, = doc['meshes'][node['mesh']]['primitives']
        attrs = prim['attributes']
        pos = read(doc, data, attrs['POSITION']).astype(float)
        dx = extension(pos*1000.+origins[name], lands)
        updated = pos.copy()
        updated[:,0] += dx/1000.
        attrs['POSITION'] = write(doc, data, attrs['POSITION'], updated)
        uvs = {}
        for key in ('TEXCOORD_0','TEXCOORD_1'):
            source = attrs[key]
            if source not in uvs:
                uv = read(doc, data, source)
                uvs[source] = write(doc, data, source, shift_uv(uv, pos, dx))
            attrs[key] = uvs[source]
    doc['asset'].setdefault('extras', {})['fdtFittedSlotR5'] = 1
    doc['buffers'][0]['byteLength'] = len(data)
    return doc, data
