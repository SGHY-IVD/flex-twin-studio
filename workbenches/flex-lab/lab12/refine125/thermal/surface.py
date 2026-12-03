"""Photo-registered fixed details for the Flex Temperature and Heater-Shaker families."""
from copy import deepcopy
from math import cos, radians, sin
from pathlib import Path

import numpy as np

from lab10.enclosure.geometry import append_view, circ, rect
from lab11.wide.geometry import Faces, accessor, holes, values
from lab12.caddies.surface import band, positions
from . import artwork

HERE = Path(__file__).resolve().parent
MARK = "fdt_thermal_surface_r125"
TEMPERATURE = {f"R03/modules/temperature_module_v2_{side}" for side in ("left", "right")}
SHAKER = {f"R03/modules/flex_heater_shaker_module_v1_{side}" for side in ("left", "right")}
BORES = {
    "R04/temperature/temperature_24_tube_block": ("TUBE_BLOCK_24_MESH", 2),
    "R04/temperature/opentrons_96_well_aluminum_block": ("PCR_BLOCK_96_MESH", 2),
    "R04/shaker/opentrons_96_pcr_adapter": ("PCR_SOCKET_INNER_LANDS_MESH", 0),
}
TARGETS = TEMPERATURE | SHAKER | BORES.keys()


def material(doc, name, color, metal, rough, **props):
    doc["materials"].append({
        "name": name,
        "pbrMetallicRoughness": {
            "baseColorFactor": [*color, 1], "metallicFactor": metal, "roughnessFactor": rough,
        },
        **props,
    })
    return len(doc["materials"]) - 1


