"""Flex consumable finishes. All distances used by the joint bake are in metres."""
from copy import deepcopy
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import math
import random
import re
import struct

from PIL import Image, ImageFilter


# Estimated sRGB albedos, fitted against the four official, lit catalog views.
MIDPLATE = {20: "12b575", 50: "ab55c1", 200: "fbd832", 1000: "06bdf3"}
RACK = re.compile(r"R04/tips/(?:flex_empty_tiprack|opentrons_flex_96_(?:filter)?tiprack)_(20|50|200|1000)ul$")
SINGLE = re.compile(r"R04/tips/flex_(?:filter_)?tip_(20|50|200|1000)ul$")
COMBINED = {"room", "R05/device/flex"}
LID = "R04/tips/opentrons_flex_tiprack_lid"
SIDES = {"MIDPLATE_COLOR_SKIRT_MESH": "skirt", "BASE_SIDE_SHELL_MESH": "base"}


def linear_color(code):
    channels = [int(code[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [round(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4, 6)
            for v in channels] + [1]


def view(doc, binary, data, target=None):
    binary.extend(bytes(-len(binary) % 4))
    record = {"buffer": 0, "byteOffset": len(binary), "byteLength": len(data)}
    if target:
        record["target"] = target
    doc.setdefault("bufferViews", []).append(record)
    binary.extend(data)
    return len(doc["bufferViews"]) - 1


def embed(doc, binary, name, image_bytes):
    sampler = {"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 33071}
    samplers = doc.setdefault("samplers", [])
    if sampler not in samplers:
        samplers.append(sampler)
    images = doc.setdefault("images", [])
    textures = doc.setdefault("textures", [])
    images.append({"name": name, "bufferView": view(doc, binary, image_bytes), "mimeType": "image/png"})
    textures.append({"name": name, "source": len(images)-1, "sampler": samplers.index(sampler)})
    return len(textures)-1


@lru_cache(maxsize=8)
def joint_maps(height):
    """Bake a shallow moulded radius and its contact shadow onto the existing mating edge."""
    side = 512
    width = 96
    normals = Image.new("RGB", (width, side))
    shadows = Image.new("RGB", (4, side))
    normal_rows, shadow_rows = [], []
    # Isotropic mould texture. Filtering the height field before differentiating
    # avoids the woven crosshatch that a repeating sinusoidal grain produces.
    randomizer = random.Random(9)
    field = Image.frombytes("L", (width, side), randomizer.randbytes(width * side))
    wrapped = Image.new("L", (width * 3, side))
    for x in range(3):
        wrapped.paste(field, (x * width, 0))
    grain = wrapped.filter(ImageFilter.GaussianBlur(.75)).crop((width, 0, width*2, side)).load()
    for i in range(side):
        d = (i + .5) * height / side
        # An approximately 0.38 mm edge radius and a close contact shadow.
        # Positive V goes away from the joint on each part.
        radius = .00038
        slope = .46 * math.exp(-(d / radius) ** 2)
        for j in range(width):
            nx = (grain[(j+1)%width,i] - grain[(j-1)%width,i]) * .00063
            ny = -slope + (grain[j,min(side-1,i+1)] - grain[j,max(0,i-1)]) * .00063
            inv = 1 / math.sqrt(1 + nx*nx + ny*ny)
            normal_rows.append((round(127.5*(1+nx*inv)), round(127.5*(1+ny*inv)), round(127.5*(1+inv))))
        visibility = 1 - .53 * math.exp(-(d / .00037) ** 2)
        shade = round(255 * (1.055 * visibility ** (1/2.4) - .055))
        shadow_rows.extend([(shade, shade, shade)] * 4)
    encoded = []
    for im, pixels in ((normals, normal_rows), (shadows, shadow_rows)):
        im.putdata(pixels)
        out = BytesIO()
        im.save(out, format="PNG", compress_level=9)
        encoded.append(out.getvalue())
    return encoded


def vectors(doc, binary, accessor, dimensions):
    a = doc["accessors"][accessor]
    source = doc["bufferViews"][a["bufferView"]]
    if a["componentType"] != 5126 or a["type"] != f"VEC{dimensions}":
        raise ValueError("Unexpected rack shell attribute format")
    start = source.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = source.get("byteStride", dimensions * 4)
    return [struct.unpack_from("<"+"f"*dimensions, binary, start + n*stride) for n in range(a["count"])]


def joint(doc, binary, primitive, part):
    # Share the original shell topology, index buffer, and UV0. Assign only this
    # primitive a second chart with V perpendicular to the physical parting line.
    attrs = primitive["attributes"]
    pos = vectors(doc, binary, attrs["POSITION"], 3)
    normals = vectors(doc, binary, attrs["NORMAL"], 3)
    old_uv = vectors(doc, binary, attrs["TEXCOORD_0"], 2)
    lo, hi = min(p[1] for p in pos), max(p[1] for p in pos)
    height = hi - lo
    chart = bytearray()
    for p, n, uv in zip(pos, normals, old_uv):
        if abs(n[1]) > .7:
            # Horizontal faces need a valid tangent basis; clamp to the flat end of the strip.
            u, v = uv[0], 2 + .05 * uv[1]
        else:
            u = uv[0]
            v = (p[1] - lo if part == "skirt" else hi - p[1]) / height
        chart.extend(struct.pack("<2f", u, v))
    channel = next(i for i in range(8) if f"TEXCOORD_{i}" not in attrs)
    attrs[f"TEXCOORD_{channel}"] = len(doc["accessors"])
    doc["accessors"].append({"bufferView": view(doc, binary, chart, 34962), "componentType": 5126,
                             "count": len(pos), "type": "VEC2"})
    material = deepcopy(doc["materials"][primitive["material"]])
    material["name"] += "_R09_JOINT"
    primitive["material"] = len(doc["materials"])
    doc["materials"].append(material)
    normal, shade = joint_maps(round(height, 6))
    prefix = f"R09_PC_ABS_joint_{part}"
    material["normalTexture"] = {"index": embed(doc,binary,prefix+"_normal",normal), "texCoord": channel}
    material["pbrMetallicRoughness"]["baseColorTexture"] = {
        "index": embed(doc,binary,prefix+"_contact",shade), "texCoord": channel}
    material["extras"]["jointProfile"] = "image-fitted 0.38 mm radius"


def float_attribute(doc, buf, values, dimensions, bounds=False):
    data = b"".join(struct.pack("<"+"f"*dimensions, *row) for row in values)
    record = {"bufferView": view(doc, buf, data, 34962), "componentType": 5126,
              "count": len(values), "type": f"VEC{dimensions}"}
    if bounds:
        record["min"] = [min(c) for c in zip(*values)]
        record["max"] = [max(c) for c in zip(*values)]
    doc["accessors"].append(record)
    return len(doc["accessors"])-1


def moulded_lip(doc, buf, mesh, material_id):
    # The four catalog sizes show this small coloured release/grip lip below
    # the front label. Reuse the existing skirt node and stay inside its rack's footprint.
    outer = [(x*.001, y*.001) for x,y in [
        (-12.0,-.76),(12.0,-.76),(12.45,-.43),(12.45,.43),
        (12.0,.76),(-12.0,.76),(-12.45,.43),(-12.45,-.43)]]
    rear = [(x+.063875,y+.05252,-.00050) for x,y in outer]
    front = [(x*.982+.063875,y*.66+.05252,-.000025) for x,y in outer]
    positions, normals = [], []
    def face(a,b,c):
        ab = [j-i for i,j in zip(a,b)]
        ac = [j-i for i,j in zip(a,c)]
        v = (ab[1]*ac[2]-ab[2]*ac[1], ab[2]*ac[0]-ab[0]*ac[2], ab[0]*ac[1]-ab[1]*ac[0])
        length = math.sqrt(sum(t*t for t in v))
        positions.extend((a,b,c))
        normals.extend([tuple(t/length for t in v)]*3)
    for n in range(8):
        k = (n+1)%8
        face(rear[n],rear[k],front[k])
        face(rear[n],front[k],front[n])
    for n in range(1,7):
        face(front[0],front[n],front[n+1])
        face(rear[0],rear[n+1],rear[n])
    uv = [(x*41.7, 1-y*41.7) for x,y,z in positions]
    mesh["primitives"].append({
        "attributes":{"POSITION":float_attribute(doc,buf,positions,3,True),
                      "NORMAL":float_attribute(doc,buf,normals,3),
                      "TEXCOORD_0":float_attribute(doc,buf,uv,2)},
        "material":material_id, "mode":4, "extras":{"detail":"front mid-plate moulding lip"}})


def printed_label(doc, buf, meshes, volume, filtered):
    # Rasterize legible lettering on the existing adhesive face. The old raised
    # glyph meshes are retained as authoring data, at their original transforms.
    primitive = meshes["FACE_LABEL_MESH"]["primitives"][0]
    pos = vectors(doc, buf, primitive["attributes"]["POSITION"], 3)
    xs, ys = zip(*[(p[0],p[1]) for p in pos]); x0,x1,y0,y1=min(xs),max(xs),min(ys),max(ys)
    uv = [((x-x0)/(x1-x0), (y1-y)/(y1-y0)) for x,y,_ in pos]
    channel = next(i for i in range(8) if f"TEXCOORD_{i}" not in primitive["attributes"])
    primitive["attributes"][f"TEXCOORD_{channel}"] = float_attribute(doc,buf,uv,2)
    filename = f"{volume}{'_filter' if filtered else ''}"
    artwork = (Path(__file__).parent/"labels"/(filename+".png")).read_bytes()
    texture = embed(doc,buf,"R09_print_"+filename,artwork)
    primitive["material"] = len(doc["materials"])
    doc["materials"].append({"name":"MAT_RACK_PRINT_R09","doubleSided":True,
        "pbrMetallicRoughness":{"metallicFactor":0,"roughnessFactor":.55,
                                "baseColorTexture":{"index":texture,"texCoord":channel}},
        "extras":{"material_key":"rack_adhesive_print", "rackFinishRevision":"R09"}})
    mask = len(doc["materials"])
    doc["materials"].append({"name":"MAT_RACK_GLYPH_ARCHIVE_R09","alphaMode":"MASK","alphaCutoff":.5,
        "pbrMetallicRoughness":{"baseColorFactor":[0,0,0,0],"metallicFactor":0,"roughnessFactor":1}})
    for node in doc["nodes"]:
        if node.get("name") in {"LABEL_TYPE_MESH","LABEL_TYPE_MESH.001"}:
            for glyph in doc["meshes"][node["mesh"]]["primitives"]: glyph["material"] = mask


def rack_finish(mat, code, roughness):
    pbr = mat["pbrMetallicRoughness"]
    pbr.pop("baseColorTexture", None)
    pbr.pop("metallicRoughnessTexture", None)
    pbr.update(baseColorFactor=linear_color(code), metallicFactor=0, roughnessFactor=roughness)
    if mat.get("normalTexture"):
        mat["normalTexture"]["scale"] = .43
    mat.get("extensions", {}).pop("KHR_materials_clearcoat", None)
    if not mat.get("extensions"): mat.pop("extensions", None)
    mat["extras"].update(rackFinishRevision="R09", estimatedAlbedoSRGB="#"+code,
                         polymer="PC-ABS")


def filter_insert(doc, primitive):
    # R08 shared the same ink/adhesive surface for the printed label and filter.
    # Keep the label intact and bind a matte plug only on the insert mesh.
    source = doc["materials"][primitive["material"]]
    material = {"name": "MAT_FILTER_INSERT_R09", "doubleSided": source.get("doubleSided",False),
                "pbrMetallicRoughness":{"baseColorFactor":linear_color("e0dfda"),
                                        "metallicFactor":0, "roughnessFactor":.83},
                "extras":{"material_key":"tip_filter_insert","rackFinishRevision":"R09",
                          "finishBasis":"diffuse off-white insert; visual estimate"}}
    if "normalTexture" in source:
        material["normalTexture"] = dict(source["normalTexture"],scale=.85)
    primitive["material"] = len(doc["materials"])
    doc["materials"].append(material)


def apply(doc, binary, asset_id):
    rack = RACK.fullmatch(asset_id)
    single = SINGLE.fullmatch(asset_id)
    if not (rack or single or asset_id == LID or asset_id in COMBINED):
        return doc, binary
    if any(m.get("extras", {}).get("rackFinishRevision") == "R09" for m in doc["materials"]):
        return doc, binary
    if asset_id == LID:
        for m in doc["materials"]:
            pbr = m["pbrMetallicRoughness"]
            if "KHR_materials_transmission" in m.get("extensions",{}):
                m["extensions"].pop("KHR_materials_clearcoat",None)
                m["extensions"]["KHR_materials_ior"] = {"ior":1.49}
                m["extensions"]["KHR_materials_transmission"]["transmissionFactor"] = .93
                pbr.update(roughnessFactor=.14, baseColorFactor=[.985,.985,.98,1])
            else:
                pbr.update(baseColorFactor=linear_color("c3c5c4"), roughnessFactor=.34)
            m.setdefault("extras", {}).update(rackFinishRevision="R09",polymer="polypropylene")
        return doc, binary

    if single:
        mat = next(m for m in doc["materials"] if m.get("extras",{}).get("material_key")=="tip_pp")
        mat.setdefault("extensions",{})["KHR_materials_transmission"] = {"transmissionFactor":.71}
        used = doc.setdefault("extensionsUsed",[])
        if "KHR_materials_transmission" not in used: used.append("KHR_materials_transmission")
        mat["pbrMetallicRoughness"]["roughnessFactor"] = .72
        mat["extras"].update(rackFinishRevision="R09",polymer="polypropylene")
        for mesh in doc["meshes"]:
            if mesh.get("name") == "Porous_filter_insert":
                for primitive in mesh["primitives"]: filter_insert(doc,primitive)
        return doc, binary

    volume = int(rack.group(1)) if rack else 1000
    meshes = {m["name"]:m for m in doc["meshes"]}
    material_ids = {part:meshes[name]["primitives"][0]["material"] for name,part in SIDES.items()}
    rack_finish(doc["materials"][material_ids["skirt"]], MIDPLATE[volume], .39)
    rack_finish(doc["materials"][material_ids["base"]], "2b2b2c", .47)
    out = bytearray(binary[:doc["buffers"][0]["byteLength"]])
    for name, part in SIDES.items():
        for primitive in meshes[name]["primitives"]:
            joint(doc,out,primitive,part)
    moulded_lip(doc,out,meshes["MIDPLATE_COLOR_SKIRT_MESH"],material_ids["skirt"])
    printed_label(doc,out,meshes,volume,"filtertiprack" in asset_id)
    for primitive in meshes.get("Porous_filter_insert",{}).get("primitives",[]):
        filter_insert(doc,primitive)
    doc["buffers"][0]["byteLength"] = len(out)
    return doc, bytes(out)
