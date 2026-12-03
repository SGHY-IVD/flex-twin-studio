"""Bind the standard powder-coated finish to the factory black host materials."""
from pathlib import Path
import re
import json
import bpy

BASE=Path(__file__).resolve().parents[1]
catalog=json.loads((BASE.parents[2]/'assets/material-archetypes/flex-surface-catalog.json').read_text())
look=next(t['appearance'] for t in catalog['tokens'] if t['id']=='flex.paint.black')
img=bpy.data.images.load(str(BASE/'hardware_finishes/flex_black_powder.png'),check_existing=True)
img.pack()
for mat in bpy.data.materials:
    if not re.fullmatch(r'MAT_FLEX_PAINT_BLACK(?:\.\d+)?',mat.name):
        continue
    tree=mat.node_tree
    uv=next(n for n in tree.nodes if n.type=='UVMAP')
    shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    for n in list(tree.nodes):
        if n not in (uv,shader) and n.type!='OUTPUT_MATERIAL':
            tree.nodes.remove(n)
    texture=tree.nodes.new('ShaderNodeTexImage')
    texture.image=img
    tree.links.new(uv.outputs['UV'],texture.inputs['Vector'])
    tree.links.new(texture.outputs['Color'],shader.inputs['Base Color'])
    shader.inputs['Roughness'].default_value=look['roughness']
    shader.inputs['Metallic'].default_value=look['metalness']
    shader.inputs['Coat Weight'].default_value=look['clearcoat']
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath,compress=True)
