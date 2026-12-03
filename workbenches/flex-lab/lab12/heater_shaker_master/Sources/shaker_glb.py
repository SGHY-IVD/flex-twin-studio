"""Read, edit and subset the embedded glTF 2.0 profile of the Heater-Shaker."""
from __future__ import annotations

import copy
import json
import struct
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation


def read(path):
    raw = Path(path).read_bytes()
    magic, version, total, length, kind = struct.unpack_from('<4sIII4s', raw)
    if (magic, version, total, kind) != (b'glTF', 2, len(raw), b'JSON'):
        raise ValueError(f'Invalid glTF header in {path}')
    doc = json.loads(raw[20:20 + length])
    size, kind = struct.unpack_from('<I4s', raw, 20 + length)
    if kind != b'BIN\0' or size != len(raw) - 28 - length or len(doc['buffers']) != 1:
        raise ValueError(f'Expected one embedded buffer in {path}')
    return doc, bytearray(raw[28 + length:28 + length + doc['buffers'][0]['byteLength']])


def write(path, doc, data):
    path = Path(path)
    doc['buffers'][0]['byteLength'] = len(data)
    metadata = json.dumps(doc, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
    metadata += b' ' * (-len(metadata) % 4)
    binary = bytes(data) + b'\0' * (-len(data) % 4)
    header = struct.pack('<4sIII4s', b'glTF', 2, 28 + len(metadata) + len(binary), len(metadata), b'JSON')
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.glb.partial')
    temp.write_bytes(header + metadata + struct.pack('<I4s', len(binary), b'BIN\0') + binary)
    temp.replace(path)


def locate(doc, name):
    found = [i for i, n in enumerate(doc['nodes']) if n.get('name') == name]
    if len(found) != 1:
        raise ValueError(f'Expected one {name}, found {len(found)}')
    return found[0]


def descendants(doc, root):
    yield root
    for child in doc['nodes'][root].get('children', []):
        yield from descendants(doc, child)


def local(node):
    if 'matrix' in node:
        return np.array(node['matrix'], dtype=float).reshape(4, 4).T
    t = np.eye(4)
    t[:3, :3] = Rotation.from_quat(node.get('rotation', [0, 0, 0, 1])).as_matrix()
    t[:3, :3] *= node.get('scale', [1, 1, 1])
    t[:3, 3] = node.get('translation', [0, 0, 0])
    return t


def worlds(doc):
    mats = {}
    def walk(index, parent):
        mats[index] = parent @ local(doc['nodes'][index])
        for child in doc['nodes'][index].get('children', []):
            walk(child, mats[index])
    for root in doc['scenes'][doc['scene']]['nodes']:
        walk(root, np.eye(4))
    return mats


def values(doc, data, number):
    a = doc['accessors'][number]
    v = doc['bufferViews'][a['bufferView']]
    if 'sparse' in a or v['buffer'] != 0:
        raise ValueError('Unexpected accessor layout')
    dtype = np.dtype({5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
    width = {'SCALAR':1, 'VEC2':2, 'VEC3':3, 'VEC4':4, 'MAT4':16}[a['type']]
    offset = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    return np.ndarray((a['count'], width), dtype=dtype, buffer=data, offset=offset,
                      strides=(v.get('byteStride', dtype.itemsize * width), dtype.itemsize)).copy()


class Replacements:
    """Copy on write. The source shares accessors between different meshes and states."""
    def __init__(self, doc, data):
        self.doc = doc
        self.data = bytearray(data)
        self.cache = {}

    def replace(self, holder, key, array):
        source = holder[key]
        old = self.doc['accessors'][source]
        if old['componentType'] != 5126 or 'sparse' in old:
            raise ValueError('Expected dense float32 source')
        array = np.asarray(array, dtype='<f4', order='C')
        if array.shape != values(self.doc, self.data, source).shape or not np.isfinite(array).all():
            raise ValueError('Invalid replacement shape or value')
        encoded = array.tobytes()
        cache_key = (source, encoded)
        if cache_key not in self.cache:
            self.data.extend(b'\0' * (-len(self.data) % 4))
            view = dict(self.doc['bufferViews'][old['bufferView']])
            view.pop('byteStride', None)
            view.update(byteOffset=len(self.data), byteLength=len(encoded))
            self.data.extend(encoded)
            a = dict(old)
            a.pop('byteOffset', None)
            a['bufferView'] = len(self.doc['bufferViews'])
            for tag, fn in [('min', np.min), ('max', np.max)]:
                if tag in a:
                    a[tag] = fn(array, axis=0).tolist()
            self.doc['bufferViews'].append(view)
            self.cache[cache_key] = len(self.doc['accessors'])
            self.doc['accessors'].append(a)
        holder[key] = self.cache[cache_key]


def remap(doc, table, references):
    """Keep resources in their original order, changing indices at typed references."""
    refs = list(references)
    ids = sorted({owner[key] for owner, key in refs})
    old = doc.get(table, [])
    lookup = {old_id: new_id for new_id, old_id in enumerate(ids)}
    for owner, key in refs:
        owner[key] = lookup[owner[key]]
    doc[table] = [old[i] for i in ids]


def primitive_accessors(doc):
    for mesh in doc.get('meshes', []):
        for p in mesh['primitives']:
            if 'indices' in p:
                yield p, 'indices'
            for group in [p['attributes'], *p.get('targets', [])]:
                yield from ((group, k) for k in group)
    for anim in doc.get('animations', []):
        for sampler in anim['samplers']:
            yield sampler, 'input'
            yield sampler, 'output'


def compact_binary(doc, data):
    if doc.get('skins') or any('sparse' in a for a in doc['accessors']):
        raise ValueError('Unexpected skinned or sparse Heater-Shaker input')
    remap(doc, 'accessors', primitive_accessors(doc))
    view_refs = [(a, 'bufferView') for a in doc['accessors']]
    view_refs.extend((i, 'bufferView') for i in doc.get('images', []))
    remap(doc, 'bufferViews', view_refs)
    blob = bytearray()
    for view in doc['bufferViews']:
        if view['buffer'] != 0 or 'extensions' in view:
            raise ValueError('Unexpected compressed or external buffer view')
        chunk = data[view.get('byteOffset', 0):view.get('byteOffset', 0) + view['byteLength']]
        if len(chunk) != view['byteLength']:
            raise ValueError('Buffer view out of bounds')
        blob.extend(b'\0' * (-len(blob) % 4))
        view['byteOffset'] = len(blob)
        blob.extend(chunk)
    doc['buffers'][0]['byteLength'] = len(blob)
    return doc, blob


def texture_refs(obj):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key == 'extras':
                continue
            if key.endswith('Texture') and isinstance(value, dict) and 'index' in value:
                yield value, 'index'
            else:
                yield from texture_refs(value)
    elif isinstance(obj, list):
        for item in obj:
            yield from texture_refs(item)


def part(source, data, name):
    """Standalone Module retains its clips, empty Caddy releases all four native guide shapes."""
    doc = copy.deepcopy(source)
    scene = doc['scenes'][doc['scene']]
    branch = locate(doc, {'Caddy':'CADDY', 'Module':'MODULE_BODY'}[name])
    if not np.allclose(worlds(doc)[branch], local(doc['nodes'][branch]), atol=1e-12):
        raise ValueError('Standalone root requires a parent-space transform')
    keep = sorted(descendants(doc, branch))
    new = {old:i for i, old in enumerate(keep)}
    doc['nodes'] = [doc['nodes'][i] for i in keep]
    for node in doc['nodes']:
        if 'children' in node:
            node['children'] = [new[i] for i in node['children']]
    scene.update(name=name, nodes=[new[branch]])
    if name == 'Caddy':
        scene['extras'].pop('fdt_module_motion')
        doc.pop('animations')
    else:
        for animation in doc['animations']:
            for channel in animation['channels']:
                target = channel['target']
                target['node'] = new[target['node']]
    remap(doc, 'meshes', ((n,'mesh') for n in doc['nodes'] if 'mesh' in n))
    if name == 'Caddy':
        affected = []
        for n in doc['nodes']:
            if 'mesh' not in n:
                continue
            mesh = doc['meshes'][n['mesh']]
            if mesh.get('extras', {}).get('targetNames') == ['ModuleSupported']:
                n['weights'] = mesh['weights'] = [0.0]
                affected.append(n['name'])
        if len(affected) != 4:
            raise ValueError(f'Expected four power-guide shapes, got {affected}')
    materials = []
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            materials.append((p,'material'))
            mappings = p.get('extensions',{}).get('KHR_materials_variants',{}).get('mappings',[])
            materials.extend((m,'material') for m in mappings)
    remap(doc, 'materials', materials)
    remap(doc, 'textures', texture_refs(doc['materials']))
    remap(doc, 'images', ((t,'source') for t in doc['textures']))
    remap(doc, 'samplers', ((t,'sampler') for t in doc['textures'] if 'sampler' in t))
    return compact_binary(doc, data)
