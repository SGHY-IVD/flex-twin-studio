"""Build the Flex workbench from tracked sources and stage it below the existing Pages site."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

LAB = Path(__file__).resolve().parents[2]
INDEX = re.compile(
    rb'<script type="application/json" id="flex-pack-index">([^<]+)</script>'
)


def build(work):
    r09, r10, r11, r12 = [work / revision for revision in ("r09", "r10", "r11", "r12")]
    subprocess.run(
        [
            sys.executable,
            LAB / "lab10/build.py",
            "--models-only",
            "--r09",
            r09,
            "--out",
            r10,
        ],
        check=True,
    )
    subprocess.run(
        [
            sys.executable,
            LAB / "lab11/build.py",
            "--models-only",
            "--base",
            r10,
            "--out",
            r11,
        ],
        check=True,
    )
    shutil.copyfile(LAB / "lab08/pack/studio.hdr", r11 / "studio.hdr")
    subprocess.run(
        [
            sys.executable,
            LAB / "lab12/build.py",
            "--stream-only",
            "--base",
            r11,
            "--out",
            r12,
        ],
        check=True,
    )
    return r12


def stage(source, site):
    html = (source / "Flex_Lab_R12_Stream.html").read_bytes()
    registry = json.loads(INDEX.search(html)[1])
    manifest_path = source / "assets-r12.json"
    manifest = json.loads(manifest_path.read_bytes())
    rows = manifest["assets"]
    expected = {r["id"]: r["sha256"] for r in rows}
    if len(expected) != len(rows) or registry["models"] != expected:
        raise ValueError("Stream registry and release manifest disagree")
    if {item["id"] for item in registry["catalog"]} != expected.keys() - {"room"}:
        raise ValueError("Stream catalog and release manifest disagree")
    if registry["external"]["hdr"] != manifest["studioHDRSha256"]:
        raise ValueError("Stream HDR and release manifest disagree")

    site.mkdir(parents=True, exist_ok=True)
    destination = site / "flex-lab"
    with TemporaryDirectory(dir=site.parent) as temporary:
        staged = Path(temporary) / "new"
        staged.mkdir()
        payloads = {"studio.hdr": registry["external"]["hdr"]}
        for row in rows:
            relative = row["model"]
            if relative != f"models/{row['id']}.glb" or ".." in Path(relative).parts:
                raise ValueError(f"Invalid model path {relative}")
            payloads[relative] = row["sha256"]
        for filename, expected_hash in payloads.items():
            src = source / filename
            target = staged / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, target)
            with target.open("rb") as stream:
                actual_hash = hashlib.file_digest(stream, "sha256").hexdigest()
            if actual_hash != expected_hash:
                raise ValueError(f"Hash mismatch for {filename}")
        (staged / "index.html").write_bytes(html)
        shutil.copyfile(manifest_path, staged / manifest_path.name)
        shutil.copyfile(
            LAB / "lab08/ui/THIRD_PARTY_LICENSES.txt",
            staged / "THIRD_PARTY_LICENSES.txt",
        )
        previous = Path(temporary) / "previous"
        if destination.exists():
            if not (destination / "assets-r12.json").is_file():
                raise FileExistsError(f"Different content at {destination}")
            destination.rename(previous)
        try:
            staged.rename(destination)
        except OSError:
            if previous.exists():
                previous.rename(destination)
            raise
    print(
        f"{manifest['release']}: {len(rows)} verified models and studio HDR at {destination}",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--site",
        type=Path,
        required=True,
        help="Output directory containing the existing web demo",
    )
    parser.add_argument(
        "--from-build",
        type=Path,
        help="Stage an already-built lab12 --stream-only output",
    )
    args = parser.parse_args()
    if args.from_build:
        stage(args.from_build, args.site.resolve())
    else:
        with TemporaryDirectory(prefix="flex-pages-") as temporary:
            stage(build(Path(temporary)), args.site.resolve())
