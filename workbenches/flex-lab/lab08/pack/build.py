"""Build the portable room/object asset pages and independently verify their reconstruction.

The default inputs are R07 GLBs rehydrated in ../base/models. --base can point to
an equivalent tree. --published repacks prepatched GLBs without applying patches.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import json
import struct
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
sys.path.insert(0, str(PROJECT))
PRIORITY = [
    "room",
    "R03/modules/flex_heater_shaker_module_v1_left",
    "R04/shaker/opentrons_96_deep_well_adapter",
    "R03/windows/flex_stacker_right_lower_window",
    "R03/windows/flex_stacker_window_access_cover",
    "R03/stacker/flex_stacker_gen1",
    "R03/plates/flex_stacker_deck_plate",
]


def compact(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_glb(path):
    raw = path.read_bytes()
    magic, version, total, count, tag = struct.unpack_from("<4sIII4s", raw)
    assert (magic, version, total, tag) == (b"glTF", 2, len(raw), b"JSON"), path
    document = json.loads(raw[20:20 + count])
    size, tag = struct.unpack_from("<I4s", raw, 20 + count)
    binary = raw[28 + count:]
    assert tag == b"BIN\0" and size == len(binary), path
    assert len(document["buffers"]) == 1 and "uri" not in document["buffers"][0], path
    return document, binary[:document["buffers"][0]["byteLength"]]


def encode_glb(json_text, binary):
    metadata = json_text.encode("utf8")
    metadata += b" " * (-len(metadata) % 4)
    binary = bytes(binary) + b"\0" * (-len(binary) % 4)
    header = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(metadata) + len(binary), len(metadata), b"JSON")
    return header + metadata + struct.pack("<I4s", len(binary), b"BIN\0") + binary


def spans(doc, binary):
    intervals = sorted((v.get("byteOffset", 0), v.get("byteOffset", 0) + v["byteLength"]) for v in doc["bufferViews"])
    last = 0
    for left, right in intervals:
        assert 0 <= left <= right <= len(binary)
        if left > last and any(binary[last:left]):
            yield last, binary[last:left]
        if right > max(last, left):
            start = max(left, last)
            yield start, binary[start:right]
        last = max(last, right)
    if any(binary[last:]):
        yield last, binary[last:]


def capture_structure(doc, binary):
    """Hash names, transforms, tree, original metadata, animation keyframes and skins."""
    branches = []
    for n in doc.get("nodes", []):
        branches.append({key:n[key] for key in ("name", "matrix", "translation", "rotation", "scale", "children", "skin", "weights") if key in n})
    animation_data = []
    referenced = {s[k] for a in doc.get("animations", []) for s in a["samplers"] for k in ("input", "output")}
    referenced.update(s["inverseBindMatrices"] for s in doc.get("skins", []) if "inverseBindMatrices" in s)
    for accessor_index in sorted(referenced):
        accessor = doc["accessors"][accessor_index]
        buffer_view = doc["bufferViews"][accessor["bufferView"]]
        offset = buffer_view.get("byteOffset", 0)
        animation_data.append([accessor, sha(binary[offset:offset + buffer_view["byteLength"]])])
    return sha(compact([branches, doc.get("scenes", []), doc.get("animations", []), animation_data, doc.get("skins", [])]).encode())


def node_metadata(doc):
    return [dict(n.get("extras", {})) for n in doc.get("nodes", [])]


def compress(page):
    compressed = gzip.compress(page, compresslevel=6, mtime=0)
    use_gzip = len(compressed) < 0.989 * len(page)
    return [len(page), int(use_gzip)], base64.b64encode(compressed if use_gzip else page)


def build(args):
    catalog = json.loads((HERE / "catalog.json").read_bytes())
    families = json.loads((HERE / "families.json").read_bytes())
    assert len(catalog) == len({a["id"] for a in catalog}) == 128
    asset_ids = ["room", *(a["id"] for a in catalog)]
    priority = [x for x in PRIORITY if x in asset_ids]
    order = priority + [x for x in asset_ids if x not in priority]
    source_size = 0
    expected = {}
    usages = defaultdict(set)
    models = {}
    blocks = {}
    if not args.published:
        from geometry.fix import patch as patch_geometry
        from materials.surface import patch as patch_material

    for number, aid in enumerate(order):
        path = args.base / (aid + ".glb")
        doc, original = read_glb(path)
        source_size += path.stat().st_size
        preserved = capture_structure(doc, original)
        metadata = node_metadata(doc)
        if args.published:
            binary = original
        else:
            doc, binary = patch_geometry(doc, original, aid)
            doc, binary = patch_material(doc, binary, aid)
        binary = bytes(binary[:doc["buffers"][0]["byteLength"]])
        assert len(binary) == doc["buffers"][0]["byteLength"] and capture_structure(doc, binary) == preserved, aid
        assert all(all(n.get("extras", {}).get(k) == v for k, v in before.items()) for n, before in zip(doc["nodes"], metadata, strict=True)), aid
        assert all("uri" not in image and "bufferView" in image for image in doc.get("images", [])), aid
        json_text = compact(doc)
        glb = encode_glb(json_text, binary)
        dest = args.patched / (aid + ".glb")
        dest.parent.mkdir(parents=True, exist_ok=True)
        temp = dest.with_suffix(".new")
        temp.write_bytes(glb)
        temp.replace(dest)
        expected[aid] = {
            "sha256": sha(glb), "binarySha256": sha(binary), "structureSha256": preserved,
            "nodes": len(doc.get("nodes", [])), "animations": len(doc.get("animations", [])),
            "anchorsByNodeName": sum("ANCHOR" in n.get("name", "").upper() for n in doc["nodes"]),
            "images": len(doc.get("images", [])),
        }
        refs = []
        for offset, data in spans(doc, binary):
            digest = sha(data)
            usages[digest].add(number)
            blocks.setdefault(digest, data)
            refs.append((digest, offset))
        models[aid] = (json_text, len(binary), refs)
        if number + 1 == len(priority):
            print("Ready: room and initial assembly GLBs at", args.patched, flush=True)

    # Group only identical consumer sets. Loading one model never inflates unrelated binary spans.
    groups = defaultdict(list)
    for digest, consumers in usages.items():
        groups[tuple(sorted(consumers))].append(digest)
    locations = {}
    pages = []
    for tokens in groups.values():
        page = bytearray()
        for token in tokens:
            block = blocks[token]
            if page and len(page) + len(block) > 2 ** 21:
                pages.append(bytes(page)); page.clear()
            locations[token] = (len(pages), len(page), len(block))
            page.extend(block)
        if page:
            pages.append(bytes(page))
    index = {"catalog": catalog, "families": families, "models": {}, "hdr": len(pages)}
    hdr = (HERE / "studio.hdr").read_bytes()
    pages.append(hdr)
    for aid in asset_ids:
        json_text, size, refs = models[aid]
        section = defaultdict(list)
        for token, offset in refs:
            page, src, length = locations[token]
            section[page].extend((src, offset, length))
        index["models"][aid] = len(pages)
        pages.append(compact({"json": json_text, "size": size, "pages": list(section.items())}).encode())
    fragment = args.fragment
    fragment.parent.mkdir(parents=True, exist_ok=True)
    temp = fragment.with_suffix(".tmp")
    with ThreadPoolExecutor(max_workers=4) as pool, temp.open("wb") as f:
        index["pages"] = []
        for i, (descriptor, payload) in enumerate(pool.map(compress, pages)):
            f.write(f'<script type="application/octet-stream" id="flex-page-{i}">'.encode() + payload + b"</script>\n")
            index["pages"].append(descriptor)
        f.write(b'<script type="application/json" id="flex-pack-index">' + compact(index).replace("<","\\u003c").encode() + b"</script>\n")
    from verify import verify_fragment
    verification = verify_fragment(temp, expected, args.patched, sha(hdr))
    temp.replace(fragment)
    report = {
        "catalogCount": len(catalog), "loadedModels": len(expected), "inputGlbBytes": source_size,
        "embeddedPayloadBytes": fragment.stat().st_size, "pages": len(pages),
        "distinctBinarySpans": len(blocks), "environmentHash": sha(hdr),
        "independentValidation": verification, "assets": expected,
    }
    if not args.published:
        files = [PROJECT / "geometry" / name for name in ("fix.py", "fix_plan.json")]
        files += sorted(path for path in (PROJECT / "materials").iterdir() if path.suffix in (".py", ".npz") or path.name == "cavity_bake.json")
        files += sorted(path for path in (PROJECT / "materials" / "maps").rglob("*") if path.is_file())
        report["patchInputSHA256"] = {str(path.relative_to(PROJECT)): sha(path.read_bytes()) for path in files}
    report["fragmentSHA256"] = sha(fragment.read_bytes())
    args.report.parent.mkdir(parents=True,exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    print(compact({k:v for k,v in report.items() if k not in ("assets", "patchInputSHA256")}), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, default=PROJECT / "base/models")
    p.add_argument("--patched", type=Path, default=PROJECT / "patched/models")
    p.add_argument("--fragment", type=Path, default=HERE / "cache/assets.fragment")
    p.add_argument("--report", type=Path, default=HERE / "pack-verification.json")
    p.add_argument("--published", action="store_true", help="Input models already include the complete R08 patches")
    build(p.parse_args())
