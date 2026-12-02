"""Bake portable linear roughness and glTF tangent normals on a 32 mm reference tile.

Run with blender -b -t 2 --python-exit-code 1 -P lab08/materials/bake.py.
The PP profile instead uses the authored axial UV of R07, with v=0 at the narrow end
in glTF (PNG uses a top-left origin). Roughness values are visual design targets.
"""
from pathlib import Path
import hashlib
import json

import bpy
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

OUTPUT = Path(__file__).resolve().parent / "maps"
OUTPUT.mkdir(exist_ok=True)
N = 256
SIZE_M = 0.032
rng = np.random.default_rng(64108)
index_y, index_x = np.mgrid[:N, :N]
u = (index_x + 0.5) / N
v = (index_y + 0.5) / N
manifest = {"blender": bpy.app.version_string, "tile_mm": 32, "maps": {}}


def band(noise, sigma):
    f = gaussian_filter(noise, sigma=sigma, mode="wrap")
    return np.clip((f - f.mean()) / f.std(), -2.8, 2.8)


def reference_image(name, values):
    height, width = values.shape
    img = bpy.data.images.new(name, width, height, alpha=False, float_buffer=True, is_data=True)
    rgba = np.ones((height, width, 4), dtype=np.float32)
    rgba[:, :, :3] = values[:, :, None]
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    return img


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.render.bake.use_clear = True
    scene.render.bake.margin = 0
    scene.render.bake.normal_space = "TANGENT"
    scene.render.bake.normal_r, scene.render.bake.normal_g, scene.render.bake.normal_b = "POS_X", "POS_Y", "POS_Z"
    bpy.ops.mesh.primitive_plane_add(size=SIZE_M)
    return bpy.context.object


def write(name, values, detail):
    path = OUTPUT / (name + ".png")
    # R06 worktop UVs are 96 mm across both actual benchtop planes.
    # Repeating the 32 mm bake internally preserves the original UV and AO channels.
    if name.startswith("bench_resin"):
        values = np.tile(values, (3, 3, 1))
        detail["tile_within_96mm_uv"] = 3
    Image.fromarray(values).save(path, optimize=True)
    manifest["maps"][path.name] = dict(size=list(values.shape[:2][::-1]), sha256=hashlib.sha256(path.read_bytes()).hexdigest(), **detail)


def bake_profile(key, rough, metal, height=None, distance_um=None):
    material = bpy.data.materials.new(key)
    material.use_nodes = True
    tile.data.materials.clear()
    tile.data.materials.append(material)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = nodes.get("Principled BSDF")
    source = nodes.new("ShaderNodeTexImage")
    source.image = reference_image(key + "_design_roughness", rough)
    source.interpolation = "Closest"
    links.new(source.outputs["Color"], shader.inputs["Roughness"])
    if height is not None:
        bump_src = nodes.new("ShaderNodeTexImage")
        bump_src.image = reference_image(key + "_design_height", height)
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Distance"].default_value = distance_um * 1e-6
        links.new(bump_src.outputs["Color"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    h, w = rough.shape
    target = nodes.new("ShaderNodeTexImage")
    for mode in (["ROUGHNESS", "NORMAL"] if height is not None else ["ROUGHNESS"]):
        result = bpy.data.images.new(key + "_" + mode, w, h, alpha=False, float_buffer=True, is_data=True)
        target.image = result
        nodes.active = target
        bpy.ops.object.bake(type=mode, margin=0)
        pixels = np.empty(w*h*4, dtype=np.float32)
        result.pixels.foreach_get(pixels)
        rgb = pixels.reshape(h, w, 4)[::-1, :, :3]
        if mode == "ROUGHNESS":
            chan = rgb[:, :, 0]
            if np.abs(chan.mean() - rough.mean()) > .01 or np.abs(chan.std() - rough.std()) > .012:
                raise ValueError((key, chan.mean(), chan.std(), rough.mean(), rough.std()))
            packed = np.empty((h, w, 3), dtype=np.uint8)
            packed[:, :, 0] = 255
            packed[:, :, 1] = np.rint(np.clip(chan, 0, 1) * 255).astype(np.uint8)
            packed[:, :, 2] = round(metal * 255)
            write(key + "_orm", packed, {"bake": "Cycles ROUGHNESS", "roughness_p5_p50_p95": np.round(np.percentile(chan,[5,50,95]), 4).tolist(), "metallic": metal})
        else:
            normal = rgb * 2 - 1
            if normal[:, :, 2].mean() < .95 or normal[:, :, :2].std() < .0018:
                raise ValueError((key, normal.reshape(-1,3).mean(0), normal.reshape(-1,3).std(0)))
            tilt = np.degrees(np.arctan2(np.linalg.norm(normal[:,:,:2], axis=2), normal[:,:,2]))
            write(key + "_normal", np.rint(np.clip(rgb, 0, 1)*255).astype(np.uint8), {"bake": "Cycles NORMAL, tangent +Y", "height_range_um": distance_um, "tilt_p50_p95_deg": np.round(np.percentile(tilt,[50,95]), 3).tolist()})
        bpy.data.images.remove(result)


tile = setup_scene()
noise = rng.standard_normal((N,N))
grain = band(noise, .96)
peel = band(noise, 2.8)
cloud = band(noise, 7)
paint_height = np.clip(.5 + .13*grain + .06*peel, 0, 1)
bake_profile("coat_graphite", .39 + .020*grain + .009*peel, 0, paint_height, 36)
bake_profile("coat_light", .35 + .016*grain + .01*peel, 0)

machine = rng.standard_normal((N,N))
long_grain = band(machine, (.75, 9.0))
machine_broad = band(machine, (2.5, 20))
groove = np.sin(2*np.pi*(v*67 + .035*np.sin(2*np.pi*u*3) + .022*np.cos(2*np.pi*u*5)))
machine_height = np.clip(.5 + .12*long_grain + .07*groove, 0, 1)
bake_profile("deck_machined", .295 + .032*long_grain + .014*machine_broad + .012*groove, .98, machine_height, 22)
bake_profile("aluminum_brushed", .27 + .027*long_grain + .010*machine_broad, .99)

bench_height = np.clip(.50 + .12*peel + .05*grain, 0, 1)
bake_profile("bench_resin", .345 + .022*grain + .012*cloud, 0, bench_height, 31)
# R07 UV: V=0 distal outlet, V=1 proximal collar in glTF. Its Blender UV is 1-V.
axial = (1 - v[:, :16])
shaft = .238 + .038*axial
collar = 1/(1+np.exp(-34*(axial-.72)))
lip = np.exp(-((axial-.978)/.015)**2)
bake_profile("tip_pp", shaft + .064*collar - .089*lip, 0)

(OUTPUT / "manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
print("R08 linear map bake complete", sorted(manifest["maps"]))
