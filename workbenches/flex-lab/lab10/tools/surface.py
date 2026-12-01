"""Author local, portable instrument actions on the R09 instrument hierarchy."""
from copy import deepcopy
from functools import lru_cache
import json
from pathlib import Path
import struct

from modules.clips import action, append_clip

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
SPECS = json.loads((HERE / "catalog.json").read_text())["instruments"]
INSTANCE_POLICY = "Suppress the preview tips when the host supplies its own tracked tip instances."


def child(doc, parent, **node):
    idx = len(doc["nodes"])
    doc["nodes"].append(node)
    doc["nodes"][parent].setdefault("children", []).append(idx)
    return idx


def descendants(nodes, root):
    stack = [root]
    while stack:
        i = stack.pop()
        yield i
        stack.extend(nodes[i].get("children", []))


def add_blob(doc, buf, payload, target=None):
    buf.extend(bytes(-len(buf) % 4))
    view = {"buffer":0, "byteOffset":len(buf), "byteLength":len(payload)}
    if target is not None:
        view["target"] = target
    views = doc.setdefault("bufferViews", [])
    views.append(view)
    buf.extend(payload)
    return len(views)-1


def decal_accessor(doc, buf, points):
    dims = len(points[0])
    payload = b"".join(struct.pack("<"+"f"*dims, *p) for p in points)
    attr = {"bufferView":add_blob(doc,buf,payload,34962), "componentType":5126,
            "count":len(points), "type":"VEC"+str(dims),
            "min":list(map(min,zip(*points))), "max":list(map(max,zip(*points)))}
    doc["accessors"].append(attr)
    return len(doc["accessors"])-1


def add_label(doc, buf, parent):
    """Fit the cyan/white process ink to the existing flat +Z black face."""
    nodes, textures, images = doc["nodes"], doc.setdefault("textures",[]), doc.setdefault("images",[])
    mat_name = "R10_FLEX_8CH_PRINTED_INK"
    images.append({"name":mat_name,"mimeType":"image/png",
                   "bufferView":add_blob(doc,buf,(HERE/"eight-channel-ink.png").read_bytes())})
    textures.append({"name":mat_name,"source":len(images)-1})
    doc["materials"].append({"name":mat_name, "alphaMode":"MASK", "alphaCutoff":.31,
        "pbrMetallicRoughness":{"baseColorTexture":{"index":len(textures)-1},"metallicFactor":0,"roughnessFactor":.57}})
    # The measured front panel ends at z=78.49998 mm in this mesh's frame.
    x,y,z = -.009217,.117,.07859
    w,h = .028,.0235
    corners=[(x-w/2,y+h/2,z),(x-w/2,y-h/2,z),(x+w/2,y-h/2,z),(x+w/2,y+h/2,z)]
    uvs=[(0,0),(0,1),(1,1),(1,0)]
    order = (0,1,2,0,2,3)
    attrs = {"POSITION":decal_accessor(doc,buf,[corners[i] for i in order]),
             "TEXCOORD_0":decal_accessor(doc,buf,[uvs[i] for i in order]),
             "NORMAL":decal_accessor(doc,buf,[(0.,0.,1.)]*len(order))}
    doc["meshes"].append({"name":mat_name,"primitives":[{"attributes":attrs,"material":len(doc["materials"])-1}]})
    child(doc,parent,name="R10_EIGHT_CHANNEL_FRONT_LEGEND",mesh=len(doc["meshes"])-1,
          extras={"fdt_role":"printed_identification","representativeSku":"Flex 8-Channel 1000 µL"})


    # The upper manufacturer's open ring and drop are already authored on the
    # 96-channel housing. Reuse those outlines on this narrower instrument.
    source = (LAB/"models/R04/pipette/flex_96channel_1000.glb").read_bytes()
    size = struct.unpack_from("<I",source,12)[0]
    donor = json.loads(source[20:20+size])
    payload = source[28+size:]
    vertices = []
    for node in donor["nodes"]:
        if node["name"] not in ("LASER_MARK__OPEN_RING","LASER_MARK__DROPLET"):
            continue
        prim = donor["meshes"][node["mesh"]]["primitives"][0]
        acc = donor["accessors"][prim["attributes"]["POSITION"]]
        view = donor["bufferViews"][acc["bufferView"]]
        start = view.get("byteOffset",0)+acc.get("byteOffset",0)
        stride = view.get("byteStride",12)
        idx = donor["accessors"][prim["indices"]]
        indexes = donor["bufferViews"][idx["bufferView"]]
        fmt = {5123:"H",5125:"I"}[idx["componentType"]]
        seq = struct.unpack_from("<"+fmt*idx["count"],payload,
                                 indexes.get("byteOffset",0)+idx.get("byteOffset",0))
        for i in seq:
            xx,yy,_ = struct.unpack_from("<3f",payload,start+i*stride)
            vertices.append((x+(xx-.0135)*.88,.318+(yy+.03113)*.88,z))
    doc["materials"].append({"name":"R10_GRAPHITE_BRAND_MARK","doubleSided":True,
                             "pbrMetallicRoughness":{"baseColorFactor":[.073,.080,.083,1],
                                                     "roughnessFactor":.53,"metallicFactor":0}})
    attrs = {"POSITION":decal_accessor(doc,buf,vertices),
             "NORMAL":decal_accessor(doc,buf,[(0.,0.,1.)]*len(vertices))}
    doc["meshes"].append({"name":"R10_EIGHT_CHANNEL_BRAND_MARK","primitives":[{"attributes":attrs,
                          "material":len(doc["materials"])-1}]})
    child(doc,parent,name="R10_EIGHT_CHANNEL_BRAND_MARK",mesh=len(doc["meshes"])-1)


