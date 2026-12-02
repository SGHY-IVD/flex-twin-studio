"""Render physical finish coupons and two actual catalog tip meshes under one light rig."""
import math
from pathlib import Path
import sys
import tempfile
import bpy
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BASE = PROJECT / "lab08/base/models"
sys.path.insert(0, str(PROJECT / "lab08"))
from geometry.data import load
from pack.build import compact, encode_glb
sys.path.insert(0, str(HERE))
from importlib.util import spec_from_file_location, module_from_spec
sp = spec_from_file_location("matboard_surface", HERE / "surface.py")
surface = module_from_spec(sp)
sp.loader.exec_module(surface)

bpy.ops.wm.read_factory_settings(use_empty=True)
rig = bpy.context.scene
rig.render.engine = "CYCLES"
rig.cycles.samples = 96
rig.cycles.use_denoising = False
rig.cycles.max_bounces = 10
rig.cycles.transmission_bounces = 8
rig.render.resolution_x, rig.render.resolution_y = 680, 414
rig.render.resolution_percentage = 100
rig.render.image_settings.file_format = "PNG"
rig.view_settings.view_transform = "AgX"
world = bpy.data.worlds.new("Studio soft fill")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (.37,.39,.42,1)
world.node_tree.nodes["Background"].inputs[1].default_value = .25
rig.world = world
with bpy.data.libraries.load(str(PROJECT/"lab07/output/Flex_Lab_Studio_R07.blend")) as (old,new):
    new.materials = [name for name in old.materials if name in ("MAT_FLEX_BLACK_COAT_R06", "MAT_FLEX_DECK_R06", "MAT_FLEX_POLYCARBONATE_R06")]
import runpy
runpy.run_path(str(HERE/"blender_profile.py"))["apply"]()
for material in bpy.data.materials:
    if material.use_nodes:
        for node in material.node_tree.nodes:
            if node.type in ("NORMAL_MAP","UVMAP"):
                node.uv_map = "UVMap"

def plain(name, col, rough=.4):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=(*col,1)
    m.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value=rough
    return m


def aim(o, target):
    o.rotation_euler = (Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()


def area(pos, target, watts, size, size_y, color):
    bpy.ops.object.light_add(type="AREA",location=pos)
    light=bpy.context.object
    light.data.energy=watts
    light.data.shape="RECTANGLE"
    light.data.size=size
    light.data.size_y=size_y
    light.data.color=color
    aim(light,target)
    return light


def assign_uv(obj):
    mesh=obj.data
    layer=mesh.uv_layers.get("UVMap") or mesh.uv_layers.new(name="UVMap")
    for face in mesh.polygons:
        axis=max(range(3),key=lambda i:abs(face.normal[i]))
        a,b=((1,2),(0,2),(0,1))[axis]
        for loop in face.loop_indices:
            co=mesh.vertices[mesh.loops[loop].vertex_index].co
            layer.data[loop].uv=(co[a]/.032, co[b]/.032)


def box(name, size, where, mat, bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=where)
    obj=bpy.context.object
    obj.name=name
    obj.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    obj.data.materials.append(mat)
    if bevel:
        mod=obj.modifiers.new("Radiused edge","BEVEL")
        mod.width=bevel
        mod.segments=6
        bpy.ops.object.modifier_apply(modifier=mod.name)
        for poly in obj.data.polygons:
            poly.use_smooth=True
        obj.modifiers.new("Face normals","WEIGHTED_NORMAL")
    assign_uv(obj)
    return obj


def make_coupon(mat):
    # Flat rear surface flows over a rounded folded front: diffuse colour and highlight visible together.
    front_center=-.011
    yz=[(.021,.010),(front_center,.010)]
    for i in range(1,21):
        a=math.pi*i/40
        yz.append((front_center-.0095*math.sin(a),.0005+.0095*math.cos(a)))
    yz.extend([(-.0205,.00032),(.021,.00032)])
    verts=[(x,y,z) for x in (-.036,.036) for y,z in yz]
    n=len(yz)
    faces=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)] + [tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]
    mesh=bpy.data.meshes.new("Rolled reference coupon")
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    obj=bpy.data.objects.new("Rolled reference coupon",mesh)
    rig.collection.objects.link(obj)
    mesh.materials.append(mat)
    # Set normals outward using mesh data; blend between neighbouring arc bands, keep sides planar.
    import bmesh
    bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(mesh);bm.free()
    for face in mesh.polygons: face.use_smooth=2 <= face.index <= 20
    assign_uv(obj)
    return obj


