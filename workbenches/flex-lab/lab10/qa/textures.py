"""Decode each unique embedded texture and verify its declared MIME in audited GLBs."""

import argparse
import base64
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import struct
from urllib.parse import unquote_to_bytes

from PIL import Image


def embedded_images(raw):
    (length,) = struct.unpack_from("<I", raw, 12)
    doc = json.loads(raw[20 : 20 + length])
    bin_start = 20 + length + 8
    for i, image in enumerate(doc.get("images", [])):
        if "uri" in image:
            header, sep, body = image["uri"].partition(",")
            if not header.startswith("data:") or not sep:
                raise ValueError("External image URI")
            mime = header[5:].split(";")[0]
            data = unquote_to_bytes(body)
            if "base64" in header.split(";")[1:]:
                data = base64.b64decode(data, validate=True)
        else:
            view = doc["bufferViews"][image["bufferView"]]
            if view["buffer"] != 0:
                raise ValueError("Image storage outside GLB binary chunk")
            start = bin_start + view.get("byteOffset", 0)
            data = raw[start : start + view["byteLength"]]
            if len(data) != view["byteLength"]:
                raise ValueError("Incomplete image buffer view")
            mime = image["mimeType"]
        yield i, mime, data


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("models", type=Path)
    ap.add_argument("audit", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    models = args.models.resolve()
    items = json.loads(args.audit.read_text())["assets"]
    cache, errors = {}, []
    formats = Counter()
    references = 0
    for item in items:
        try:
            source = (models / (item["asset"] + ".glb")).resolve()
            if not source.is_relative_to(models):
                raise ValueError("Invalid asset path")
            raw = source.read_bytes()
            if hashlib.sha256(raw).hexdigest() != item["sha256"]:
                raise ValueError("GLB digest differs from the motion audit")
            for i, mime, data in embedded_images(raw):
                references += 1
                digest = hashlib.sha256(data).hexdigest()
                if digest not in cache:
                    with Image.open(io.BytesIO(data)) as image:
                        image.load()
                        cache[digest] = {
                            "sha256": digest,
                            "mime": image.get_format_mimetype(),
                            "width": image.width,
                            "height": image.height,
                            "firstAsset": item["asset"],
                            "firstImageIndex": i,
                        }
                if mime != cache[digest]["mime"]:
                    raise ValueError(
                        f"Image {i} declares {mime}, decodes as {cache[digest]['mime']}"
                    )
                formats[mime] += 1
        except (OSError, KeyError, ValueError, struct.error) as exc:
            errors.append({"asset": item["asset"], "error": str(exc)})
    summary = {
        "assets": len(items),
        "embeddedReferences": references,
        "uniqueDecodedImages": len(cache),
        "decodedReferencesByMime": formats,
        "errors": len(errors),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps({"summary": summary, "errors": errors, "images": list(cache.values())}, indent=2)
        + "\n"
    )
    print(json.dumps(summary))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
