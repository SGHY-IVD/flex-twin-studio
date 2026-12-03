"""Installed deck fasteners and power-switch contact for both Flex caddy families."""

from math import cos, pi, sin
import numpy as np
from lab11.wide.geometry import Faces, holes, values
from lab12.caddies.deck_mount import standard_screw

ASSETS = {
    f"R03/modules/{model}_{side}"
    for model in ("flex_heater_shaker_module_v1", "temperature_module_v2")
    for side in ("left", "right")
}
# Common deck coordinates from the Temperature Module's two screw-axis datums.
# Handed modules are already posed by their source parent transforms.
LEGACY_HEATER_DRIVE_DEPTH = 1.07  # R11 migration input; registered products take the shared bolt.
CENTRES_MM = [(-107.0, -43.0), (140.0, -43.0)]
MARK = "fdt_caddy_fasteners_r12"


def positions(doc, binary, index):
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    return np.ndarray(
        (a["count"], 3),
        "<f4",
        binary,
        v.get("byteOffset", 0) + a.get("byteOffset", 0),
        strides=(v.get("byteStride", 12), 4),
    )


def pierce_frame(doc, binary, primitive, origin):
    # The R11 cutter interpolates CAD normals and all UV sets. Its XY plane
    # corresponds to X,-Z on the caddy. Restore source bytes after slicing.
    src = primitive["attributes"]["POSITION"]
    before = values(doc, binary, src)
    sites = [
        (x / 1000 - origin[0], origin[2] - z / 1000, 0.00455) for x, z in CENTRES_MM
    ]
    positions(doc, binary, src)[:] = before[:, (0, 2, 1)] * (1, -1, 1)
    try:
        holes(doc, binary, primitive, sites)
    finally:
        positions(doc, binary, src)[:] = before
    result = primitive["attributes"]["POSITION"]
    points = values(doc, binary, result)[:, (0, 2, 1)] * (1, 1, -1)
    positions(doc, binary, result)[:] = points
    doc["accessors"][result].update(
        min=points.min(axis=0).tolist(), max=points.max(axis=0).tolist()
    )


def ring(x, z, radius, y, hexagonal=False):
    # Subdivide each straight hex wall into four edges so that the drive and
    # round head share exactly the same vertex positions along their boundary.
    corners = 6 if hexagonal else 24
    points = (
        np.array(
            [
                [
                    x + radius * cos(2 * pi * i / corners),
                    y,
                    z - radius * sin(2 * pi * i / corners),
                ]
                for i in range(corners)
            ]
        )
        / 1000
    )
    if not hexagonal:
        return points
    return np.array(
        [
            p + (points[(i + 1) % 6] - p) * j / 4
            for i, p in enumerate(points)
            for j in range(4)
        ]
    )


def band(faces, outer, inner):
    for i in range(len(outer)):
        j = (i + 1) % len(outer)
        faces.polygon([outer[i], outer[j], inner[j], inner[i]])


def seat(faces, x, z):
    # The inner end of the Heater-Shaker frame is an open 6 mm rail in R11.
    # The rounded ear also supplies metal under the unsupported half of the head.
    outer_top = ring(x, z, 4.55, 0.0)
    outer_bottom = ring(x, z, 4.55, -3.2)
    rim = ring(x, z, 4.28, -0.14)
    shoulder = ring(x, z, 2.62, -1.8)
    bore = ring(x, z, 2.62, -3.2)
    for a, b in (
        (outer_bottom, outer_top),
        (outer_top, rim),
        (rim, shoulder),
        (shoulder, bore),
        (bore, outer_bottom),
    ):
        band(faces, a, b)


def screw(faces, x, z, heater):
    if not heater:
        return standard_screw(faces, x, z)
    # Legacy R11/R12 Heater-Shaker pilot for the original conical seat.
    # The fitted master replaces this seat and screw together.
    top, radius, bearing, shoulder = -.42, 3.72, -1.76, 2.59
    underside = ring(x, z, shoulder, bearing)
    cap = ring(x, z, radius, top - 0.18)
    crown = ring(x, z, radius - 0.20, top)
    mouth = ring(x, z, 1.59, top, True)
    throat = ring(x, z, 1.45, top - 0.13, True)  # 2.51 mm across opposite flats
    floor = ring(x, z, 1.45, top - LEGACY_HEATER_DRIVE_DEPTH, True)
    shank = ring(x, z, 2.04, bearing)
    bottom = ring(x, z, 2.04, -3.65)
    for a, b in (
        (bottom, shank),
        (shank, underside),
        (underside, cap),
        (cap, crown),
        (crown, mouth),
        (mouth, throat),
        (throat, floor),
    ):
        band(faces, a, b)
    faces.polygon(floor)
    faces.polygon(bottom[::-1])


