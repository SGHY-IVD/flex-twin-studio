"""Physical material and small hardware details for the Stacker, clips and waste chute."""

from copy import deepcopy
from io import BytesIO
from math import cos, pi, sin

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from lab10.enclosure.geometry import append_view
from lab11.wide.geometry import Faces, accessor, values
from lab12.caddies.surface import band, ring
from lab12.hardware_finishes.surface import linear_channel, material_index


STACKER = "R03/stacker/flex_stacker_gen1"
SHUTTLE = "R03/stacker/flex_stacker_labware_shuttle"
HUB = "R03/stacker/flex_stacker_power_data_hub"
CHUTE = "R03/chute/flex_waste_chute"
COVER = "R03/chute/flex_waste_chute_cover"
PLATES = "R03/plates/"
CLIP_ASSETS = {"room", "R05/device/flex"} | {PLATES + name for name in (
    "flex_deck_tile_col_1", "flex_deck_tile_col_2", "flex_deck_tile_col_3",
    "flex_stacker_deck_plate", "flex_waste_chute_staging_deck_plate", "flex_staging_area_right_slot",
)}
CLIP_NAMES = {prefix + "_" + suffix for prefix in ("STANDARD", "WORK", "STAGING")
              for suffix in ("BLUE_SPRING_CLIP_MESH", "PASSIVE_CLIPS_MESH")}
REFINED = CLIP_ASSETS | {STACKER, HUB, CHUTE, COVER}


def finish(doc, name, color, metal, roughness, *, extensions=None, extras=None):
    material = {"name": "R125_" + name, "pbrMetallicRoughness": {
        "baseColorFactor": [*(linear_channel(c) for c in bytes.fromhex(color)), 1],
        "metallicFactor": metal, "roughnessFactor": roughness,
    }}
    if extensions:
        material["extensions"] = extensions
    if extras:
        material["extras"] = extras
    return material_index(doc, material)


def black_insert(doc):
    return finish(doc, "CONNECTOR_INSULATOR", "26282A", 0, .44)


def mesh_for(doc, name):
    node = next(node for node in doc["nodes"] if node.get("name") == name)
    return doc["meshes"][node["mesh"]]


def bind(mesh, index):
    for primitive in mesh["primitives"]:
        primitive["material"] = index


def socket_head(faces, x, z, level, radius=3.35, height=1.30):
    # Millimetres in the existing corner clip's mounting aperture. The recess
    # has a real floor. On the flat silver deck its edge remains visible through the clip.
    lower = ring(x, z, radius, level + .03)
    edge = ring(x, z, radius, level + height * .48)
    shoulder = ring(x, z, radius * .83, level + height)
    mouth = ring(x, z, radius * .39, level + height, True)
    floor = ring(x, z, radius * .36, level + height * .31, True)
    for outer, inner in ((lower, edge), (edge, shoulder), (shoulder, mouth), (mouth, floor)):
        band(faces, outer, inner)
    faces.polygon(floor)


def clip_material(doc, blue):
    return finish(doc, "DECK_CLIP_" + ("BLUE" if blue else "CLEAR"),
                  "66A9E3" if blue else "F1F5F4", 0, .14 if blue else .10,
                  extensions={"KHR_materials_ior": {"ior": 1.49},
                              "KHR_materials_transmission": {"transmissionFactor": .76 if blue else .90},
                              "KHR_materials_volume": {"thicknessFactor": .0018,
                                  "attenuationDistance": .018,
                                  "attenuationColor": [.45, .71, .94] if blue else [.91, .97, .97]}})


def seated_clip(doc, data, primitive, centres, level):
    # The old molded floor spans -3 to -1 mm, hidden inside the deck. Its
    # +16 mm guide tips match the reference. Bring just the floor up to the
    # surface, tapering the offset into the existing ribs below +4.4 mm.
    attrs = primitive["attributes"]
    xyz = values(doc, data, attrs["POSITION"])
    normals = values(doc, data, attrs["NORMAL"])
    y = xyz[:, 1] * 1000 - level
    xyz[:, 1] += .00295 * np.clip((4.4 - y) / 5.4, 0, 1)
    normals[(y > -1) & (y < 4.4), 1] /= 1 - 2.95 / 5.4
    normals /= np.linalg.norm(normals, axis=1)[:, None]

    # The photographed central screw sits inside a raised transparent boss.
    # Keep the molded collar in the same draw call as the clip body.
    collars = Faces()
    for x, z in centres:
        rings = [ring(x, z, radius, level + height) for radius, height in (
            (4.80, 1.89), (4.80, 2.44), (4.43, 2.78), (3.48, 2.78), (3.26, 2.24), (3.26, 1.89))]
        for outer, inner in zip(rings, rings[1:]):
            band(collars, outer, inner)
    added = np.asarray(collars.vertices)
    old_count = len(xyz)
    uv = values(doc, data, attrs["TEXCOORD_0"])
    # Use planar coordinates on the new clear collar for future surface maps.
    attrs["POSITION"] = accessor(doc, data, np.vstack((xyz, added[:, :3])))
    attrs["NORMAL"] = accessor(doc, data, np.vstack((normals, added[:, 3:])))
    attrs["TEXCOORD_0"] = accessor(doc, data, np.vstack((uv, added[:, (0, 2)] / .034)))
    indices = values(doc, data, primitive["indices"]).ravel()
    primitive["indices"] = accessor(doc, data, np.r_[indices, np.asarray(collars.indices) + old_count], True)


