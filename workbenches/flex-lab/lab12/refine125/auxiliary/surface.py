"""Photo-identified reader and HEPA surfaces, and blind bores on the vacuum quick connects."""
from copy import deepcopy
from math import cos, pi, sin, sqrt
from pathlib import Path

import numpy as np

from lab10.enclosure.geometry import append_view
from lab11.wide.geometry import Faces, accessor, holes, values
from lab12.caddies.surface import positions
from lab12.hardware_finishes.surface import finish, linear_channel, material_index


HEPA = "R03/hepa/flex_hepa_uv_module"
READER = "R03/modules/absorbance_reader_v1"
LID = "R03/modules/opentrons_flex_lid_absorbance_plate_reader_module"
PUMP = "R03/vacuum/common/vacuum_control_box"
MANIFOLDS = {f"R03/vacuum/{version}/vacuum_module_v1" for version in ("QC", "v10.1.0")}
CHANGED = MANIFOLDS | {HEPA, READER, LID, PUMP}
MARK = "r125AuxiliaryHardware"


def named_mesh(doc, node):
    return doc["meshes"][node["mesh"]]


def paint_part(doc, node, kind):
    # Keep the existing grain mapping and the R12 paint-family identity.
    for p in named_mesh(doc, node)["primitives"]:
        source = doc["materials"][p["material"]]
        mat = finish(kind)
        for key in ("doubleSided", "normalTexture", "occlusionTexture"):
            if key in source:
                mat[key] = deepcopy(source[key])
        p["material"] = material_index(doc, mat)


def metal_or_polymer(doc, suffix, srgb, metal, rough):
    return material_index(doc, {
        "name": "R125_AUX_" + suffix,
        "pbrMetallicRoughness": {
            "baseColorFactor": [*(linear_channel(c) for c in bytes.fromhex(srgb)), 1],
            "metallicFactor": metal, "roughnessFactor": rough,
        },
    })


def ellipse(rx, ry, count, phase=0):
    return [(rx * cos(2*pi*i/count + phase), ry * sin(2*pi*i/count + phase)) for i in range(count)]


def outline(ring, height, axis="z", sign=1):
    # For either outward direction, viewed from outside the rings are counterclockwise.
    if axis == "y":
        return np.array([(x, height, -y) for x, y in ring])
    return np.array([(sign*x, y, sign*height) for x, y in ring])


def band(faces, a, b):
    for i in range(len(a)):
        j = (i + 1) % len(a)
        faces.polygon((a[i], a[j], b[j], b[i]))


def turned_face(doc, data, node, steel, profile, solid):
    faces = Faces()
    rings = [outline(ellipse(r/1000, r/1000, 48), z/1000) for r, z in profile]
    for a, b in zip(rings, rings[1:]):
        band(faces, a, b)
    if solid:
        faces.polygon(rings[-1])
        faces.polygon(rings[0][::-1])
    named_mesh(doc, node)["primitives"] = [faces.emit(doc, data, steel)]


def cut_horizontal_face(doc, data, prim, ring, surface_y):
    # The shared CAD cutter expects XY. Temporarily expose X,-Z,Y, then undo
    # the permutation for both the source and the new position accessor.
    source = prim["attributes"]["POSITION"]
    original = values(doc, data, source)
    positions(doc, data, source)[:] = original[:, [0, 2, 1]] * (1, -1, 1)
    try:
        holes(doc, data, prim, [], surface_y - .00001, surface_y + .00001, [ring])
    finally:
        positions(doc, data, source)[:] = original
    result = prim["attributes"]["POSITION"]
    restored = values(doc, data, result)[:, [0, 2, 1]] * (1, 1, -1)
    positions(doc, data, result)[:] = restored
    doc["accessors"][result].update(min=restored.min(0).tolist(), max=restored.max(0).tolist())


def captive_drive(doc, data, nodes, prefix, steel):
    # R12.4 placed a flat, oversized hexagon on a solid screw and a solid tab.
    # Both sheets need an opening for the actual 2.5 mm drive to remain visible.
    mouth = ellipse(.00162, .00162, 6, pi/2)
    throat_radius = .0025 / sqrt(3)
    throat = ellipse(throat_radius, throat_radius, 6, pi/2)
    key = nodes[prefix + "_KEY_MESH"]
    rim = nodes[prefix + "_RIM_MESH"]
    for item in (rim, nodes[prefix + "_TAB_MESH"]):
        p = named_mesh(doc, item)["primitives"][0]
        top = doc["accessors"][p["attributes"]["POSITION"]]["max"][1]
        cut_horizontal_face(doc, data, p, mouth, top)
    rim_p = named_mesh(doc, rim)["primitives"][0]
    rim_top = doc["accessors"][rim_p["attributes"]["POSITION"]]["max"][1]
    height = rim["translation"][1] + rim_top - key["translation"][1]
    lip = outline(mouth, height, "y")
    shoulder = outline(throat, height - .00015, "y")
    floor = outline(throat, height - .00095, "y")
    well = Faces()
    band(well, lip, shoulder)
    band(well, shoulder, floor)
    well.polygon(floor)
    named_mesh(doc, key)["primitives"] = [well.emit(doc, data, steel)]


