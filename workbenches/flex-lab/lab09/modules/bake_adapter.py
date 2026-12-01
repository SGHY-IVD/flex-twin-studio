"""Rebake the local ambient occlusion of R08's actual heater-shaker adapter geometry.

Run with Python, Pillow and NumPy. Runtime packaging uses the baked PNGs and the
Python standard library only. No photo or environment light is baked into a map.
"""
import json
import math
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
MODELS = HERE.parents[1] / "models" / "R04/shaker"
ADAPTERS = ("opentrons_96_deep_well_adapter", "opentrons_96_pcr_adapter", "opentrons_96_flat_bottom_adapter")
WIDTH = 336
HEIGHT = 232
GUARD = 4


def accessor(doc, buf, index):
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    dims = {"SCALAR": 1, "VEC3": 3}[a["type"]]
    dtype = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]
    return np.frombuffer(buf, dtype, a["count"] * dims,
                         v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, dims)


def bake(stem):
    raw = (MODELS / (stem + ".glb")).read_bytes()
    n = struct.unpack_from("<I", raw, 12)[0]
    d, b = json.loads(raw[20:20+n]), raw[n+28:]
    faces = []
    for node in d["nodes"]:
        if "mesh" not in node:
            continue
        # All source meshes for these three individual adapters use model-space positions.
        assert all(key not in node for key in ("translation", "rotation", "scale", "matrix"))
        for p in d["meshes"][node["mesh"]]["primitives"]:
            positions = accessor(d, b, p["attributes"]["POSITION"])
            if node["name"] == "THERMAL_BASEPLATE_MESH":
                lo, hi = positions.min(0), positions.max(0)
            triangles = positions[accessor(d, b, p["indices"]).ravel()].reshape(-1, 3, 3)
            faces.extend(t for t in triangles if np.cross(t[1] - t[0], t[2] - t[0])[1] > 0)

    # A top-down heightfield of the exposed metal. Sampling relative to the actual
    # visible height prevents projecting a post's shadow across the post itself.
    height = Image.new("F", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(height)
    sx = (WIDTH - 2 * GUARD) / (hi[0] - lo[0])
    sz = (HEIGHT - 2 * GUARD) / (hi[2] - lo[2])
    for tri in sorted(faces, key=lambda t: t[:, 1].mean()):
        poly = [(GUARD + (v[0]-lo[0])*sx, GUARD + (v[2]-lo[2])*sz) for v in tri]
        draw.polygon(poly, fill=float(tri[:, 1].mean() * 1000))
    y = np.asarray(height)
    occlusion = np.zeros_like(y)
    directions = 16
    for azimuth in range(directions):
        angle = 2 * math.pi * azimuth / directions
        highest_slope = np.zeros_like(y)
        for mm in (0.65, 1.15, 1.95, 3.1, 4.8, 7.0, 9.5):
            dx, dz = round(math.cos(angle)*mm*sx/1000), round(math.sin(angle)*mm*sz/1000)
            # Samples outside the plate see open sky, never the other edge.
            shifted = np.zeros_like(y)
            lx, rx = max(0, -dx), min(WIDTH, WIDTH-dx)
            lz, rz = max(0, -dz), min(HEIGHT, HEIGHT-dz)
            shifted[lz:rz,lx:rx] = y[lz+dz:rz+dz,lx+dx:rx+dx]
            highest_slope = np.maximum(highest_slope, (shifted-y)/mm)
        # Cosine-weighted blocked solid angle for a horizontal receiver.
        slope2 = highest_slope**2
        occlusion += slope2 / (1 + slope2)
    out = np.clip(np.rint(255*(1 - occlusion/directions)), 0, 255).astype(np.uint8)
    out[:GUARD,:] = out[-GUARD:,:] = 255
    out[:,:GUARD] = out[:,-GUARD:] = 255
    Image.fromarray(out).save(HERE / "maps" / (stem + "_ao.png"), compress_level=9)


def bake_deep_contact():
    """Bake a smooth circular tool profile against the measured 12 x 8 seat array."""
    # Same UV rectangle as the geometry bake at twice its pixel density.
    row, col = np.indices((HEIGHT*2,WIDTH*2), dtype=float)
    x = ((col+.5)/2-GUARD)/(WIDTH-2*GUARD)*.1142
    z = ((row+.5)/2-GUARD)/(HEIGHT-2*GUARD)*.0782-.0782
    pitch = .009
    i, j = np.rint((x-.0074)/pitch), np.rint((z+.00725)/pitch)
    dx, dz = x-(.0074+i*pitch), z-(-.00725+j*pitch)
    r = np.hypot(dx,dz)
    # Rounded seat rises toward its outer wall, then rolls into the horizontal land.
    # It is sampled in tangent space; no light direction or color is used.
    t = r/.00453
    slope = .78*np.minimum(t,1)**1.15
    transition = np.clip((1.07-t)/.20,0,1)
    slope *= transition*transition*(3-2*transition)
    slope *= (i>=0)&(i<12)&(j>=-7)&(j<=0)
    length = np.sqrt(1+slope*slope)
    safe_r = np.maximum(r,1e-9)
    normal = np.stack((-dx/safe_r*slope/length,-dz/safe_r*slope/length,1/length),axis=-1)
    encoded = np.uint8(np.rint(np.clip(normal*.5+.5,0,1)*255))
    Image.fromarray(encoded).save(HERE/"maps"/"deep_contact_normal.png",compress_level=9)


if __name__ == "__main__":
    for adapter in ADAPTERS:
        bake(adapter)
    bake_deep_contact()
