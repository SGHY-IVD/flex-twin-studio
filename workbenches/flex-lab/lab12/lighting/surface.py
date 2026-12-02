"""Tune room finish lobes in reusable room assets and the composite without changing authored color textures."""


from functools import lru_cache
from io import BytesIO

import numpy as np
from PIL import Image

# These are uniform room finishes: retain the median swatch and intentional
# vinyl grain, suppress the large procedural color variation on smooth paint.
BASE_VARIATION = {'lab_cabinet': .25, 'lab_sage': .25, 'lab_wall': .44, 'lab_floor': .57}


@lru_cache(maxsize=12)
def quieter_base(source, amplitude):
    original = np.asarray(Image.open(BytesIO(source)).convert('RGB'), dtype=np.float32)
    middle = np.median(original, axis=(0, 1))
    pixels = np.rint(middle + amplitude * (original - middle)).astype(np.uint8)
    stream = BytesIO()
    Image.fromarray(pixels).save(stream, format='PNG')
    return stream.getvalue()


def replace_views(doc, binary, replacements):
    if not replacements:
        return binary
    out = bytearray()
    cursor = 0
    for i, view in sorted(enumerate(doc['bufferViews']), key=lambda pair:pair[1].get('byteOffset',0)):
        offset, size = view.get('byteOffset',0), view['byteLength']
        if offset < cursor:
            raise ValueError('Overlapping room buffer views')
        out.extend(binary[cursor:offset])
        view['byteOffset'] = len(out)
        if i in replacements:
            payload = replacements[i]
            view['byteLength'] = len(payload)
            out.extend(payload)
            out.extend(bytes((size-len(payload)) % 4))
        else:
            out.extend(binary[offset:offset+size])
        cursor = offset+size
    out.extend(binary[cursor:])
    doc['buffers'][0]['byteLength'] = len(out)
    return bytes(out)


def apply(doc, binary, asset_id):
    if asset_id != 'room' and not asset_id.startswith('R05/room/'):
        return doc, binary
    replacements = {}
    for material in doc.get('materials', []):
        key = material.get('extras', {}).get('material_key')
        if key not in {'lab_cabinet', 'lab_sage', 'lab_worktop', 'lab_floor', 'lab_wall'}:
            continue
        base = material.get('pbrMetallicRoughness', {}).get('baseColorTexture')
        if key in BASE_VARIATION and base:
            image = doc['images'][doc['textures'][base['index']]['source']]
            if image.get('name') == key + '_base' and not image.get('extras', {}).get('r12SmoothFinish'):
                idx = image['bufferView']
                view = doc['bufferViews'][idx]
                offset = view.get('byteOffset',0)
                replacements[idx] = quieter_base(bytes(binary[offset:offset+view['byteLength']]), BASE_VARIATION[key])
                image.setdefault('extras', {})['r12SmoothFinish'] = True
        extension = material.setdefault('extensions', {})
        if key in {'lab_cabinet', 'lab_sage', 'lab_worktop'}:
            # Broaden the secondary coated lobe without erasing the existing roughness map underneath.
            coat = extension.get('KHR_materials_clearcoat')
            if coat is None:
                continue
            factor, roughness = (.12, .33) if key != 'lab_worktop' else (.055, .40)
            coat.update(clearcoatFactor=factor, clearcoatRoughnessFactor=roughness)
        else:
            # Wall paint and vinyl remain dielectrics. The glTF blue metalness
            # channel is zero even where the model's multiplier is 1.
            extension.setdefault('KHR_materials_specular', {})['specularFactor'] = .60 if key == 'lab_wall' else .76
            used = doc.setdefault('extensionsUsed', [])
            if 'KHR_materials_specular' not in used:
                used.append('KHR_materials_specular')
    return doc, replace_views(doc, binary, replacements)