def ink(doc, data, colour):
    image_id = len(doc.setdefault("images", []))
    image_bytes = Path(__file__).with_name("panel-markings.png").read_bytes()
    doc["images"].append({"name": "R125 public equipment legends", "mimeType": "image/png",
                          "bufferView": append_view(doc, data, image_bytes)})
    texture_id = len(doc.setdefault("textures", []))
    doc["textures"].append({"source": image_id})
    return material_index(doc, {
        "name": "R125_AUX_PANEL_INK",
        "alphaMode": "MASK", "alphaCutoff": .38,
        "pbrMetallicRoughness": {
            "baseColorFactor": [*(linear_channel(c) for c in bytes.fromhex(colour)), 1],
            "baseColorTexture": {"index": texture_id}, "metallicFactor": .02, "roughnessFactor": .64,
        },
    })


# UV bounds are pixel edges in the 512 x 128 white-alpha atlas.
FAN = (32, 11, 109, 47)
UV = (176, 11, 365, 47)
READER_NAME = (1, 74, 491, 123)


def lettering(doc, data, material, panels, top=False):
    vertices, normals, texcoords, triangles = [], [], [], []
    right = np.array([1, 0, 0])
    up = np.array([0, 0, -1] if top else [0, 1, 0])
    normal = np.cross(right, up)
    for centre, width, box in panels:
        left, upper, right_px, lower = box
        height = width * (lower-upper) / (right_px-left)
        start = len(vertices)
        for x, y, u, v in ((-1, -1, left, lower), (1, -1, right_px, lower),
                           (1, 1, right_px, upper), (-1, 1, left, upper)):
            vertices.append(centre + right*x*width/2 + up*y*height/2)
            normals.append(normal)
            texcoords.append((u/512, v/128))
        triangles.extend((start, start+1, start+2, start, start+2, start+3))
    return {"attributes": {"POSITION": accessor(doc, data, vertices), "NORMAL": accessor(doc, data, normals),
                           "TEXCOORD_0": accessor(doc, data, texcoords)},
            "indices": accessor(doc, data, triangles, True), "material": material}


def continuous_lid_top(doc, data, cap):
    # The old wordmark was inlaid in 778 faces on a flat cover. Closing the
    # entire planar island prevents the previous lettering showing through the new print.
    p = named_mesh(doc, cap)["primitives"][0]
    positions_ = values(doc, data, p["attributes"]["POSITION"])
    triangles = values(doc, data, p["indices"]).reshape(-1, 3)
    top = positions_[:, 1].max()
    coplanar = np.all(np.abs(positions_[triangles, 1] - top) < 1e-7, axis=1)
    points = {(float(positions_[i, 0]), -float(positions_[i, 2])): int(i)
              for i in np.unique(triangles[coplanar])}
    ordered = sorted(points)

    def half_hull(seq):
        edge = []
        for c in seq:
            while len(edge) > 1:
                a, b = edge[-2:]
                cross = (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])
                if cross > 1e-13:
                    break
                edge.pop()
            edge.append(c)
        return edge[:-1]

    perimeter = [points[q] for q in half_hull(ordered) + half_hull(ordered[::-1])]
    top_fan = [(perimeter[0], perimeter[j], perimeter[j+1]) for j in range(1, len(perimeter)-1)]
    p["indices"] = accessor(doc, data, np.vstack((triangles[~coplanar], top_fan)).ravel(), True)


def hepa(doc, data, nodes):
    paint_part(doc, nodes["ENCLOSURE_SIDE_WRAP_MESH"], "silver")
    paint_part(doc, nodes["SERVICE_COVER_MESH"], "black")
    steel = metal_or_polymer(doc, "STAINLESS", "B0B2B1", .82, .36)
    for side in ("LEFT", "RIGHT"):
        for end in ("FRONT", "REAR"):
            prefix = f"SERVICE_{side}_{end}"
            captive_drive(doc, data, nodes, prefix, steel)
            paint_part(doc, nodes[prefix + "_TAB_MESH"], "black")
        for cap in (1, 2):
            paint_part(doc, nodes[f"{side}_HANDLE_CAP_{cap}_MESH"], "silver")
    for button in ("FAN_BUTTON", "UV_LIGHT_BUTTON"):
        turned_face(doc, data, nodes[button+"_MESH"], steel,
                    [(8.65, -.07), (8.65, .10), (8.45, .31), (7.82, .49), (7.55, .50)], True)
        # The machined surround masks the outer edge of the switch's illuminated disc.
        turned_face(doc, data, nodes[button+"_BEZEL_MESH"], steel,
                    [(13.50, -.17), (13.50, .02), (13.24, .25), (12.04, .64),
                     (11.47, .68), (10.10, .66), (9.64, .46), (9.64, .25)], False)
    named_mesh(doc, nodes["PREFILTER_WIRE_MESH"])["primitives"][0]["material"] = steel
    panel = nodes["FRONT_BUTTON_ESCUTCHEON_MESH"]
    panel_mesh = named_mesh(doc, panel)
    front = doc["accessors"][panel_mesh["primitives"][0]["attributes"]["POSITION"]]["max"][2]
    labels = []
    for button, box, width in (("FAN_BUTTON_MESH", FAN, .0095), ("UV_LIGHT_BUTTON_MESH", UV, .023)):
        x = nodes[button]["translation"][0] - panel["translation"][0]
        labels.append((np.array([x, -.01820, front + .00008]), width, box))
    panel_mesh["primitives"].append(lettering(doc, data, ink(doc, data, "BFC1BE"), labels))


