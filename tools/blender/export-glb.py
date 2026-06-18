import argparse
import os
import sys

import bpy


def parse_args():
    parser = argparse.ArgumentParser(description="Export the current Blender scene to a GLB with project defaults.")
    parser.add_argument("--out", required=True, help="Path to the output .glb file.")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])


def main():
    args = parse_args()
    output_path = os.path.abspath(args.out)
    if not output_path.lower().endswith(".glb"):
        raise ValueError("--out must point to a .glb file: {}".format(output_path))

    directory = os.path.dirname(output_path)
    if directory:
        os.makedirs(directory, exist_ok=True)

    for obj in bpy.context.scene.objects:
        obj.select_set(True)

    export_kwargs = {
        "filepath": output_path,
        "export_format": "GLB",
        "use_selection": False,
        "export_extras": True,
        "export_cameras": False,
        "export_lights": False,
        "export_apply": False,
        "export_yup": True,
    }

    try:
        bpy.ops.export_scene.gltf(**export_kwargs)
    except TypeError:
        export_kwargs.pop("export_yup", None)
        bpy.ops.export_scene.gltf(**export_kwargs)

    print("Exported GLB: {}".format(output_path))


if __name__ == "__main__":
    main()
