"""Bake three scene-linear, latitude-longitude panoramas in the furnished native R07 studio."""
import bpy, math, sys, json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import rig
STATIC={'floor','room_back','room_front','room_right','room_left','ceiling','daylight_window','door',
 'instrument_worktop','wash_worktop','wash_backsplash','wash_bench_frame','instrument_bench_frame',
 'wash_drawers','instrument_drawers','sink_cabinet','sink_basin','tall_cabinet','upper_cabinet','shelf','service_raceway'}
def ids(ob):
    result=[]
    while ob:
        if ob.get('fdt_instance_id'):result.append(ob['fdt_instance_id'])
        ob=ob.parent
    return result
def is_static(ob):
    anc=ids(ob)
    if len(anc)!=1 or anc[0] not in STATIC: return False
    if anc[0]=='door':return ob.name.startswith(('DOOR_HEAD','DOOR_JAMB'))
    return True

def prepare(scene,mode):
    for ob in scene.objects:
        if ob.type=='LIGHT':
            ob.hide_render=ob.get('r08_rig_part')=='chamber' and mode!='chamber'
        elif ob.type=='MESH':
            ancestors=ids(ob)
            visible=is_static(ob)
            if mode=='chamber' and 'flex' in ancestors:
                visible=any(x=='body' or x.startswith('tile_') for x in ancestors)
                # Neither manipulator-head poses nor consumables belong in a reflection capture.
                if any(token in ob.name.lower() for token in ('gantry','carriage','pipette','gripper','rail_front_slide','front_door')): visible=False
                if any(m and 'POLYCARBONATE' in m.name.upper() for m in ob.data.materials):visible=False
            ob.hide_render=not visible

def to_three(p):return [p[0],p[2],-p[1]]
def manifest():
    result={'encoding':'scene-linear RGBE, lat-long, centre = +X, +U towards +Z','probes':{},'ceiling':[]}
    for key,p in rig.CAPTURES.items():
        box=rig.CHAMBER_BOX if key=='chamber' else rig.ROOM_BOX
        result['probes'][key]={'file':key+'.hdr','position':to_three(p),'boundsMin':box[0],'boundsMax':box[1]}
    for p in rig.PRACTICALS:result['ceiling'].append({'position':to_three(p),'normal':[0,-1,0],'size':[.974,.207],'blenderWatts':61,'linearColor':[1,.966,.899]})
    result['window']={'position':[-2.764,1.79,-.06],'normal':[1,0,0],'size':[2.28,1.32],'blenderWatts':312,'linearColor':[.79,.89,1]}
    result['chamberRails']=[{'position':to_three(p),'normal':[0,-1,0],'size':[.018,.42],'blenderWatts':3.7,'linearColor':[.88,.945,1]} for p in rig.PANES]
    (HERE/'baked'/'rig.json').write_text(json.dumps(result,indent=2))

def main():
    s=bpy.context.scene
    import runpy
    runpy.run_path(str(HERE.parent/'materials'/'blender_profile.py'))['apply']()
    rig.install(s)
    cam=bpy.data.cameras.new('R08 HDR probe');ob=bpy.data.objects.new('R08 HDR probe',cam);s.collection.objects.link(ob)
    cam.type='PANO';cam.panorama_type='EQUIRECTANGULAR';cam.clip_start=.008
    # Blender panorama's centre follows the camera forward (-local Z).
    ob.rotation_euler=(math.pi/2,0,-math.pi/2);s.camera=ob
    s.render.resolution_x=768;s.render.resolution_y=384;s.render.resolution_percentage=100
    s.render.image_settings.file_format='HDR';s.render.image_settings.color_mode='RGB'
    s.cycles.samples=20;s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.065
    s.cycles.use_denoising=False
    s.render.film_transparent=False
    s.use_nodes=False
    manifest()
    for name,pos in rig.CAPTURES.items():
        prepare(s,name);ob.location=pos
        s.render.filepath=str(HERE/'baked'/f'{name}.hdr')
        bpy.ops.render.render(write_still=True)

if __name__=='__main__':main()
