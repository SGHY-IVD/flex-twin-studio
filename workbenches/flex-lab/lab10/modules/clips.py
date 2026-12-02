"""Small glTF animation writer. All authored transforms use native local meters and XYZW quaternions."""
import math
import struct


def node_index(doc, name):
    hits = [i for i,n in enumerate(doc["nodes"]) if n.get("name")==name]
    if len(hits)!=1:
        raise ValueError(f"Animation requires one {name} in this asset; found {len(hits)}")
    return hits[0]


def accessor(doc, buf, rows, kind):
    size={"SCALAR":1,"VEC3":3,"VEC4":4}[kind]
    if any(len(r)!=size or not all(math.isfinite(v) for v in r) for r in rows):
        raise ValueError("Animation keyframes must contain finite float vectors")
    packed=b"".join(struct.pack("<"+"f"*size,*row) for row in rows)
    buf.extend(bytes(-len(buf)%4))
    view={"buffer":0,"byteOffset":len(buf),"byteLength":len(packed)}
    buf.extend(packed)
    views=doc.setdefault("bufferViews",[])
    views.append(view)
    acc={"bufferView":len(views)-1,"componentType":5126,"count":len(rows),"type":kind}
    if kind=="SCALAR":
        acc["min"]=[rows[0][0]]; acc["max"]=[rows[-1][0]]
    accessors=doc.setdefault("accessors",[])
    accessors.append(acc)
    return len(accessors)-1


def append_clip(doc, binary, name, tracks):
    """Create a LINEAR clip from (unique node name, path, times, key values)."""
    animations=doc.setdefault("animations",[])
    if any(a.get("name")==name for a in animations):
        return binary
    buf=bytearray(binary)
    clip={"name":name,"channels":[],"samplers":[]}
    inputs={}
    destinations=set()
    for node,path,times,values in tracks:
        index=node_index(doc,node)
        if "matrix" in doc["nodes"][index]:
            raise ValueError(f"{node} has a matrix; animated targets require TRS")
        ticks=tuple(times)
        if (len(ticks)<2 or ticks[0]<0 or any(x>=y for x,y in zip(ticks,ticks[1:]))
                or len(ticks)!=len(values)):
            raise ValueError(f"Invalid timing for {name}/{node}")
        if (node,path) in destinations or path not in ("translation","rotation","scale"):
            raise ValueError(f"Invalid or duplicate transform {node}/{path}")
        destinations.add((node,path))
        if path=="rotation" and any(abs(sum(x*x for x in v)-1)>1e-4 for v in values):
            raise ValueError(f"Unnormalized quaternion for {node}")
        if ticks not in inputs:
            inputs[ticks]=accessor(doc,buf,[(x,) for x in ticks],"SCALAR")
        out=accessor(doc,buf,values,"VEC4" if path=="rotation" else "VEC3")
        clip["channels"].append({"sampler":len(clip["samplers"]),"target":{"node":index,"path":path}})
        clip["samplers"].append({"input":inputs[ticks],"output":out,"interpolation":"LINEAR"})
    if not clip["channels"]:
        raise ValueError(f"Clip {name} has no channels")
    animations.append(clip)
    doc["buffers"][0]["byteLength"]=len(buf)
    return bytes(buf)


def read_track(doc,binary,index):
    """Read ordinary floating point scalar, translation and quaternion accessors."""
    acc=doc["accessors"][index]
    if acc["componentType"]!=5126 or "sparse" in acc:
        raise ValueError("Cannot reverse a sparse or non-floating motion track")
    size={"SCALAR":1,"VEC3":3,"VEC4":4}[acc["type"]]
    view=doc["bufferViews"][acc["bufferView"]]
    if view["buffer"]!=0:
        raise ValueError("Expected an embedded single-buffer track")
    offset=view.get("byteOffset",0)+acc.get("byteOffset",0)
    stride=view.get("byteStride",size*4)
    return [struct.unpack_from("<"+"f"*size,binary,offset+i*stride) for i in range(acc["count"])]


def reverse_clip(doc,binary,source_name,new_name):
    """Mirror a complete existing linear clip, retaining relative channel delays."""
    if any(a.get("name")==new_name for a in doc.get("animations",[])):
        return binary
    source=next(a for a in doc["animations"] if a.get("name")==source_name)
    tracks=[]
    duration=max(read_track(doc,binary,s["input"])[-1][0] for s in source["samplers"])
    for ch in source["channels"]:
        s=source["samplers"][ch["sampler"]]
        if s.get("interpolation","LINEAR")!="LINEAR":
            raise ValueError(f"{source_name} requires specialized interpolation reversal")
        original=read_track(doc,binary,s["input"])
        times=[duration-t[0] for t in reversed(original)]
        values=list(reversed(read_track(doc,binary,s["output"])))
        target=ch["target"]
        tracks.append((doc["nodes"][target["node"]]["name"],target["path"],times,values))
    return append_clip(doc,binary,new_name,tracks)


def action(key,label,kind,clip,targets,*,requires=None,sets=None,hold=False):
    return {"id":key,"label":label,"kind":kind,"clip":clip,"playback":"once",
            "holdLast":hold,"requires":requires or {},"sets":sets or {},"targets":list(targets)}


def set_motion(doc,initial,actions,mechanisms):
    clips={a["name"]:a for a in doc.get("animations",[]) if "name" in a}
    if len({a["id"] for a in actions})!=len(actions):
        raise ValueError("Duplicate action ID")
    for item in actions:
        drivers = bool(item.get("clip")), bool(item.get("transfer")), item.get("stateOnly") is True
        if sum(drivers)!=1 or (drivers[0] and item["clip"] not in clips):
            raise ValueError(f"Invalid action driver for {item['id']}")
        if not (set(item["requires"])|set(item["sets"])) <= set(initial):
            raise ValueError(f"Undefined state variable in {item['id']}")
        for name in item.get("targets",[]):
            node_index(doc,name)
    metadata={"schemaVersion":1,"initialState":initial,"actions":actions,"mechanisms":mechanisms}
    doc["scenes"][doc.get("scene",0)].setdefault("extras",{})["fdt_module_motion"]=metadata