@lru_cache(maxsize=2)
def tip_source(volume):
    source = (LAB/"models/R04/tips"/f"flex_tip_{volume}ul.glb").read_bytes()
    size = struct.unpack_from("<I",source,12)[0]
    return json.loads(source[20:20+size]),source[28+size:]


def import_tip(doc, buf, volume):
    """Transfer one canonical hollow-tip mesh, preserving its two UV sets and embedded textures."""
    source, payload = tip_source(volume)
    starts = {k:len(doc.setdefault(k,[])) for k in
              ("bufferViews","accessors","images","samplers","textures","materials")}
    buf.extend(bytes(-len(buf)%4))
    offset = len(buf)
    buf.extend(payload[:source["buffers"][0]["byteLength"]])
    for view in source["bufferViews"]:
        doc["bufferViews"].append({**view,"byteOffset":offset+view.get("byteOffset",0)})
    for acc in source["accessors"]:
        doc["accessors"].append({**acc,"bufferView":starts["bufferViews"]+acc["bufferView"]})
    for im in source.get("images",[]):
        doc["images"].append({**im,"bufferView":starts["bufferViews"]+im["bufferView"]})
    doc["samplers"].extend(deepcopy(source.get("samplers",[])))
    for orig in source.get("textures",[]):
        tex = {**orig,"source":orig["source"]+starts["images"]}
        if "sampler" in tex: tex["sampler"] += starts["samplers"]
        doc["textures"].append(tex)
    for orig in source["materials"]:
        mat = deepcopy(orig)
        pbr = mat["pbrMetallicRoughness"]
        for block in [mat, pbr]:
            for k,v in block.items():
                if k.endswith("Texture") and isinstance(v,dict):
                    v["index"] += starts["textures"]
        # Same PP optics as the independent R09 single-tip asset.
        mat.setdefault("extensions",{})["KHR_materials_transmission"] = {"transmissionFactor":.71}
        pbr["roughnessFactor"] = .72
        mat["name"] = "R10_PREVIEW_" + mat["name"]
        doc["materials"].append(mat)
        for ext in mat["extensions"]:
            if ext not in doc.setdefault("extensionsUsed",[]):
                doc["extensionsUsed"].append(ext)
    mesh = deepcopy(source["meshes"][source["nodes"][0]["mesh"]])
    mesh["name"] = f"R10_SHARED_{volume}UL_TIP"
    for p in mesh["primitives"]:
        p["attributes"] = {k:i+starts["accessors"] for k,i in p["attributes"].items()}
        p["indices"] += starts["accessors"]
        p["material"] += starts["materials"]
    doc["meshes"].append(mesh)
    return len(doc["meshes"])-1


