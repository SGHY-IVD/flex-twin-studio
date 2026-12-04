"""Rebuild fixtures in isolation and measure the installation interfaces in the published GLBs."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB / "deck_assets/Sources"), str(LAB / "deck_fit")]
import release
from deck_mount import DRIVE_DEPTH, HEAD_TOP, SHANK_END
from interface import AXES
from ordinary import DECK, FILES
from shaker_glb import locate, read, values, worlds
from standard_screw import NAMES
from verify import triangles, verify, y_hits
from verify_official import audit as official
from verify_surface import compare as surface_coverage
from lab12.bare_host.deck_outline import CLEARANCE_MM, opening
sys.path.append(str(LAB / "heater_shaker_indicator"))
from build_caddy import build_one

PRODUCTS = release.HERE / "GLB"
FIT = LAB / "deck_fit"
HS = LAB / "heater_shaker_indicator"


def load(path):
    return json.loads(path.read_text())


def equal(actual, expected, label):
    if actual != expected:
        raise ValueError(f"{label}: current result differs from the recorded baseline")


def run(args):
    result = subprocess.run(list(map(str, args)), capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stdout[-2400:] + result.stderr[-2400:])
    return result.stdout


def aliases():
    for key in release.ASSETS:
        directory = FIT / "GLB" if key in FILES else LAB / "frame_alignment"
        equal(release.digest(directory / (key + ".glb")), release.digest(PRODUCTS / (key + "_LOD0.glb")), key)
    for col, key in enumerate(FILES, 1):
        src, binary = read(PRODUCTS / (key + "_LOD1.glb"))
        app, payload = read(release.REPO / f"assets/models/deck/flex_deck_tile_col_{col}.glb")
        root = src["nodes"][src["scenes"][src["scene"]]["nodes"][0]]
        children = root["children"]
        root["children"] = [len(src["nodes"])]
        src["nodes"].append(dict(name="REGISTERED_TILE_ASSEMBLY", translation=[.004212,0,-.005212], children=children))
        equal((app, payload), (src, binary), f"application column {col} and its placement offset")


def screw_depth(mesh, x, z):
    hits = y_hits(mesh, x + .03, z + .04)
    np.testing.assert_allclose(hits, [SHANK_END, HEAD_TOP - DRIVE_DEPTH], rtol=0, atol=.002)
    cap = mesh[np.abs(mesh[:,:,0] - x).max(axis=1) < 5]
    np.testing.assert_allclose(cap[:,:,1].max(), HEAD_TOP, rtol=0, atol=.002)


def host_interface(path, outline):
    model = read(path)
    doc, buf = model
    shell = triangles(model, {"FLEX_BODY_MESH"})
    matrix = worlds(doc)[locate(doc, "FLEX_BODY_MESH")]
    local = (shell - matrix[:3,3] * 1000) @ np.linalg.inv(matrix[:3,:3]).T
    # Every outline segment must have its vertical return down to the underside.
    y = local[:,:,1]
    wall = local[(abs(y.max(1)+5)<.002) & (abs(y.min(1)+6)<.002)][:,:,[0,2]]
    for start, end in zip(outline, np.roll(outline, -1, axis=0)):
        has_start = (np.linalg.norm(wall-start,axis=2)<.002).any(1)
        has_end = (np.linalg.norm(wall-end,axis=2)<.002).any(1)
        if (has_start & has_end).sum() < 2:
            raise ValueError(f"Missing or misaligned rim wall at {start} to {end}")
    beam = doc["nodes"][locate(doc,"R124_DECK_UNDERFRAME")]
    brushed = 0
    for p in doc["meshes"][beam["mesh"]]["primitives"]:
        xyz = values(doc,buf,p["attributes"]["POSITION"])*1000
        faces = xyz[values(doc,buf,p["indices"]).reshape(-1,3)]
        on_seat = (np.abs(faces[:,:,1]+6.2)<.001).all(1)
        token = doc["materials"][p["material"]].get("extras",{}).get("fdt_material_token")
        if token == "flex.metal.brushed_insert":
            if not on_seat.all():
                raise ValueError("Brushed metal extends off the beam seat")
            brushed += len(faces)
        elif on_seat.any():
            raise ValueError("Unbrushed faces on the beam seat")
    if not brushed:
        raise ValueError("Missing brushed support surface")
    return {"rimSegments":len(outline), "brushedTriangles":brushed, "targetGapMm":CLEARANCE_MM}


def rebuild(tmp):
    native = ["blender","-b","-t","2","--python-exit-code","2"]
    run(native + ["-P",release.HERE/"Sources/native.py","--","export",tmp])
    for key in release.ASSETS:
        for level in (0,1):
            name = f"{key}_LOD{level}.glb"
            release.finalize(tmp/name,key,level)
            equal(release.digest(tmp/name),release.digest(PRODUCTS/name), "Blender rebuild "+name)
    run([sys.executable,LAB/"temperature_gen2/build.py",tmp])
    coverage = {}
    for level in (0,1):
        name = f"Flex_Temperature_GEN2_LOD{level}.glb"
        source = LAB/"temperature_gen2/Inputs"/name
        coverage[name] = surface_coverage(source,FIT/"GLB"/name)
        equal(release.digest(tmp/name),release.digest(FIT/"GLB"/name),"recovered input "+name)
        name = f"Flex_Heater_Shaker_GEN1_LOD{level}.glb"
        ref = LAB/"heater_shaker_master/GLB"/name
        source = tmp/("pre-fit-"+name)
        build_one(ref,tmp/name,parts=True,pre_fit=source)
        coverage[name] = surface_coverage(source,HS/"GLB"/name)
        result = tmp/f"caddy-{level}.json"
        run([sys.executable,HS/"verify_caddy.py",ref,HS/"GLB"/name,"--out",result])
        equal(load(result),load(HS/f"QA/caddy-LOD{level}.json"),name)
    equal(coverage,load(FIT/"QA/surface.json")["models"],"top, underside and U-seat coverage")
    for model in coverage.values():
        for side in model.values():
            if not sum(row["sampleCount"] for row in side) or any(row["missed"] for row in side):
                raise ValueError("Missing plate surface coverage")
    files = {p.name:{"bytes":p.stat().st_size,"sha256":release.digest(p)} for p in (HS/"GLB").glob("*.glb")}
    equal(files,load(HS/"QA/files.json"),"heater-shaker inventory")
    for name, record in files.items():
        equal(release.digest(tmp/name),record["sha256"],"rebuilt "+name)
    t = LAB / "temperature_gen2"
    run(native + [t/"Blender/Temperature_GEN2_Registered.blend","-P",t/"native.py","--","verify",tmp/"temperature-native.json"])
    equal(load(tmp/"temperature-native.json"),load(t/"QA/native.json"),"editable Temperature LOD0")
    native_result = tmp/"native.json"
    run(native + [HS/"Blender/Heater_Shaker_GEN1_Caddy_Master.blend","-P",LAB/"heater_shaker_master/Sources/restore_native.py","--","verify",
                  "--target",HS/"GLB/Flex_Heater_Shaker_GEN1_LOD0.glb","--report",native_result])
    equal(load(native_result),load(HS/"QA/native_verified.json"),"heater-shaker Blender source")
    return sum(row["sampleCount"] for model in coverage.values() for side in model.values() for row in side)


def audit(tmp):
    stage = load(LAB/"stage-assets.json")
    deck = release.audit(PRODUCTS)
    equal(deck,load(release.HERE/"QA/release.json"),"deck release record")
    hashes = {Path(p["path"]).name:p["sha256"] for a in deck["assets"].values() for p in a["products"]}
    equal(hashes,stage["groups"]["deckFixtures"]["approval"]["productSHA256"],"accepted R1 products")
    aliases()
    run(["node",release.REPO/"tools/audit-assets.mjs","--strict","--deck-stage"])
    cases = stage["groups"]["deckFixtures"]["applicationAliases"]
    generated = release.REPO/"assets/generated"
    anchors = tmp/"anchors.json"
    run(["node",release.REPO/"tools/generate-anchor-catalog.mjs","--source-root","assets/models","--out",anchors])
    inspect = json.loads(run(["node",release.REPO/"tools/inspect-assets.mjs","--json"]))
    for current, record in [(load(anchors),"asset-anchor-catalog.generated.json"),(inspect,"asset-inspection.generated.json")]:
        def entries(report):
            return {a["uri"]:a for a in report["assets"] if a["uri"] in cases}
        expected = entries(load(generated/record))
        equal(set(expected),set(cases),record+" coverage")
        equal(entries(current),expected,record)
    refs = official(DECK)
    equal(refs,load(FIT/"QA/official_coordinates.json"),"official coordinate report")
    fit = verify()
    equal(fit,load(FIT/"QA/fit.json"),"installed frame report")
    mount_reference = load(HS/"QA/deck_mount_reference.json")["axesAndMeasurements"]
    for i,key in enumerate(FILES):
        col = i+1
        case = fit["cases"][f"{key}/hostLOD0/D{col}"]
        local = [[round(e["xMm"]-164*i,3),round(e["zMm"],3)] for e in case["endsByIncreasingX"]]
        saved = [[e["xMm"],e["zMm"]] for e in mount_reference[f"Standard tile column {col}"]]
        equal(local,saved,f"column {col} mount reference")
    invariants = load(FIT/"QA/invariants.json")
    equal(refs["blobSHA1"],invariants["sourceOfficialBlob"],"official reference in coordinate summary")
    hosts = json.loads(run([sys.executable,LAB/"bare_host/verify.py"]))
    equal(hosts,load(LAB/"bare_host/QA/validation.json"),"host receiver report")
    run([sys.executable, LAB/"bare_host/verify_refinement.py"])
    outline = np.asarray(opening())
    rim = {}
    for level in (0,1):
        rim[f"LOD{level}"] = host_interface(LAB/f"bare_host/GLB/Flex_Bare_Host_LOD{level}.glb",outline)
        for family in ("Temperature_GEN2","Heater_Shaker_GEN1"):
            model = read(FIT/f"GLB/Flex_{family}_LOD{level}.glb")
            screws = triangles(model,NAMES)
            for x in AXES:
                screw_depth(screws,x,-43)
    samples = rebuild(tmp)
    ends = [e for case in fit["cases"].values() for e in case["endsByIncreasingX"]]
    return dict(caddySurfaceSamples=samples, deckBaseline="R1", deckProducts=len(hashes), deckPlacements=sum(map(len,deck["placements"].values())),
                moduleWorkspaceCases=len(refs["cases"]), officialDeckBlob=refs["blobSHA1"],
                installationCases=len(fit["cases"]), maxMountErrorMm=max(e["axisOffsetMm"] for e in ends),
                maxModuleCornerErrorMm=max(r["maxCornerErrorMm"] for r in refs["cases"]),
                verifiedReceiversPerHostLOD=hosts["verifiedReceiverSitesPerLOD"], hostInterface=rim,
                rebuiltProducts={"deck":8,"temperature":2,"heaterShakerIncludingParts":6},
                temperatureNative=load(LAB/"temperature_gen2/QA/native.json"),
                heaterShakerNative=load(HS/"QA/native_verified.json")["nativeActionChannels"],
                hostAppearance=stage["groups"]["flexHost"]["externalAppearanceStatus"])


if __name__ == "__main__":
    if not __debug__ or __import__("os").environ.get("PYTHONOPTIMIZE"):
        sys.exit("Asset verification requires Python assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report",type=Path,help="Write a measured summary after all checks pass")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        result = audit(Path(directory))
    output = json.dumps(result,indent=2)+"\n"
    if args.report:
        args.report.write_text(output)
    else:
        equal(result,load(LAB/"acceptance/current.json"),"stage summary")
    print(output,end="")
