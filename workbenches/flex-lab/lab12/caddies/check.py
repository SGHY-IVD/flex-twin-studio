"""Ray-test both mounted screw drives, supporting bores and power-contact faces."""

import argparse
import json
from pathlib import Path
import numpy as np

from lab10.build import rest_anchors
from lab11.wide.geometry import values
from lab12.identity.check import load
from .surface import ASSETS, CENTRES_MM, LEGACY_HEATER_DRIVE_DEPTH
from .deck_mount import DRIVE_DEPTH


def triangles(doc, binary, node):
    batches = []
    for prim in doc["meshes"][node["mesh"]]["primitives"]:
        p = values(doc, binary, prim["attributes"]["POSITION"])
        indices = values(doc, binary, prim["indices"]).reshape(-1, 3)
        batches.append(p[indices] * 1000.0)
    return np.concatenate(batches)


def top(tris, x, z):
    a, b, c = tris.transpose(1, 0, 2).astype(float)
    u, v = b - a, c - a
    dx, dz = x - a[:, 0], z - a[:, 2]
    det = u[:, 0] * v[:, 2] - u[:, 2] * v[:, 0]
    valid = abs(det) > 1.0e-9
    s = np.divide(dx * v[:, 2] - dz * v[:, 0], det, where=valid, out=np.zeros_like(det))
    t = np.divide(dz * u[:, 0] - dx * u[:, 2], det, where=valid, out=np.zeros_like(det))
    keep = valid & (s >= -1.0e-6) & (t >= -1.0e-6) & (s + t <= 1.000001)
    hits = (a[:, 1] + s * u[:, 1] + t * v[:, 1])[keep]
    return round(float(hits.max()), 3) if len(hits) else None


def compare(src, dst):
    out = {}
    for aid in sorted(ASSETS):
        pre, old_bin = load(src / (aid + ".glb"))
        doc, binary = load(dst / (aid + ".glb"))
        heater = "heater_shaker" in aid
        named = {n.get("name"): n for n in doc["nodes"]}
        frame_name = "CADDY_TOP_FRAME_MESH" if heater else "CADDY_DECK_FRAME_MESH"
        frame = named[frame_name]
        mesh = triangles(doc, binary, frame) + 1000 * np.array(frame["translation"])
        old = next(n for n in pre["nodes"] if n["name"] == frame_name)
        old_mesh = triangles(pre, old_bin, old) + 1000 * np.array(old["translation"])
        hardware = triangles(doc, binary, named["CADDY_DECK_SOCKET_HEADS_R12"])
        axes = []
        for x, z in CENTRES_MM:
            former = top(old_mesh, x + 0.13, z + 0.21)
            assert top(mesh, x + 0.13, z + 0.21) is None, (aid, x, "blocked deck bore")
            floor = top(hardware, x + 0.13, z + 0.21)
            crown = top(hardware, x + 2.3, z + 0.1)
            assert (
                crown is not None
                and floor is not None
                and abs(crown - floor - (LEGACY_HEATER_DRIVE_DEPTH if heater else DRIVE_DEPTH)) < 0.002
            )
            # At 1.38 mm the +X ray is inside the drive, the +Z ray hits the
            # hexagonal mouth. This distinguishes actual flats from a round pit.
            along_vertex, across_flat = top(hardware, x + 1.38, z + 0.001), top(
                hardware, x + 0.001, z + 1.38
            )
            assert across_flat - along_vertex > 0.8
            if heater:
                seat = triangles(doc, binary, named["CADDY_DECK_COUNTERSINKS_R12"])
                assert top(seat, x + 0.13, z + 0.21) is None
                h = top(seat, x + 3.0, z + 0.13)
                assert -1.6 < h < -0.9
            axes.append(
                {
                    "caddyLocalXZmm": [x, z],
                    "oldFrameCenterHitYmm": former,
                    "newFrameCenterHitYmm": None,
                    "hexFloorYmm": floor,
                    "crownYmm": crown,
                    "driveDepthMm": round(crown - floor, 3),
                }
            )
        before_anchors = rest_anchors(pre)
        after_anchors = rest_anchors(doc)
        assert all(
            n == after_anchors[i][0] and np.array_equal(m, after_anchors[i][1])
            for i, (n, m) in before_anchors.items()
        )
        assert doc.get("animations") == pre.get("animations")
        if heater:
            toe = triangles(doc, binary, named["CADDY_SWITCH_CONTACT_FOOT_R12"])
            switch = named["POWER_BUTTON_MESH"]
            button = triangles(doc, binary, switch) + 1000 * np.array(
                switch["translation"]
            )
            gap = round(float(button[:, :, 0].min() - toe[:, :, 0].max()), 3)
            assert 0.10 <= gap <= 0.14
        else:
            toe = named["CADDY_SWITCH_CONTACT_MESH"]
            holder = named["CADDY_POWER_SWITCH"]
            switch = named["POWER_PUSHBUTTON_MESH"]
            offset = (
                holder["matrix"][12] if "matrix" in holder else holder["translation"][0]
            )
            front = triangles(doc, binary, toe)[:, :, 0].max() + 1000 * (
                toe["translation"][0] + offset
            )
            button = (
                triangles(doc, binary, switch)[:, :, 0].min()
                + 1000 * switch["translation"][0]
            )
            gap = round(float(button - front), 3)
            assert 0.06 <= gap <= 0.12
        out[aid] = {
            "deckFasteners": axes,
            "contactClearanceMm": gap,
            "originalAnchors": len(before_anchors),
            "sourceClipsPreserved": True,
        }
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.before, args.after), indent=2))