def split_ejector(doc, visual, spec):
    """Separate the welded plastic ejector primitive without altering the shaft or its anchors."""
    nodes = doc["nodes"]
    mesh = deepcopy(doc["meshes"][nodes[visual]["mesh"]])
    pieces = [(i,p) for i,p in enumerate(mesh["primitives"])
              if doc["materials"][p["material"]].get("extras",{}).get("material_key")=="flex_black_polymer"]
    if len(pieces)!=1:
        raise ValueError("Expected one continuous lower ejector sleeve")
    i, prim = pieces[0]
    mesh["primitives"].pop(i)
    doc["meshes"].append(mesh)
    nodes[visual]["mesh"] = len(doc["meshes"])-1
    name = spec["id"] + "_EJECTOR_SLIDE"
    doc["meshes"].append({"name":name,"primitives":[prim]})
    # June's collar ends 6.0/6.1 mm above the bare nozzle. Align its lower face
    # to the confirmed mounted lip with a small neutral clearance.
    rest = (spec["overlapMm"] - (6.1 if spec["channels"]==1 else 6.0) + .12)/1000
    idx = child(doc,visual,name=name,mesh=len(doc["meshes"])-1,translation=[0.,rest,0.],
                extras={"fdt_role":"tip_ejector","previewStrokeMm":spec["visibleEjectorPreviewMm"],
                        "restClearanceMm":.12,"strokeEvidence":"visual estimate"})
    return idx


def yvec(values):
    return [(0.,t,0.) for t in values]


def tip_clip(doc, buf, name, tracks, tips):
    """All nozzle-local tips have identical relative tracks and share their keyframe samplers."""
    binary = append_clip(doc,buf,name,tracks)
    clip = doc["animations"][-1]
    templates = [c for c in clip["channels"] if c["target"]["node"]==tips[0]]
    for c in templates:
        if c["target"]["path"]=="scale":
            clip["samplers"][c["sampler"]]["interpolation"] = "STEP"
    for idx in tips[1:]:
        for c in templates:
            clip["channels"].append({"sampler":c["sampler"],"target":{**c["target"],"node":idx}})
    return binary


def pipette(doc, buf, owner, spec, node_ids):
    nodes = doc["nodes"]
    name, count = spec["id"], spec["channels"]
    anchors = [i for i in node_ids if nodes[i].get("extras",{}).get("fdt_role") in ("bare_nozzle_tip","bare_nozzle_end")]
    if len(anchors)!=count:
        raise ValueError(f"{name} requires {count} nozzle anchors, found {len(anchors)}")
    if count<96:
        visual = next(i for i in node_ids if nodes[i]["name"] in ("PIPETTE_EIGHT_CHANNEL_MESH","PIPETTE_SINGLE_CHANNEL_MESH"))
        ejector = split_ejector(doc,visual,spec)
        if count==8:
            add_label(doc,buf,visual)
    else:
        ejector = next(i for i in node_ids if nodes[i].get("extras",{}).get("fdt_role")=="tip_ejector")
    mesh = import_tip(doc,buf,spec["volumeUl"])
    overlap = spec["overlapMm"]/1000
    tips = []
    for anchor in sorted(anchors,key=lambda i:nodes[i]["name"]):
        socket = nodes[anchor]["name"]
        idx = child(doc,anchor,name=f"{name}_TIP_AT_{socket.removesuffix('_END_ANCHOR')}",
                    mesh=mesh,translation=[0.,overlap,0.],scale=[0.,0.,0.],
                    extras={"fdt_role":"visual_tip_attachment","socket":socket,"volumeUl":spec["volumeUl"]})
        tips.append(idx)
    rep = nodes[tips[0]]["name"]
    tip_names = [nodes[i]["name"] for i in tips]
    ej_name = nodes[ejector]["name"]
    ejector_y = nodes[ejector].get("translation",[0.,0.,0.])[1]
    plunge = spec["pickupCommandDistanceMm"]/1000
    moving = []
    if spec["pickup"]=="pressFit":
        # Counter-translate the tips during approach: they stay in the rack frame
        # until the head reaches seating depth, then they follow the lifted nozzles.
        tracks = [(nodes[owner]["name"],"translation",[0,.14,.63,.82,1.36],
                   yvec([0,0,-plunge,-plunge,0]))]
        moving.append(nodes[owner]["name"])
        tip_start = overlap-plunge
    else:
        # Full-array pickup begins at the adapter pins. Preview tips rise to the
        # fixed head as the adapter would be pulled up by the cam.
        tracks = []
        tip_start = overlap-.010
    off,on = (0.,0.,0.),(1.,1.,1.)
    tracks.extend([(rep,"scale",[0,.11,1.36],[off,on,on]),
                   (rep,"translation",[0,.14,.63,1.36],yvec([tip_start,tip_start,overlap,overlap]))])
    pickup = name+".pick_up_tips"
    binary = tip_clip(doc,buf,pickup,tracks,tips)
    stroke = spec["visibleEjectorPreviewMm"]/1000
    drop = name+".drop_tips"
    times = [0,.16,.44,.62,1.02]
    tracks = [(ej_name,"translation",times,yvec([ejector_y,ejector_y,ejector_y-stroke,ejector_y-stroke,ejector_y])),
              (rep,"translation",[0,.16,.44,.75,.77,1.02],yvec([overlap,overlap,overlap-stroke,overlap-.032,overlap,overlap])),
              (rep,"scale",[0,.75,1.02],[on,off,off])]
    binary = tip_clip(doc,binary,drop,tracks,tips)
    actions = [action("pick_up_tips","拾取吸头","powered",pickup,moving+tip_names,
                       requires={"tips":"absent"},sets={"tips":"attached"},hold=True),
               action("drop_tips","退出吸头","powered",drop,[ej_name]+tip_names,
                       requires={"tips":"attached"},sets={"tips":"absent"},hold=True)]
    mechanisms = [{"id":"tip-attachment","kind":"visual-attachment","holders":[nodes[i]["name"] for i in anchors],
                   "instances":tip_names,"mesh":doc["meshes"][mesh]["name"],"overlapMm":spec["overlapMm"],
                   "hostPolicy":INSTANCE_POLICY,"initiallyVisible":False},
                  {"id":"tip-pickup","kind":spec["pickup"],"nozzleMap":spec["nozzleMap"],
                   "sourceDistanceMm":spec["pickupCommandDistanceMm"],
                   "distanceMeaning":"head press travel" if count<96 else "cam motor command",
                   "stage":"press into rack" if count<96 else "already aligned to adapter pins; show rack tips rising to head"},
                  {"id":"tip-ejector","kind":spec["drop"],"carrier":ej_name,
                   "visualStrokeMm":stroke*1000,"strokeEvidence":"illustrative local sleeve/plate displacement"}]
    return binary, {"schemaVersion":1,"initialState":{"tips":"absent"},"actions":actions,"mechanisms":mechanisms}


