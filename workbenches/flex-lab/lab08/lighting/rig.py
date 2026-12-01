"""Native, physically placed light sources shared by lightmap, reflection captures and Cycles cameras."""
import math
import bpy
from mathutils import Vector

PRACTICALS = [(x,y,2.927) for x in (-1.25,1.09) for y in (-.82,.90)]
PANES = [(.166,1.275,1.65),(.905,1.275,1.65)]
CAPTURES = {'room':(-.06,.39,1.43),'chamber':(.55,1.292,1.327),'glass':(.55,.815,1.415)}
ROOM_BOX = ([-2.80,0,-2.15],[2.80,2.95,2.15])
CHAMBER_BOX = ([.105,1.032,-1.560],[.965,1.678,-.948])

def area(scene,name,pos,target,size,color,power,role='room'):
    light=bpy.data.lights.new(name,'AREA')
    light.shape='RECTANGLE'
    light.size,light.size_y=size
    light.color=color
    light.energy=power
    ob=bpy.data.objects.new(name,light)
    ob['r08_rig_part']=role
    scene.collection.objects.link(ob)
    ob.location=pos
    ob.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    return ob

def practical_surface(name,color,power):
    mat=bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes;links=mat.node_tree.links
    nodes.clear()
    path=nodes.new('ShaderNodeLightPath')
    # The area proxies supply direct and bouncing diffuse light. Mesh emitters supply shape in reflections.
    factor=nodes.new('ShaderNodeMath');factor.operation='MAXIMUM'
    links.new(path.outputs['Is Glossy Ray'],factor.inputs[0]);links.new(path.outputs['Is Camera Ray'],factor.inputs[1])
    transmission=nodes.new('ShaderNodeMath');transmission.operation='MAXIMUM'
    links.new(factor.outputs[0],transmission.inputs[0]);links.new(path.outputs['Is Transmission Ray'],transmission.inputs[1])
    strength=nodes.new('ShaderNodeMath');strength.operation='MULTIPLY';strength.inputs[1].default_value=power
    links.new(transmission.outputs[0],strength.inputs[0])
    emit=nodes.new('ShaderNodeEmission');emit.inputs['Color'].default_value=(*color,1)
    links.new(strength.outputs[0],emit.inputs['Strength'])
    out=nodes.new('ShaderNodeOutputMaterial');links.new(emit.outputs[0],out.inputs['Surface'])
    return mat

def install(scene):
    for ob in list(scene.objects):
        if ob.type=='LIGHT' or ob.get('r08_rig_part'):
            bpy.data.objects.remove(ob,do_unlink=True)
        elif ob.name.lower().startswith('negative fill') or ob.get('exclude_runtime_geometry'):
            if ob.type=='MESH': ob.hide_render=True
    wall=practical_surface('R08 daylight film',(.79,.89,1.0),6.4)
    fixture=practical_surface('R08 ceiling diffuser',(1.0,.966,.899),10.6)
    for ob in list(scene.objects):
        if ob.name.startswith('LAMP_DIFFUSER'): ob.data.materials[0]=fixture
        if ob.name.startswith('R06_DIFFUSING_WINDOW_SKIN'):ob.data.materials[0]=wall
    for idx,(x,y,z) in enumerate(PRACTICALS):
        area(scene,f'R08 fixture {idx+1}',(x,y,z),(x,y,z-1),(.974,.207),(1,.966,.899),61)
    # Rect local X is horizontal along the window and local Y is vertical.
    area(scene,'R08 diffuse daylight',(-2.764,.06,1.79),(-1.764,.06,1.79),(2.28,1.32),(.79,.89,1.0),312)
    for idx,(x,y,z) in enumerate(PANES):
        ob=area(scene,f'R08 chamber strip {idx+1}',(x,y,z),(x,y,z-1),(.018,.42),(.88,.945,1),3.7,'chamber')
        # Use the area light's native glossy rectangle for rail reflections inside the enclosure.
    if not scene.world: scene.world=bpy.data.worlds.new('R08 world')
    scene.world.use_nodes=True
    nt=scene.world.node_tree;nt.nodes.clear()
    bg=nt.nodes.new('ShaderNodeBackground');bg.inputs[0].default_value=(.7,.79,1,1);bg.inputs[1].default_value=.045
    out=nt.nodes.new('ShaderNodeOutputWorld');nt.links.new(bg.outputs[0],out.inputs[0])
    scene.render.engine='CYCLES'
    scene.cycles.max_bounces=7;scene.cycles.diffuse_bounces=4;scene.cycles.glossy_bounces=3;scene.cycles.transparent_max_bounces=6
    scene.render.threads_mode='FIXED';scene.render.threads=5
    bpy.context.view_layer.update()
    return scene
