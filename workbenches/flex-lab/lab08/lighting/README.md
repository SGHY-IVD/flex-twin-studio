# Flex Lab R08 lighting

The native Cycles scene supplies a static indirect diffuse atlas and three local radiance captures. The realtime renderer supplies the ceiling and window direct light. Position and distance use metres.

| File | Purpose |
| --- | --- |
| `baked/indirect.png` | 1024 × 1024 sRGB-encoded diffuse bounce lighting. Decode sRGB before applying the linear scale recorded in `surfaces.json`. |
| `baked/surfaces.json` | Six per-object planar charts on the 98 fixed room meshes. Records padded pixel extents, world-space bounds and radiance scale. |
| `baked/{room,chamber,glass}.hdr` | 768 × 384 scene-linear RGBE captures. Room and glass use the static lab. Chamber adds the permanent enclosure and deck with glass, manipulators, mounted modules and labware removed. |
| `baked/rig.json` | Probe origins, projection bounds and fixture dimensions in Three.js coordinates. |

Four 974 × 207 mm ceiling lights share their physical positions with the ceiling diffuser mesh. The left window and two chamber rails have independent sources. Radiance maps use native Cycles light transport with four diffuse bounces. RGBE radiance is independent of the product camera exposure. The panoramas face +X at their centre, +Z at 75% longitude and +Y at their top.

The room atlas contains the Cycles DIFFUSE / INDIRECT pass with material colour excluded. Its fixed geometry includes the floor, architectural envelope, acoustic tiles, cabinets, and worktops. A room door opening retains the static jamb and head. The Flex, installed hardware, portable supplies, stool, and moving room door leaf are excluded before baking. The script packs 4-pixel padded islands and filters Monte Carlo noise independently inside each chart.

The runtime creates a dedicated Three `uv2` attribute (`TEXCOORD_2`) from world-coordinate bounds. Existing material UV sets and asset hierarchies are preserved. The atlas replaces the diffuse component of PMREM for these receiver materials; the specular component and analytic direct lights stay live. The probe origin and finite room bounds are separate so the camera can move without moving the sampled environment.

With the upstream native scene available, from the project root:

```sh
blender -b lab07/output/Flex_Lab_Studio_R07.blend -t 5 -P lab08/lighting/bake.py
blender -b lab07/output/Flex_Lab_Studio_R07.blend -t 5 -P lab08/lighting/probes.py
python lab08/lighting/denoise_probes.py
```

The last command requires NumPy and Intel OIDN through pyoidn 2.5.1.0. The filter wraps the longitude seam and protects high-radiance lamp shapes.

To test an updated room asset against the current atlas, bundle and run `check-bind.mjs` in Node with the path to its room GLB. It uses GLTFLoader and checks all receiver names and all generated UV coordinates.

The independent 240 × 206 near-field contact texture uses a Blender BVH built from 5,006 lower-shell triangles of the installed device, 96 cosine-weighted rays per texel and a smooth 160 mm cutoff. Recreate it with `blender -b lab07/output/Flex_Lab_Studio_R07.blend -P lab08/lighting/bake_contact.py`. The worktop shader modulates its baked indirect diffuse contribution in instrument-local coordinates. The projected contact follows translation and rotation about the vertical axis and fades if the machine is lifted. Large tilts or new support geometry would require a fresh bake.