def deck_clips(doc, data):
    screw = finish(doc, "DECK_CLIP_FASTENER", "9CA1A1", .89, .31)
    caps = {blue: clip_material(doc, blue) for blue in (True, False)}
    fasteners = {}
    matched = set()
    for node in doc["nodes"]:
        name = node.get("name", "").split(".")[0]
        if name not in CLIP_NAMES or node["mesh"] in matched:
            continue
        matched.add(node["mesh"])
        blue = "BLUE_SPRING" in name
        staging = name.startswith("STAGING_")
        key = staging, blue
        mesh = doc["meshes"][node["mesh"]]
        if len(mesh["primitives"]) != 1:
            raise ValueError(f"Unexpected corner-clip geometry on {name}")
        bind(mesh, caps[blue])
        x_offset, level = (164, 14.5) if staging else (0, 0)
        corners = [(0, -86)] if blue else [(0, 0), (128, 0), (128, -86)]
        centres = [(x + x_offset, z) for x, z in corners]
        seated_clip(doc, data, mesh["primitives"][0], centres, level)
        if key not in fasteners:
            faces = Faces()
            for x, z in centres:
                socket_head(faces, x, z, level + 2.24)
            fasteners[key] = faces.emit(doc, data, screw)
        # Embedded copies use the same clip-local coordinates. Share accessors
        # without changing mesh instances, deck replacement or selection paths.
        mesh["primitives"].append(deepcopy(fasteners[key]))
    if not matched:
        raise ValueError("Missing deck clip meshes")


def chute(doc):
    inner_coat = finish(doc, "CHUTE_INNER_POWDER_COAT", "393B3C", .08, .52,
                        extras={"r125PaintFamily": "black", "chuteInterior": "powder-coated steel"})
    tab = finish(doc, "CHUTE_DARK_TAB", "292B2D", .025, .43)
    walls = {"CONTINUOUS_INCLINED_BAFFLE_MESH", "FRONT_DOWNSPOUT_WALL_MESH", "INTAKE_BACK_WALL_MESH",
             "LEFT_CHUTE_CHEEK_MESH", "RIGHT_CHUTE_CHEEK_MESH", "OUTLET_REAR_WALL_MESH"}
    for name in walls:
        for p in mesh_for(doc, name)["primitives"]:
            if doc["materials"][p["material"]]["name"] == "MAT_LABWARE_PP_R06":
                p["material"] = inner_coat
    bind(mesh_for(doc, "BAFFLE_RETURN_FOLD_MESH"), inner_coat)
    for name in ("OUTLET_SIDE_TAB_MESH", "OUTLET_SIDE_TAB_BACKPLATE_MESH"):
        bind(mesh_for(doc, name), tab)


def tower(doc, data):
    # The removable shuttle is light metal in the illustrated pin-alignment
    # procedure. Both copies already contain the same brushed-aluminum finish.
    aluminum = next(i for i, m in enumerate(doc["materials"]) if m["name"] == "MAT_FLEX_ALUMINUM_R06")
    bind(mesh_for(doc, "SHUTTLE_ANODIZED_PALLET_MESH"), aluminum)
    rim = mesh_for(doc, "POWER_DATA_PORT_BEZEL_MESH")
    bind(rim, aluminum)
    bind(mesh_for(doc, "POWER_DATA_PORT_DARK_MESH"), black_insert(doc))
    # The official connection drawing shows a red alignment index at the top
    # of the tower's socket. Add the ink to its existing +X-facing metal bezel.
    red = finish(doc, "STACKER_SOCKET_INDEX_RED", "AA3131", .02, .47)
    index_mark = Faces()
    for theta in range(-9, 9, 3):
        angles = [theta * pi / 180, (theta + 3) * pi / 180]
        points = [(0.000325, r * cos(a), r * sin(a))
                  for r, a in ((.00875, angles[0]), (.00875, angles[1]),
                               (.0074, angles[1]), (.0074, angles[0]))]
        index_mark.polygon(points)
    rim["primitives"].append(index_mark.emit(doc, data, red))