stage=plain("Deep teal backdrop",(.052,.075,.077),.56)
box("Neutral studio surface",(2,2,.020),(0,0,-.010),stage)
area((-.056,-.058,.100), (0,0,.002), .45, .11,.041, (1,.95,.88))
area((.015,.095,.072), (0,0,.005), .70, .14,.022, (.86,.93,1))
area((.074,-.005,.050), (0,0,0), .17, .060,.007, (1,.98,.94))
bpy.ops.object.camera_add(location=(.059,-.107,.085))
camera=bpy.context.object
camera.data.type="ORTHO";camera.data.ortho_scale=.10
camera.data.clip_start=.001
aim(camera,(0,0,.006));rig.camera=camera

def render(path):
    if path.exists():
        return
    rig.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)

scratch=Path(sys.argv[sys.argv.index("--")+1]) if "--" in sys.argv else Path(tempfile.mkdtemp(prefix="r08-material-coupons-"))
scratch.mkdir(parents=True, exist_ok=True)
for index, key in enumerate(("MAT_FLEX_BLACK_COAT_R06","MAT_FLEX_DECK_R06")):
    obj=make_coupon(bpy.data.materials[key]);render(scratch/f"{index}.png");bpy.data.objects.remove(obj,do_unlink=True)
# Two untouched R07 catalog meshes, using R08 embedded maps from the glTF patch.
src=next(BASE.rglob("flex_filter_tip_1000ul.glb"))
doc,bin=surface.patch(*load(src),src.stem)
(scratch/"tips.glb").write_bytes(encode_glb(compact(doc),bin))
bpy.ops.import_scene.gltf(filepath=str(scratch/"tips.glb"))
parts=[ob for ob in bpy.context.selected_objects if ob.type=="MESH"]
for ob in parts:
    ob.parent=None
    ob.rotation_mode="XYZ"
    ob.rotation_euler=(math.radians(88),math.radians(-2),math.radians(108))
    ob.location=(.043,-.012,.0041)
    c=ob.copy();c.data=ob.data
    rig.collection.objects.link(c)
    c.rotation_euler=(math.radians(88),math.radians(-2),math.radians(100));c.location=(.045,.008,.0041)
camera.data.ortho_scale=.125
render(scratch/"2.png")
for ob in list(bpy.data.objects):
    if ob.type=="MESH" and ob.name != "Neutral studio surface": ob.hide_render=True
camera.data.ortho_scale=.10
chip=plain("Slate witness strip",(.009,.013,.015))
witness=plain("Ivory witness strip",(.50,.48,.445))
teal=plain("Teal witness strip",(.044,.165,.162))
for i,(tone, width) in enumerate(((chip,.013),(witness,.007),(teal,.013))):
    box("Reflection witness strip",(width,.065,.00035),(-.017+i*.015,.001,.000175),tone,.00012)
mat=bpy.data.materials["MAT_FLEX_POLYCARBONATE_R06"]
pane=box("Clear PC coupon",(.073,.043,.003),(0,0,.0065),mat,.0008)
pane.rotation_euler.z=math.radians(9)
rig.cycles.samples = 160
render(scratch/"3.png")
# Contact sheet. Captions distinguish material studies from images of physical products.
fontpath="/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
def font(px):return ImageFont.truetype(fontpath,px,index=2)
w,h=1440,1088
out=Image.new("RGB",(w,h),(242,242,236));draw=ImageDraw.Draw(out)
ink=(27,43,45)
draw.text((28,19),"Flex 表面材质样片",font=font(33),fill=ink)
draw.text((1409,34),"BLENDER CYCLES   /   R08",font=font(16),fill=(53,79,79),anchor="ra")
labels=[("石墨灰粉末喷涂","介电涂层  ·  粗糙度中位数 0.390"),("机械加工铝甲板","方向性加工纹  ·  粗糙度中位数 0.294"),("聚丙烯枪头","1000 µL 实际模型  ·  轴向粗糙度变化"),("透明聚碳酸酯","抛光透明片  ·  IOR 1.58")]
for i,(title,sub) in enumerate(labels):
    x=28+(i%2)*704;y=86+(i//2)*500
    out.paste(Image.open(scratch/f"{i}.png").convert("RGB"),(x,y))
    draw.text((x,y+420),title,font=font(23),fill=ink)
    draw.text((x,y+455),sub,font=font(16),fill=(60,78,77))
out.save(HERE/"Flex_R08_Material_Study.jpg",quality=92,subsampling=0)
print(HERE/"Flex_R08_Material_Study.jpg")