def switch_contact(faces):
    # Local X increases towards the heater's pushbutton. The rear overlaps the
    # existing lever toe, the nose stops at 0.12 mm visual clearance.
    def face(x, yc, width, height, chamfer):
        z = -65.0
        w, h, c = width / 2, height / 2, chamfer
        yz = [
            (-h, -w + c),
            (-h + c, -w),
            (h - c, -w),
            (h, -w + c),
            (h, w - c),
            (h - c, w),
            (-h + c, w),
            (-h, w - c),
        ]
        return np.array([(x, yc + y, z + dz) for y, dz in yz]) / 1000

    sections = [
        face(-19.25, -9.45, 4.15, 2.6, 0.42),
        face(-18.55, -10.23, 4.9, 3.95, 0.55),
        face(-16.52, -10.48, 4.9, 3.95, 0.55),
        face(-16.07, -10.50, 4.12, 3.15, 0.53),
    ]
    for a, b in zip(sections, sections[1:]):
        band(faces, a, b)
    faces.polygon(sections[-1])
    faces.polygon(sections[0][::-1])


def material(doc, name, color, metal, roughness):
    # New hardware has no source UVs. Its small machined faces use constant
    # glTF PBR factors without requiring any textures or generated coordinates.
    doc["materials"].append(
        {
            "name": name,
            "pbrMetallicRoughness": {
                "baseColorFactor": [*color, 1.0],
                "metallicFactor": metal,
                "roughnessFactor": roughness,
            },
        }
    )
    return len(doc["materials"]) - 1


def child(doc, data, parent, name, faces, material_id, note):
    mesh = {"name": name, "primitives": [faces.emit(doc, data, material_id)]}
    index = len(doc["meshes"])
    doc["meshes"].append(mesh)
    parent.setdefault("children", []).append(len(doc["nodes"]))
    doc["nodes"].append(
        {
            "name": name,
            "mesh": index,
            "extras": {"fdt_role": "surface_detail", "basis": note},
        }
    )


def apply(doc, binary, asset_id):
    if asset_id not in ASSETS:
        return doc, binary
    heater = "heater_shaker" in asset_id
    named = {n.get("name"): n for n in doc["nodes"]}
    frame = named["CADDY_TOP_FRAME_MESH" if heater else "CADDY_DECK_FRAME_MESH"]
    parent = named["CADDY" if heater else "TEMPERATURE_CADDY"]
    if parent.get("extras", {}).get(MARK):
        return doc, binary
    data = bytearray(binary[: doc["buffers"][0]["byteLength"]])
    steel = material(doc, "R12_CADDY_SOCKET_HEAD_STEEL", (0.41, 0.42, 0.42), 0.90, 0.34)
    if heater:
        mesh = doc["meshes"][frame["mesh"]]
        pierce_frame(doc, data, mesh["primitives"][0], frame["translation"])
        collar = Faces()
        for x, z in CENTRES_MM:
            seat(collar, x, z)
        aluminum = material(
            doc, "R12_CADDY_COUNTERSINK_ALUMINUM", (0.57, 0.584, 0.577), 0.57, 0.47
        )
        child(
            doc,
            data,
            parent,
            "CADDY_DECK_COUNTERSINKS_R12",
            collar,
            aluminum,
            "Two recessed seats cut into opposite crossbars, in caddy-local metres",
        )
        contact = Faces()
        switch_contact(contact)
        polymer = material(
            doc, "R12_CADDY_SWITCH_CONTACT_POLYMER", (0.026, 0.031, 0.033), 0.0, 0.46
        )
        child(
            doc,
            data,
            parent,
            "CADDY_SWITCH_CONTACT_FOOT_R12",
            contact,
            polymer,
            "Photo-based exterior representation. Static rest position aligned with the heater power button",
        )
    fasteners = Faces()
    for x, z in CENTRES_MM:
        screw(fasteners, x, z, heater)
    child(
        doc,
        data,
        parent,
        "CADDY_DECK_SOCKET_HEADS_R12",
        fasteners,
        steel,
        "Installed pair at the deck fastening axes. Recessed hex drive uses a geometric floor and six flats",
    )
    parent.setdefault("extras", {})[MARK] = True
    data.extend(bytes(-len(data) % 4))
    doc["buffers"][0]["byteLength"] = len(data)
    return doc, bytes(data)