def socket_circle(radius, depth, sign):
    return [(radius * cos(i * 2 * pi / 32) / 1000, sign * radius * sin(i * 2 * pi / 32) / 1000,
             sign * depth / 1000) for i in range(32)]


def plug_receiver(doc, data, shell, insulator, aux):
    # All values are in the local frame of the existing shell and insert. The
    # terminal mounting planes and the original cable anchor stay coincident.
    sign = -1 if aux else 1
    radius, bore = (6.80, 5.15) if aux else (5.50, 4.05)
    insert_offset, tip, setback = (.44, .34, .65) if aux else (.80, .55, .99)
    metal = finish(doc, "HUB_CONNECTOR_COLLAR", "ACAEAD", .87, .30)
    outer_face = insert_offset + tip
    shell_rings = [socket_circle(r, z, sign) for r, z in (
        (radius, -.3), (radius, outer_face - .20), (radius - .23, outer_face),
        (bore + .20, outer_face), (bore, outer_face - .16))]
    sleeve = Faces()
    for outer, inner in zip(shell_rings, shell_rings[1:]):
        band(sleeve, outer, inner)
    shell["primitives"] = [sleeve.emit(doc, data, metal)]
    rings = [socket_circle(r, z, sign) for r, z in (
        (bore, tip - .16), (bore - .48, tip - .22), (bore - .55, tip - setback))]
    body = Faces()
    for outer, inner in zip(rings, rings[1:]):
        band(body, outer, inner)
    body.polygon(rings[-1])
    insulator["primitives"] = [body.emit(doc, data, black_insert(doc))]


def keyed_opening(width, height, shoulder, depth):
    # A rear-facing profile in its existing node-local coordinate system.
    x, y, b = width / 2, height / 2, .42
    outline = [(-x + b, -y), (x - b, -y), (x, -y + b), (x, y - shoulder),
               (x - shoulder, y), (-x + shoulder, y), (-x, y - shoulder), (-x, -y + b)]
    return [(-u / 1000, v / 1000, -depth / 1000) for u, v in outline]


def rear_inlets(doc, data):
    # Keep the USB and IEC keyed profiles and the three existing IEC blades
    # separate. Warm/green/purple in the manual are cable diagram callouts.
    metal = finish(doc, "HUB_CONNECTOR_COLLAR", "ACAEAD", .87, .30)
    black = black_insert(doc)
    shadow = finish(doc, "HUB_PORT_FLOOR", "141618", 0, .54)
    for name, width, height, bevel, border, top, bottom, surround in (
        ("HUB_REAR_USB_B_SHELL_MESH", 12.8, 11.8, 2.6, 1.0, .36, -.05, metal),
        ("HUB_IEC_INLET_RIM_MESH", 27.0, 16.0, 3.15, 1.7, .49, .10, black),
    ):
        rings = [keyed_opening(width, height, bevel, -.06), keyed_opening(width, height, bevel, top - .12),
                 keyed_opening(width - .30, height - .30, bevel, top),
                 keyed_opening(width - 2 * border, height - 2 * border, bevel - .27, top),
                 keyed_opening(width - 2 * border - .22, height - 2 * border - .22, bevel - .27, bottom)]
        rim = Faces()
        for outer, inner in zip(rings, rings[1:]):
            band(rim, outer, inner)
        recess = Faces()
        recess.polygon(rings[-1])
        mesh_for(doc, name)["primitives"] = [rim.emit(doc, data, surround), recess.emit(doc, data, shadow)]
    # USB-B's dielectric tongue lies inside the metal aperture. Its side walls
    # and the floor terminate separately; the clearances stay visible obliquely.
    tongue = Faces()
    back = keyed_opening(6.3, 2.8, .52, -.16)
    tip = keyed_opening(6.1, 2.6, .47, .09)
    band(tongue, back, tip)
    tongue.polygon(tip)
    mesh_for(doc, "HUB_REAR_USB_B_INSERT_MESH")["primitives"] = [tongue.emit(doc, data, black)]