def gripper(doc, binary, spec, node_ids):
    nodes = doc["nodes"]
    names = {nodes[i].get("name"):i for i in node_ids}
    near,far = "JAW_POS_Y","JAW_NEG_Y"
    for k in (near,far):
        if k not in names: raise ValueError("Missing original jaw carrier "+k)
    p1,p2 = [nodes[names[k+"_CONTACT_ANCHOR"]]["translation"][2] for k in (near,far)]
    rest = abs(p1-p2)
    travel = (spec["openGapMm"]/1000-rest)/2
    zero = (0.,0.,0.)
    targets = [near,far]
    actions = []
    for opening in (True,False):
        key = "open_jaws" if opening else "close_jaws"
        clip = spec["id"]+"."+key
        tracks = []
        for node,sign in ((near,-1),(far,1)):
            poses = [zero,(0.,0.,sign*travel)]
            if not opening: poses.reverse()
            tracks.append((node,"translation",[0,.68],poses))
        binary = append_clip(doc,binary,clip,tracks)
        before,after = ("closed","open") if opening else ("open","closed")
        actions.append(action(key,"打开夹爪" if opening else "合拢夹爪","powered",clip,targets,
                              requires={"jaws":before},sets={"jaws":after},hold=True))
    mechanism = {"id":"parallel-jaws","kind":"rack-and-pinion","carriers":targets,
                 "axisGlTF":"+/-Z","authoredClosedGapMm":round(rest*1000,3),"openGapMm":spec["openGapMm"],
                 "perJawTravelMm":round(travel*1000,3),"configuredRangeMm":spec["configuredJawGapMm"]}
    return binary,{"schemaVersion":1,"initialState":{"jaws":"closed"},"actions":actions,"mechanisms":[mechanism]}


def apply(doc, binary, asset_id):
    nodes = doc.get("nodes",[])
    instruments = [(i,SPECS[k]) for i,n in enumerate(nodes)
                   if (k:=n.get("extras",{}).get("fdt_visual_model_key")) in SPECS]
    if not instruments:
        return doc,binary
    independent = asset_id not in {"room","R05/device/flex"}
    for owner,spec in instruments:
        dest = doc["scenes"][doc.get("scene",0)] if independent else nodes[owner]
        if "fdt_module_motion" in dest.get("extras",{}):
            continue
        ids = list(descendants(nodes,owner))
        if spec.get("kind")=="gripper":
            binary,metadata = gripper(doc,binary,spec,ids)
        else:
            binary,metadata = pipette(doc,bytearray(binary),owner,spec,ids)
        dest.setdefault("extras",{})["fdt_module_motion"] = metadata
    return doc,bytes(binary)