def reader(doc, data, nodes, asset_id):
    if asset_id == LID:
        continuous_lid_top(doc, data, nodes["ILLUMINATION_COVER_MESH"])
        paint_part(doc, nodes["ILLUMINATION_COVER_MESH"], "black")
        for part in ("ILLUMINATION_HOUSING_MESH", "LID_SHOULDER_MESH", "LID_FRONT_GROOVE_MESH",
                     "LID_REAR_GROOVE_MESH"):
            paint_part(doc, nodes[part], "silver")
        label = nodes["ILLUMINATION_LABEL_MESH"]
        centre = np.array([0, .00008, 0])
        named_mesh(doc, label)["primitives"] = [
            lettering(doc, data, ink(doc, data, "BABCB9"), [(centre, .043, READER_NAME)], top=True)]
        return
    plating = metal_or_polymer(doc, "CONTACT_PLATING", "C6AD76", .80, .33)
    for name in ("CONNECTOR_1_CONTACTS_MESH", "CONNECTOR_2_CONTACTS_MESH"):
        named_mesh(doc, nodes[name])["primitives"][0]["material"] = plating
    # Place the print on the flat leading margin of the detector seat, clear of
    # the optical window, 96 individual windows and the top of the placement datum.
    seat = nodes["DETECTOR_SEAT_MESH"]
    centre = np.array([.0659, .00056, -.00435]) - seat["translation"]
    named_mesh(doc, seat)["primitives"].append(
        lettering(doc, data, ink(doc, data, "81847F"), [(centre, .037, READER_NAME)], top=True))


def quick_connect(doc, data, nodes, pump):
    body = nodes["PUMP_HOSE_NOZZLE_MESH" if pump else "MANIFOLD_COUPLER_BRASS_MESH"]
    bore = nodes["PUMP_HOSE_BORE_MESH" if pump else "MANIFOLD_COUPLER_BORE_MESH"]
    sign = 1 if pump else -1
    outer_prim = named_mesh(doc, body)["primitives"][0]
    bounds = doc["accessors"][outer_prim["attributes"]["POSITION"]]
    front = bounds["max" if pump else "min"][2]
    bore_mesh = named_mesh(doc, bore)
    old = doc["accessors"][bore_mesh["primitives"][0]["attributes"]["POSITION"]]
    rx, ry = old["max"][:2]
    # Preserve each branch's as-exported Y proportion and hose-axis datum.
    ring = ellipse(rx, ry, 32)
    holes(doc, data, outer_prim, [], front - .000005, front + .000005, [ring])
    z = sign*(body["translation"][2] + front - bore["translation"][2])
    depth = .0020 if pump else .0017
    shoulder = ellipse(rx*.91, ry*.91, 32)
    a, b, c = (outline(r, h, sign=sign) for (r, h) in
               ((ring, z), (shoulder, z - .00022), (shoulder, z - depth)))
    sleeve, bottom = Faces(), Faces()
    band(sleeve, a, b)
    band(sleeve, b, c)
    bottom.polygon(c)
    # Reuse the exterior brass's optical properties on these small untextured bore facets.
    metal = deepcopy(doc["materials"][outer_prim["material"]])
    metal.pop("normalTexture", None)
    brass = material_index(doc, metal)
    shadow = metal_or_polymer(doc, "SOCKET_INTERIOR", "363835", .10, .62)
    bore_mesh["primitives"] = [sleeve.emit(doc, data, brass), bottom.emit(doc, data, shadow)]


def apply(doc, binary, asset_id):
    if asset_id not in CHANGED or doc["asset"].get("extras", {}).get(MARK):
        return doc, binary
    data = bytearray(binary)
    nodes = {n.get("name"): n for n in doc["nodes"]}
    if asset_id == HEPA:
        hepa(doc, data, nodes)
    elif asset_id in (READER, LID):
        reader(doc, data, nodes, asset_id)
    else:
        quick_connect(doc, data, nodes, asset_id == PUMP)
    doc["asset"].setdefault("extras", {})[MARK] = True
    doc["buffers"][0]["byteLength"] = len(data)
    return doc, bytes(data)
