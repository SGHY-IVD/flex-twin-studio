"""Build the R09 GLB library and offline workbench on top of the immutable R08 export."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
R08 = BASE / "lab08"
REVISION = "9602641b354c4634766c5544b91238dc9e6afbb2"


def read_json(path):
    return json.loads(path.read_bytes())


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def legacy_pack():
    spec = importlib.util.spec_from_file_location("r08_pack", R08 / "pack/build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_gltf(doc, binary):
    if len(binary) != doc["buffers"][0]["byteLength"] or len(doc["buffers"]) != 1:
        raise ValueError("Invalid GLB buffer length")
    for view in doc["bufferViews"]:
        if view.get("byteOffset",0) + view["byteLength"] > len(binary):
            raise ValueError("Buffer view exceeds embedded buffer")
    if any("uri" in img or "bufferView" not in img for img in doc.get("images", [])):
        raise ValueError("Expected embedded images")
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            mat = doc["materials"][prim["material"]] if "material" in prim else {}
            blocks = [mat, mat.get("pbrMetallicRoughness",{}), *mat.get("extensions",{}).values()]
            for block in blocks:
                for key, value in block.items():
                    if not key.endswith("Texture") or not isinstance(value,dict): continue
                    tex = doc["textures"][value["index"]]
                    if "source" in tex and tex["source"] >= len(doc["images"]): raise ValueError(key)
                    uv = value.get("extensions",{}).get("KHR_texture_transform",{}).get("texCoord",value.get("texCoord",0))
                    if "TEXCOORD_"+str(uv) not in prim["attributes"]: raise ValueError(f"Missing UV{uv} for {mat['name']}")


def triangles(doc):
    return sum(doc["accessors"][p.get("indices",p["attributes"]["POSITION"])]["count"]//3
               for m in doc["meshes"] for p in m["primitives"] if p.get("mode",4)==4)


def build_models(out, layers):
    pack = legacy_pack()
    entries = []
    manifest = read_json(BASE/"assets-r08.json")["assets"]
    for entry in manifest:
        aid = entry["id"]
        source = BASE/entry["model"]
        old_hash = sha(source.read_bytes())
        if old_hash != entry["sha256"]: raise ValueError(f"R08 source hash mismatch: {aid}")
        doc, binary = pack.read_glb(source)
        original_structure = pack.capture_structure(doc, binary)
        node_extras = pack.node_metadata(doc)
        before_tri = triangles(doc)
        changes = []
        for key, patch in layers:
            before = sha(pack.compact(doc).encode()) + sha(binary)
            doc, binary = patch(doc, binary, aid)
            if sha(pack.compact(doc).encode()) + sha(binary) != before: changes.append(key)
        if pack.capture_structure(doc, binary) != original_structure:
            raise ValueError(f"Changed node, transform, animation or skin in {aid}")
        if any(any(n.get("extras",{}).get(k)!=v for k,v in old.items())
               for n,old in zip(doc["nodes"],node_extras,strict=True)):
            raise ValueError(f"Lost semantic node metadata in {aid}")
        validate_gltf(doc, binary)
        dest = out/entry["model"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        new_bytes = pack.encode_glb(pack.compact(doc),binary) if changes else source.read_bytes()
        new_sha = sha(new_bytes)
        temp = dest.with_suffix(".glb.tmp")
        temp.write_bytes(new_bytes)
        temp.replace(dest)
        entries.append({"id":aid,"title":entry["title"],"family":entry["family"],"role":entry["role"],
                        "model":entry["model"],"r08Sha256":old_hash,"sha256":new_sha,
                        "changed":new_sha!=old_hash,"layers":changes,"nodes":len(doc["nodes"]),
                        "animationClips":entry["animationClips"],"trianglesR08":before_tri,"triangles":triangles(doc),
                        "images":len(doc.get("images",[])),"bytes":len(new_bytes)})
    actual = {p.relative_to(out).as_posix() for p in (out/"models").rglob("*.glb")}
    if actual != {e["model"] for e in entries}: raise ValueError("Unexpected models in output")
    index = {"revision":"R09","r08BaseCommit":REVISION,"count":len(entries),
             "changed":sum(e["changed"] for e in entries),"assets":entries}
    write_json(out/"assets-r09.json",index)
    return index


def stage_renderer(out, overlays):
    stage = out/"stage"/"lab08"
    for folder in ["ui","lighting","assembly","qa","review","pack"]:
        dest=stage/folder
        dest.mkdir(parents=True,exist_ok=True)
        for src in (R08/folder).iterdir():
            if src.is_file(): shutil.copyfile(src,dest/src.name)
    shutil.copytree(R08/"lighting/baked",stage/"lighting/baked",dirs_exist_ok=True)
    for name in ("package.json","package-lock.json"): shutil.copyfile(R08/name,stage/name)
    (stage/"output").mkdir(exist_ok=True)
    for apply in overlays: apply(stage)
    app = stage/"ui/app.js"
    app.write_text(app.read_text().replace("初始装配 · Cycles 产品图","初始装配 · 实时渲染定帧")
                   .replace("初始装配的离线光线追踪渲染","初始装配的实时渲染定帧").replace("'_R08.glb'","'_R09.glb'")
                   .replace("flex-lab-r08-workspace-1","flex-lab-r09-workspace-1").replace(
                   "localStorage.getItem('flex-lab-r07-workspace-1')","localStorage.getItem('flex-lab-r08-workspace-1') ?? localStorage.getItem('flex-lab-r07-workspace-1')"))
    page = stage/"ui/index.html"
    page.write_text(page.read_text().replace("R08","R09").replace("初始装配的 Cycles 产品渲染","初始装配的实时渲染定帧").replace("产品渲染","场景定帧"))
    return stage


def run(*args,cwd=None):
    subprocess.run([str(a) for a in args],cwd=cwd,check=True)


def build_page(out, overlays):
    stage = stage_renderer(out,overlays)
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm: raise RuntimeError("Node.js and npm are required")
    # The package lock lives with the isolated renderer. No installs in the main app.
    run(npm,"ci","--no-audit","--no-fund",cwd=stage)
    pack = stage/"pack"
    report = out/"pack-verification.json"
    fragment = stage/"pack/cache/assets.fragment"
    run(sys.executable,pack/"build.py","--published","--base",out/"models",
        "--patched",stage/"patched/models","--fragment",fragment,"--report",report)
    cover = HERE/"review/scene.jpg"
    if not cover.is_file(): raise FileNotFoundError("Missing R09 review/scene.jpg")
    run(sys.executable,stage/"ui/build.py","--pack",fragment,"--photo",cover)
    page = out/"Flex_Lab_R09.html"
    shutil.copyfile(stage/"output/Flex_Lab_R08.html",page)
    run(sys.executable,pack/"verify.py","--fragment",page,"--report",report,"--models",out/"models")
    return page


def archives(out):
    index=read_json(out/"assets-r09.json")
    with ZipFile(out/"Flex_Lab_R09_Assets.zip","w",ZIP_DEFLATED,compresslevel=6) as z:
        z.write(out/"assets-r09.json","assets-r09.json")
        z.write(out/"catalog.json","catalog.json")
        z.write(HERE/"README.md","README.md")
        for e in index["assets"]:
            f=out/e["model"]
            if sha(f.read_bytes()) != e["sha256"]: raise ValueError(e["id"])
            z.write(f,e["model"])
    with ZipFile(out/"Flex_Lab_R09_Offline.zip","w",ZIP_DEFLATED,compresslevel=6) as z:
        z.write(out/"Flex_Lab_R09.html","Flex_Lab_R09.html")
        z.write(R08/"ui/THIRD_PARTY_LICENSES.txt","THIRD_PARTY_LICENSES.txt")


def main():
    from finishes.surface import apply as baseline
    from tipracks.surface import apply as racks
    from modules.surface import apply as modules
    from chamber.surface import apply as chamber
    from immersive.prepare import prepare as immerse
    from chamber.prepare import prepare as tune_chamber
    from shadows.surface import apply as clean_baked_shadows
    from shadows.prepare import prepare as tune_shadows
    from reference.prepare import prepare as tune_studio
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,default=HERE/"out")
    ap.add_argument("--models-only",action="store_true")
    ap.add_argument("--archives",action="store_true")
    args=ap.parse_args()
    out=args.out.resolve()
    if out==BASE or out==R08 or (out/"models").resolve()==(BASE/"models").resolve():
        raise ValueError("Use a separate R09 output directory")
    out.mkdir(parents=True,exist_ok=True)
    index=build_models(out,[("surface",baseline),("tips",racks),("modules",modules),("chamber",chamber),("shadow-receivers",clean_baked_shadows)])
    print(f"{index['changed']} of {index['count']} GLBs revised",flush=True)
    run(sys.executable, HERE/'catalog/build.py', '--models', out/'models', '--output', out/'catalog.json')
    if args.models_only: return
    build_page(out,[immerse,tune_chamber,tune_shadows,tune_studio])
    if args.archives: archives(out)


if __name__=="__main__":
    main()
