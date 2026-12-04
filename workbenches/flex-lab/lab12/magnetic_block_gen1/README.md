# Flex Magnetic Block GEN1 · R7

R7 is the accepted visual baseline for this iteration. The native Blender master has embedded textures; GLB LOD0 is for close-up review, GLB LOD1 is intended for application scenes. File hashes, byte sizes, anchor checks, 12 slot registrations and animation travel are in [QA/release.json](QA/release.json). Registration does not deploy or replace the legacy runtime URI.

- The mount and labware placement anchors remain unchanged; the official v5 work-area height is 38 mm above its cutout. Ring center pitch is 9 mm in each direction.
- The black upper, print and 96 ring instances descend with `SPRING_MOUNTED_BED`. The fixed silver base stays outside the motion hierarchy. The app can attach supported labware by the original carrier name; placement offsets remain unchanged.
- This mesh uses the real-world finish only. The original decorative variants, alternate ring UV and the older fixed-product-mark assumption are archived with R12.5, not part of this release interface.
- The modeled 0.5 mm travel is a display value, not a hardware calibration. Serial text in the asset is a SAMPLE placeholder.
- Keep disposable offline review HTML outside the repository. Do not overwrite the existing public workbench until the application-asset migration is approved.