def port_text(doc, data):
    # The art contains only the verified connector legends, on transparent ink.
    # DejaVu Sans is also used by the enclosure graphics in this workbench.
    labels = ("S-1", "S-2", "S-3", "S-4", "USB", "IEC")
    image = Image.new("RGBA", (384, 128), (222, 225, 224, 0))
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 43)
    except OSError:
        font = ImageFont.load_default(size=43)
    for i, label in enumerate(labels):
        draw.text((i % 3 * 128 + 64, i // 3 * 64 + 32), label, (222, 225, 224, 255),
                  font=font, anchor="mm", stroke_width=0)
    out = BytesIO()
    image.save(out, format="PNG")
    view = append_view(doc, data, out.getvalue())
    images = doc.setdefault("images", [])
    images.append({"name": "Stacker hub port legends", "mimeType": "image/png", "bufferView": view})
    textures = doc.setdefault("textures", [])
    textures.append({"source": len(images) - 1})
    ink = material_index(doc, {"name": "R125_HUB_PORT_INK", "alphaMode": "MASK", "alphaCutoff": .45,
        "pbrMetallicRoughness": {"baseColorTexture": {"index": len(textures) - 1},
                               "metallicFactor": 0, "roughnessFactor": .55}})
    # The front rail faces +Z. The back plate faces -Z, so its local +U
    # points towards -X. Coordinates are local to each existing CAD mesh.
    surfaces = [("HUB_LOWER_RECESS_MESH", 1,
                 [(i, x - 75 + 10.4, -1.65, 41.05) for i, x in enumerate((25, 58, 92, 125))]),
                ("HUB_REAR_IO_PANEL_MESH", -1, [(4, -.5, 29.3, -.31), (5, 0, -9.6, -.31)])]
    for name, sign, fields in surfaces:
        points, normals, coords, indices = [], [], [], []
        for label, x, y, z in fields:
            start = len(points)
            u, v = label % 3, label // 3
            for dx, dy, s, t in ((-1, -1, 0, 1), (1, -1, 1, 1), (1, 1, 1, 0), (-1, 1, 0, 0)):
                points.append(((x + sign * dx * 5.0) / 1000, (y + dy * 2.5) / 1000, z / 1000))
                normals.append((0, 0, sign))
                coords.append(((u + s) / 3, (v + t) / 2))
            indices.extend((start, start + 1, start + 2, start, start + 2, start + 3))
        mesh_for(doc, name)["primitives"].append({"attributes": {"POSITION": accessor(doc, data, points),
            "NORMAL": accessor(doc, data, normals), "TEXCOORD_0": accessor(doc, data, coords)},
            "indices": accessor(doc, data, indices, True), "material": ink})


def hub(doc, data):
    insert = black_insert(doc)
    black_coat = finish(doc, "HUB_TOP_COAT", "343638", .12, .52, extras={"r125PaintFamily": "black"})
    cap = mesh_for(doc, "HUB_TOP_CAP_MESH")
    bind(cap, black_coat)
    top_screws = Faces()
    for x in (-68, 68):
        socket_head(top_screws, x, 44, 1.45, radius=2.12, height=.35)
    cap["primitives"].append(top_screws.emit(doc, data, finish(doc, "HUB_LID_FASTENER", "4E5050", .69, .43)))
    for name in ("HUB_LOWER_RECESS_MESH", "HUB_FRONT_SWITCH_ROCKER_MESH"):
        bind(mesh_for(doc, name), insert)
    # Give the rocker's two edges different heights without moving the switch
    # mount, status lens, or either face of its fixed trim.
    rocker = mesh_for(doc, "HUB_FRONT_SWITCH_ROCKER_MESH")["primitives"][0]
    attrs = rocker["attributes"]
    verts = values(doc, data, attrs["POSITION"])
    normals = values(doc, data, attrs["NORMAL"])
    verts[:, 2] += .055 * verts[:, 1]
    normals[:, 1] -= .055 * normals[:, 2]
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    attrs["POSITION"] = accessor(doc, data, verts)
    attrs["NORMAL"] = accessor(doc, data, normals)
    share = {}
    for prefix in ("S1", "S2", "S3", "S4", "AUX_1", "AUX_2"):
        aux = prefix.startswith("AUX")
        shell = mesh_for(doc, "HUB_" + prefix + "_SHELL_MESH")
        socket = mesh_for(doc, "HUB_" + prefix + "_SOCKET_MESH")
        if aux not in share:
            plug_receiver(doc, data, shell, socket, aux)
            share[aux] = shell["primitives"], socket["primitives"]
        else:
            shell["primitives"], socket["primitives"] = deepcopy(share[aux])
    rear_inlets(doc, data)
    port_text(doc, data)


def apply(doc, binary, asset_id):
    if asset_id not in REFINED or doc["asset"].get("extras", {}).get("r125DeckFixtureDetail"):
        return doc, binary
    data = bytearray(binary)
    if asset_id in CLIP_ASSETS:
        deck_clips(doc, data)
    elif asset_id == CHUTE:
        chute(doc)
    elif asset_id == COVER:
        opaque = finish(doc, "CHUTE_COVER_BLACK", "323435", .035, .47)
        for mesh in doc["meshes"]:
            bind(mesh, opaque)
    elif asset_id == STACKER:
        tower(doc, data)
    elif asset_id == HUB:
        hub(doc, data)
    doc["asset"].setdefault("extras", {})["r125DeckFixtureDetail"] = True
    doc["buffers"][0]["byteLength"] = len(data)
    return doc, bytes(data)