def printed_ink(doc, data):
    view = append_view(doc, data, HERE.joinpath("thermal-prints.png").read_bytes())
    doc.setdefault("images", []).append({"name": "R125_THERMAL_PRINTS", "mimeType": "image/png", "bufferView": view})
    # Clamp texture edges. A two-pixel clear gutter surrounds each printed design.
    sampler = {"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}
    samplers = doc.setdefault("samplers", [])
    if sampler not in samplers:
        samplers.append(sampler)
    doc.setdefault("textures", []).append({"sampler": samplers.index(sampler), "source": len(doc["images"])-1})
    index = material(doc, "R125_THERMAL_PRINT_INK", (1, 1, 1), 0, .59, alphaMode="BLEND")
    doc["materials"][index]["pbrMetallicRoughness"]["baseColorTexture"] = {"index": len(doc["textures"])-1}
    return index


def node_parts(doc, node):
    return doc["meshes"][node["mesh"]]["primitives"]


def add_mesh(doc, parent, name, parts):
    doc["meshes"].append({"name": name, "primitives": parts})
    parent.setdefault("children", []).append(len(doc["nodes"]))
    doc["nodes"].append({"name": name, "mesh": len(doc["meshes"])-1,
                         "extras": {"fdt_role": "surface_detail"}})


def sheet(doc, data, mat, region, center, across, down, outward):
    """A printed film in millimetres, with image axes explicit on both sides of the device."""
    c,u,v = (np.array(a, dtype=float) for a in (center, across, down))
    xy = np.array([[-.5,-.5], [.5,-.5], [.5,.5], [-.5,.5]])
    pos = (c + xy[:, :1]*u + xy[:, 1:]*v)/1000
    lo = np.array(region[:2])/artwork.SIZE
    hi = np.array(region[2:])/artwork.SIZE
    uv = lo + (xy+.5)*(hi-lo)
    ids = [0,1,2,0,2,3] if np.dot(np.cross(u,v), outward)>0 else [0,2,1,0,3,2]
    return {"attributes": {"POSITION": accessor(doc,data,pos), "NORMAL": accessor(doc,data,[outward]*4),
                           "TEXCOORD_0": accessor(doc,data,uv)},
            "indices": accessor(doc,data,ids,True), "material": mat}


def flat_cutouts(doc, data, primitive, rings, y):
    """Subtract only the planar skin. Keep the CAD UVs and all facing/side triangles."""
    source = primitive["attributes"]["POSITION"]
    prior = values(doc,data,source)
    # The general cutter expects a counterclockwise XY polygon and a Z depth.
    # Local X,Z,Y is sufficient because its interpolated normals are still the original ones.
    positions(doc,data,source)[:] = prior[:, (0,2,1)]
    try:
        holes(doc,data,primitive,[],zmin=y-.000008,zmax=y+.000008,cutouts=rings)
    finally:
        positions(doc,data,source)[:] = prior
    dest = primitive["attributes"]["POSITION"]
    new = values(doc,data,dest)[:, (0,2,1)]
    positions(doc,data,dest)[:] = new
    doc["accessors"][dest].update(min=new.min(0).tolist(),max=new.max(0).tolist())


def level_ring(contour, y, top):
    return [[x,y,z] for x,z in (reversed(contour) if top else contour)]


def flat_sides(doc, data, mesh_node, mat):
    """Expose the silver lower skin of the metal base while preserving the dark chassis sides."""
    mesh = doc["meshes"][mesh_node["mesh"]]
    p = mesh["primitives"][0]
    pts = values(doc,data,p["attributes"]["POSITION"])
    normal = values(doc,data,p["attributes"]["NORMAL"])
    tri = values(doc,data,p["indices"]).reshape(-1,3)
    lo = pts[:,1].min()
    underside = (pts[tri,1].max(1) < lo+.00004) & (normal[tri,1].mean(1)<-.9)
    if not underside.any():
        raise ValueError(f"Missing lower skin on {mesh_node['name']}")
    mesh["primitives"].append(dict(p, indices=accessor(doc,data,tri[underside].ravel(),True),material=mat))
    p["indices"] = accessor(doc,data,tri[~underside].ravel(),True)
    return (lo+mesh_node["translation"][1])*1000


def horizontal_data(doc, data, node, top):
    p = node_parts(doc,node)[0]
    xyz = values(doc,data,p["attributes"]["POSITION"])
    y = float(xyz[:,1].max() if top else xyz[:,1].min())
    return p, np.asarray(node.get("translation", (0,0,0))), y


def rounded_pocket(x, z, width, height, radius):
    points = []
    for sx, sz, start in ((1,1,0), (-1,1,90), (-1,-1,180), (1,-1,270)):
        for angle in range(start, start+91, 15):
            a = radians(angle)
            points.append((x+sx*(width/2-radius)+radius*cos(a),
                           z+sz*(height/2-radius)+radius*sin(a)))
    return points


def pressed_tray(doc, data, node):
    p, origin, y = horizontal_data(doc,data,node,False)
    outer, inserts = [], Faces()
    # Photo 15, referenced to the original 218.4 × 98.2 mm tray. Physical depth is estimated.
    for x, width in ((-22,72), (73,78)):
        x,z = x/1000-origin[0], -.043-origin[2]
        rings = [rounded_pocket(x,z,width/1000-2*s,.055-2*s,.0075-s)
                 for s in (0,.00055,.0015)]
        outer.append(rings[0])
        shoulder = [level_ring(r,y+dy,False) for r,dy in zip(rings,(0,.00034,.0008))]
        for a,b in zip(shoulder,shoulder[1:]):
            band(inserts,a,b)
        inserts.polygon(shoulder[-1])
    flat_cutouts(doc,data,p,outer,y)
    # The recessed walls are a continuation of the same untextured silver tray.
    p2=inserts.emit(doc,data,p["material"])
    # Use the same face material even if the shared coating later receives a UV map.
    pts=values(doc,data,p2["attributes"]["POSITION"])
    p2["attributes"]["TEXCOORD_0"]=accessor(doc,data,pts[:,(0,2)]/.08)
    node_parts(doc,node).append(p2)


def drive_contour(x, z, radius, shape):
    if shape == "cross":
        # Keep the four arms narrow and slightly tapered, with 24 boundary samples.
        arm = (.52, .42, .21, .17, .21, .42)
        return [(x+(u-x)*arm[i%6], z+(v-z)*arm[i%6])
                for i,(u,v) in enumerate(circ(x,z,radius))]
    corners=np.asarray(circ(x,z,radius*.43,6))
    return [tuple(a+(corners[(i+1)%6]-a)*j/4)
            for i,a in enumerate(corners) for j in range(4)]


def screw_seats(doc, data, node, centers, radius, top, shell, fastener, drive, name):
    """Cut the stock surface. Rebuild the seat bevel, crown or bore, walls and sunken floor."""
    p, origin, y = horizontal_data(doc,data,node,top)
    metal, dark, cutouts = Faces(), Faces(), []
    direction = -1 if top else 1
    for cx,cz in centers:
        x,z = cx/1000-origin[0],cz/1000-origin[2]
        r = radius/1000
        outline = circ(x,z,r)
        cutouts.append(outline)
        rim = level_ring(outline,y,top)
        seat = level_ring(circ(x,z,r*.88),y+direction*.00040,top)
        band(metal,rim,seat)
        if drive:
            # The head and its floor stay below the fixed panel or lower tray surface.
            opening=drive_contour(x,z,r,drive)
            mouth=level_ring(opening,y+direction*.00032,top)
            band(metal,seat,mouth)
            floor_y=y+direction*.00115
            bottom=level_ring(opening,floor_y,top)
            band(dark,mouth,bottom)
        else:
            floor_y=y+direction*.00195
            bottom=level_ring(circ(x,z,r*.86),floor_y,top)
            band(metal,seat,bottom)
        for i,position in enumerate(bottom):
            dark.polygon([[x,floor_y,z],position,bottom[(i+1)%len(bottom)]])
    flat_cutouts(doc,data,p,cutouts,y)
    add_mesh(doc,node,name,[metal.emit(doc,data,shell),dark.emit(doc,data,fastener)])


def shaker_base_tabs(doc, data, base, aluminum, shadow):
    """The two perpendicular silver tabs of photo 14 sit inside the base seating plane."""
    p, origin, y = horizontal_data(doc,data,base,False)
    cuts, shoulders, gap, tabs = [], Faces(), Faces(), Faces()
    for cx,cz,w,h,px,pz in ((94,-15,13,25,94,-23.5), (115,-27,22,12.5,107.7,-27)):
        x,z = cx/1000-origin[0],cz/1000-origin[2]
        def contour(inset, depth):
            rim=rounded_pocket(x,z,(w-2*inset)/1000,(h-2*inset)/1000,(3.8-inset)/1000)
            return level_ring(rim,y+depth/1000,False)
        outer=contour(0,0)
        cuts.append([(u,v) for u,_,v in outer])
        wall,foot,crown=contour(.4,.95),contour(1.0,.95),contour(1.2,.25)
        band(shoulders,outer,wall)
        band(gap,wall,foot)
        band(tabs,foot,crown)
        tabs.polygon(crown)
        # A small domed pivot head, kept clear of the frame when fully seated.
        px,pz=px/1000-origin[0],pz/1000-origin[2]
        rim=level_ring(circ(px,pz,.0013),y+.00024,False)
        cap=level_ring(circ(px,pz,.00099),y+.00006,False)
        band(shoulders,rim,cap)
        shoulders.polygon(cap)
    flat_cutouts(doc,data,p,cuts,y)
    satin=material(doc,"R125_SHAKER_UNDERSIDE_TABS",(.42,.46,.46),.79,.37)
    add_mesh(doc,base,"R125_SHAKER_UNDERSIDE_TABS",
             [shoulders.emit(doc,data,aluminum),gap.emit(doc,data,shadow),tabs.emit(doc,data,satin)])


def display(doc, data, named):
    window = named["TEMPERATURE_LCD_WINDOW_MESH"]
    # Scale about the CAD window centre, with unchanged display datum and LED.
    window["scale"] = [.76, 1, 1.13]
    group = named["TEMPERATURE_DISPLAY"]
    lens = material(doc,"R125_THERMAL_LCD_FILTER",(.079,.081,.062),0,.31)
    dead = material(doc,"R125_THERMAL_LCD_UNPOWERED_SEGMENTS",(.164,.166,.126),0,.43)
    dash = material(doc,"R125_THERMAL_LCD_DASH",(.164,.166,.126),0,.43,
                    emissiveFactor=[.83,.89,.75],extras={"flexTemperatureDashes": True})
    glass, ghost = Faces(), Faces()
    # The two commercial seven-segment packages have a narrow, dark divider.
    for center_z in (-5.0,5.0):
        def front(poly,height):
            return [[(2.2+y)/1000,height/1000,(center_z-x)/1000] for x,y in reversed(poly)]
        glass.polygon(front(rect(0,0,9.5,12.5,.25),.515))
        for y in (-4.24,4.24):
            ghost.polygon(front([(-2.85,y),(-2.2,y-.55),(2.2,y-.55),(2.85,y),(2.2,y+.55),(-2.2,y+.55)],.548))
        for dx in (-2.82,2.82):
            for cy in (-2.15,2.15):
                # Small cumulative slant of the digit follows the package seen in photo 17.
                corners=[(0,-1.93),(.52,-1.36),(.52,1.37),(0,1.94),(-.52,1.37),(-.52,-1.36)]
                ghost.polygon(front([(dx+x-(cy+y)*.065,cy+y) for x,y in corners],.548))
    add_mesh(doc,group,"R125_TEMPERATURE_DIGIT_PACKAGES",[glass.emit(doc,data,lens),ghost.emit(doc,data,dead)])
    for index,center_z in enumerate((5,-5),1):
        node=named[f"LCD_DASH_{index:02}_MESH"]
        # Give the original central bars the same bevel and neutral body as the surrounding segments.
        shape=Faces()
        shape.polygon([[x/1000,0,z/1000] for x,z in
                       [(-.55,-2.20),(-.55,2.20),(0,2.85),(.55,2.20),(.55,-2.20),(0,-2.85)]])
        doc["meshes"][node["mesh"]]["primitives"]=[shape.emit(doc,data,dash)]
        node["translation"]=[.0022,.000552,center_z/1000]
    return group


def module(doc, data, heater):
    named = {n.get("name"):n for n in doc["nodes"]}
    caddy=named["CADDY" if heater else "TEMPERATURE_CADDY"]
    body=named["MODULE_BODY" if heater else "TEMPERATURE_MODULE_BODY"]
    tray=named["CADDY_LOWER_TRAY_MESH" if heater else "CADDY_BASE_TRAY_MESH"]
    base=named["BASE_FOOT_MESH" if heater else "BARE_MODULE_FOOTPRINT_MESH"]
    core=named["CHASSIS_CORE_MESH" if heater else "CHASSIS_INNER_MESH"]
    paddle=named["CADDY_SWITCH_LEVER_MESH" if heater else "CADDY_SWITCH_PADDLE_MESH"]
    ink=printed_ink(doc,data)
    aluminum=material(doc,"R125_THERMAL_BASE_ALUMINUM",(.54,.55,.54),.83,.47)
    fastener=material(doc,"R125_THERMAL_RECESS",(.017,.019,.018),.45,.52)
    resin=material(doc,"R125_CADDY_SWITCH_POLYMER",(.018,.019,.02),.02,.52)
    for p in node_parts(doc,paddle):
        p["material"]=resin
    paddle_top=horizontal_data(doc,data,paddle,True)[2]*1000
    power=sheet(doc,data,ink,artwork.POWER,(-2.2,paddle_top+.03,0),(0,0,6.1),(-6.1,0,0),(0,1,0))
    add_mesh(doc,paddle,"R125_CADDY_POWER_SYMBOL",[power])

    for p in node_parts(doc,base):
        p["material"]=aluminum
    core_bottom=flat_sides(doc,data,core,aluminum)
    _,origin,base_y=horizontal_data(doc,data,base,False)
    base_bottom=(base_y+origin[1])*1000
    _,origin,tray_y=horizontal_data(doc,data,tray,True)
    tray_top=(tray_y+origin[1])*1000
    tray_caption=sheet(doc,data,ink,artwork.SHAKER_CADDY if heater else artwork.TEMP_CADDY,
                       (62,tray_top+.035,-43),(62,0,0),(0,0,20.1),(0,1,0))
    add_mesh(doc,caddy,"R125_CADDY_TRAY_DESIGNATION",[tray_caption])
    if heater:
        # Use only the photographed model and electrical rating. Serial and marks are unit-specific.
        marks=[sheet(doc,data,ink,artwork.FLEX_BADGE,(43,base_bottom-.025,-13.2),(74,0,0),(0,0,-20),(0,-1,0)),
               sheet(doc,data,ink,artwork.IDENTITY,(66,base_bottom-.025,-64),(104,0,0),(0,0,-32),(0,-1,0))]
        screw_seats(doc,data,base,[(8,-79),(122,-79),(122,-7),(10,-43),(107,-43)],2.75,False,aluminum,fastener,None,"R125_BASE_RECESSES")
        shaker_base_tabs(doc,data,base,aluminum,fastener)
    else:
        marks=[sheet(doc,data,ink,artwork.FLEX_BADGE,(-52.2,core_bottom-.025,-43),(0,0,68),(18,0,0),(0,-1,0)),
               sheet(doc,data,ink,artwork.HEAT,(-17.1,4.665,-43),(0,0,-21),(17.1,0,0),(0,1,0))]
        display(doc,data,named)
        panel=named["UPPER_CONTROL_DECK_MESH"]
        black_oxide=material(doc,"R125_THERMAL_PANEL_FASTENER",(.045,.048,.046),.73,.38)
        screw_seats(doc,data,panel,[(-5.8,-4.6),(-5.8,-81.4)],2.55,True,black_oxide,fastener,"hex","R125_CONTROL_PANEL_SCREWS")
        screw_seats(doc,data,base,[(122.7,-16),(122.7,-70)],2.7,False,aluminum,fastener,None,"R125_BASE_RECESSES")
        pressed_tray(doc,data,tray)
        frame=named["CADDY_DECK_FRAME_MESH"]
        steel=material(doc,"R125_CADDY_FASTENER_STEEL",(.34,.36,.35),.86,.38)
        screw_seats(doc,data,frame,[(-74.4,-32),(-74.4,-54)],2.45,True,steel,fastener,
                    "cross","R125_CADDY_FRAME_SCREWS")
        corners=[(x,z) for x in (-74.4,136.45) for z in (-89,2.9)]
        screw_seats(doc,data,tray,corners,2.45,False,steel,fastener,"cross","R125_CADDY_TRAY_SCREWS")
    add_mesh(doc,body,"R125_MODULE_PRINTS",marks)


def apply(doc, binary, asset_id):
    if asset_id not in TARGETS or doc["asset"].get("extras",{}).get(MARK):
        return doc, binary
    if asset_id in BORES:
        # In the temperature blocks primitive 0 is the face, 1 the perimeter and 2 the internal bores.
        # Only the last has the turned/cut finish. Preserve UVs, model-space AO and calibration datums.
        name,index=BORES[asset_id]
        node=next(n for n in doc["nodes"] if n.get("name")==name)
        prim=node_parts(doc,node)[index]
        mat=deepcopy(doc["materials"][prim["material"]])
        mat["name"]="R125_THERMAL_MACHINED_BORE"
        mat["pbrMetallicRoughness"]["roughnessFactor"]=.39
        doc["materials"].append(mat)
        prim["material"]=len(doc["materials"])-1
        binary=binary[:doc["buffers"][0]["byteLength"]]
    else:
        data=bytearray(binary[:doc["buffers"][0]["byteLength"]])
        module(doc,data,asset_id in SHAKER)
        doc["buffers"][0]["byteLength"]=len(data)
        binary=bytes(data)
    doc["asset"].setdefault("extras",{})[MARK]=True
    return doc,binary


def prepare(stage):
    """The existing demonstrator exposes power/thermal state but no numeric sensor reading."""
    path = Path(stage)/"ui/visual-lights.js"
    script = path.read_text()
    if "flexTemperatureDashes" in script:
        return
    for before,after in (
        ("const channels = new Map();", "const channels = new Map(), lcdDashes = new Set();"),
        ("const lamp = material.userData.flexVisualLamp;", """if (material.userData.flexTemperatureDashes) lcdDashes.add(material);
      const lamp = material.userData.flexVisualLamp;"""),
        ("{kind,channels} : null", "{kind,channels,lcdDashes} : null"),
        ("for(const [channel,materials] of e.channels) {", """for (const bars of e.lcdDashes) {
        bars.emissiveIntensity = e.values.status?.state === 'off' ? 0 : .75;
      }
      for(const [channel,materials] of e.channels) {"""),
    ):
        if script.count(before)!=1:
            raise ValueError(f"Unexpected staged light-state code near {before}")
        script=script.replace(before,after)
    path.write_text(script)
