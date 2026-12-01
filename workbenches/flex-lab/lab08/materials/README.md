## Flex R08 portable finishes

`surface.patch(document, binary, asset_id)` consumes the R07 GLB with its existing rack optics and returns the updated document and binary. The pipeline writes embedded PNGs, so Blender and Three.js load the same masks. If authoring directly in the existing R07 Blender scene, call `blender_profile.apply()`; importing an already-patched GLB is sufficient.

The RGB channels of each `*_orm.png` hold full ambient visibility, perceptual roughness and metallic weight. The roughness and tangent-space +Y normal images are linear data. Existing base-colour maps remain sRGB. The old scene's UV selectors are retained per binding. In the host these include TEXCOORD_0, TEXCOORD_1 and TEXCOORD_2. UV-area checks find 32 mm repeats on the powder coat and machined deck, 24 mm on brushed aluminum, and a 96 mm repeat on each worktop top face. The two worktop data images repeat the 32 mm bake three times within that authored 96 mm UV tile. These bindings are independent of the room lightmap and AO UVs. The tips keep their axial UV from R07.

| Finish | Median perceptual roughness | Optical treatment |
| --- | ---: | --- |
| Graphite powder coat | 0.390 | Dielectric, subtle orange peel, shallow secondary coat |
| Light powder coat | 0.350 | Dielectric, shared orange-peel slope with a slightly smoother finish |
| Machined deck | 0.294 | Metallic 0.98, directional roughness grain, anisotropy 0.38 |
| Brushed aluminum | 0.269 | Metallic 0.99, reduced normal strength, anisotropy 0.31 |
| Resin worktop | 0.345 | Dielectric, fine satin gloss and shallow surface grain |
| PP tips | 0.257 | Frosted opaque approximation for nested optics, smooth shaft and more matte collar |
| Clear PC enclosure | 0.027 | Transmission 1, IOR 1.58, single-sided closed geometry |

The coefficients are visual estimates fitted to the reference appearance. Maps represent the manufacturing finish. The scene renderer supplies reflections, cast shadows and directional illumination. The sample board uses three studio area lights plus neutral ambient fill and shows the actual authored 1000 µL tip asset alongside illustrative finish coupons.

### Cavity visibility

The four tip profiles and the 96/384-well interiors carry separate local ambient visibility. The offline Blender BVH casts 192 cosine-weighted rays per equivalent sample against the actual indexed shell. The 30 mm range and 11 mm half-weight distance resolve the lip, near inner wall and deep wall separately. For repeated rotational features or the periodic plate lattice, equivalent vertex positions share samples. A dedicated UV1 interpolates the scalar visibility and samples a neutral linear 256×1 AO ramp. glTF occlusion strength is 0.78 on tips and 0.73 on wells, allowing residual indirect light. Each rack reuses its original hollow shell mesh. The original axial UV0 still controls PP colour and roughness. Local visibility follows each item as it is moved, while bench contact AO remains in the room layout.

For the 1000 µL geometry, median visibility is 1.00 on the exterior, 0.94 on the annular lip, 0.39 on the upper inner wall and 0.14 deeper inside. These are baked environment visibility values before AO strength, exposure and direct lighting.

### Reproduction

1. Run `blender -b -t 2 --python-exit-code 1 -P lab08/materials/bake.py` to regenerate the six linear packed ORM and three tangent-normal PNGs and their hash/statistics manifest.
2. Run `blender -b -t 2 --python-exit-code 1 -P lab08/materials/bake_cavities.py` to reproduce the geometry-derived visibility fields in `cavity_visibility.npz` and the per-geometry report in `cavity_bake.json`.
3. Apply the patch in the GLB build. Run `python lab08/materials/verify.py lab08/base/models` on the unmodified, restored R07 models. The verification checks geometry, anchors, animations, UV selectors, samplers, previous byte ranges, image bytes, normal length, roughness statistics, optics and repeatability.
4. Run `blender -b -t 4 --python-exit-code 1 -P lab08/materials/board.py` to render the material study when the R07 native scene and restored R07 GLBs are present.
