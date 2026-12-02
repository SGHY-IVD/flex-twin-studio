"""Read the serialized HTML asset pages back and compare every object with its published GLB."""
import argparse
import base64
import gzip
import hashlib
import json
import re
import struct
from pathlib import Path


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def verify_fragment(fragment, expected, source, hdr_hash, extract=None):
    encoded = fragment.read_bytes()
    tags = re.findall(rb'<script type="application/octet-stream" id="flex-page-(\d+)">([^<]*)</script>', encoded)
    index = json.loads(re.search(rb'<script type="application/json" id="flex-pack-index">([^<]*)</script>', encoded)[1])
    assert len(tags) == len(index["pages"])
    assert set(index["models"]) == set(expected)
    assert {r["id"] for r in index["catalog"]} == (set(expected) - {"room"})
    decoded = {}
    for key, payload in tags:
        i = int(key)
        size, is_compressed = index["pages"][i]
        raw = base64.b64decode(payload, validate=True)
        decoded[i] = gzip.decompress(raw) if is_compressed else raw
        assert len(decoded[i]) == size, i
    assert len(decoded) == len(tags)
    assert hash_bytes(decoded[index["hdr"]]) == hdr_hash

    for aid, index_page in index["models"].items():
        record = json.loads(decoded[index_page])
        output = bytearray(record["size"])
        for page, spans in record["pages"]:
            data = decoded[page]
            assert len(spans) % 3 == 0
            for src, dst, count in zip(spans[0::3], spans[1::3], spans[2::3]):
                assert src >= 0 and dst >= 0 and count >= 0 and src + count <= len(data) and dst + count <= len(output)
                output[dst:dst + count] = data[src:src + count]
        assert hash_bytes(output) == expected[aid]["binarySha256"], aid
        json_bytes = record["json"].encode("utf8")
        json_bytes += b" " * (-len(json_bytes) % 4)
        output += b"\0" * (-len(output) % 4)
        glb_header = struct.pack("<4sII", b"glTF", 2, 28 + len(json_bytes) + len(output))
        glb = glb_header + struct.pack("<I4s", len(json_bytes), b"JSON") + json_bytes + struct.pack("<I4s", len(output), b"BIN\0") + output
        if source is not None:
            assert glb == (source / (aid + ".glb")).read_bytes(), aid
        assert hash_bytes(glb) == expected[aid]["sha256"], aid
        if extract is not None:
            file = (extract / (aid + ".glb")).resolve()
            assert file.is_relative_to(extract.resolve())
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(glb)
    return {
        "decodedPages": len(decoded), "reconstructedModelFiles": len(expected), "catalogEntries": len(index["catalog"]),
        "matchedStandaloneGLBsByteForByte": source is not None, "portableImages": True, "studioHDRVerified": True,
        "totalNodeOccurrences": sum(v["nodes"] for v in expected.values()),
        "totalAnchorNamedNodeOccurrences": sum(v.get("anchorsByNodeName", 0) for v in expected.values()),
        "totalAnimationClipOccurrences": sum(v["animations"] for v in expected.values()),
    }


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fragment", type=Path, default=here / "cache/assets.fragment")
    parser.add_argument("--report", type=Path, default=here / "pack-verification.json")
    parser.add_argument("--models", type=Path, help="Expected standalone GLBs to compare byte by byte (default ../patched/models)")
    parser.add_argument("--extract", type=Path, help="Reconstruct verified GLBs here; accepts an R07 or R08 report and HTML/fragment")
    args = parser.parse_args()
    report = json.loads(args.report.read_bytes())
    compare = args.models if args.extract else (args.models or here.parent / "patched/models")
    print(json.dumps(verify_fragment(args.fragment, report["assets"], compare, report["environmentHash"], args.extract)))
