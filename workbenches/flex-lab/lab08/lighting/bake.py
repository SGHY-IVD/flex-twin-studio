"""Generate the indirect diffuse atlas, recording identical world projections for Three's second UV set."""
from pathlib import Path
import sys, math, json, re
import bpy, numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import rig
from probes import prepare,ids,is_static

SIZE=1024
PAD=4
AXES=[(1,2),(0,2),(0,1)]
STARTS=('VINYL_SLAB','WALL','HEADER','LEFT_WALL_SECTION','RIGHT_WALL_SECTION','SPANDREL','RESIN_SLAB',
'SINK_CUTOUT','ACOUSTIC_TILE','GABLE','HINGED_DOOR','DRAWER_FRONT','UPPER_DOOR','UPPER_CABINET_CASE',
'RECESSED_PLINTH','BACK_PANEL','LID_OR_BASE','POWDER_COATED_SHELF','REAR_UPSTAND','LEAF_LOWER','LEAF_UPPER','LEAF_HINGE_STILE','LEAF_LOCK_STILE')

def group(normal):
    axis=max(range(3),key=lambda k:abs(normal[k]))
    return axis*2+int(normal[axis]<0)

def run():
    s=bpy.context.scene
    import runpy
    runpy.run_path(str(HERE.parent/'materials'/'blender_profile.py'))['apply']()
    rig.install(s);prepare(s,'room')
    objs=[o for o in s.objects if o.type=='MESH' and is_static(o) and o.name.startswith(STARTS)]
    objs.sort(key=lambda ob:ob.name)
    charts={};receivers={};polys={}
    for ob in objs:
        ob.data=ob.data.copy()
        verts=[ob.matrix_world@v.co for v in ob.data.vertices]
        normal_ws=ob.matrix_world.to_3x3().inverted().transposed()
        rec={'name':ob.name,'instance':ids(ob)[0],'center':[round((min(v[k] for v in verts)+max(v[k] for v in verts))*.5,6) for k in range(3)],'charts':{}}
        receivers[ob.name]=rec
        faces=[]
        for poly in ob.data.polygons:
            g=group(normal_ws@poly.normal)
            key=(ob.name,g);uv_axes=AXES[g//2]
            coords=[(verts[i][uv_axes[0]],verts[i][uv_axes[1]]) for i in poly.vertices]
            faces.append((poly.index,g,coords))
            if key not in charts:charts[key]=[math.inf,math.inf,-math.inf,-math.inf]
            c=charts[key]
            for u,v in coords:
                c[0]=min(c[0],u);c[1]=min(c[1],v);c[2]=max(c[2],u);c[3]=max(c[3],v)
        polys[ob.name]=faces
    density=62
    while True:
        rects={key:(max(3,math.ceil((c[2]-c[0])*density))+2*PAD,max(3,math.ceil((c[3]-c[1])*density))+2*PAD) for key,c in charts.items()}
        rects=sorted(rects.items(),key=lambda item:(-item[1][1],-item[1][0]))
        x,y,row=0,0,0
        for key,(w,h) in rects:
            if x+w>SIZE:x=0;y+=row;row=0
            if y+h>SIZE:break
            chart=charts[key];name,g=key
            receivers[name]['charts'][g]=[round(v,7) for v in [*chart,x+PAD+.5,y+PAD+.5,w-2*PAD-1,h-2*PAD-1]]
            x+=w;row=max(row,h)
        else:break
        density-=2
        if density<12:raise RuntimeError('cannot pack atlas')
    im=bpy.data.images.new('R08 room indirect FLOAT',SIZE,SIZE,float_buffer=True)
    im.colorspace_settings.name='Non-Color'
    bpy.ops.object.select_all(action='DESELECT')
    initialized=set()
    for ob in objs:
        uv=ob.data.uv_layers.new(name='R08_BAKE')
        for p,g,coords in polys[ob.name]:
            u0,v0,u1,v1,x,y,w,h=receivers[ob.name]['charts'][g]
            for li,(u,v) in zip(ob.data.polygons[p].loop_indices,coords):
                uv.data[li].uv=((x+w*(u-u0)/max(1e-8,u1-u0))/SIZE,(y+h*(v-v0)/max(1e-8,v1-v0))/SIZE)
        ob.hide_set(False);ob.select_set(True)
        for mat in ob.data.materials:
            if not mat or mat in initialized:continue
            initialized.add(mat)
            mat.use_nodes=True
            node=mat.node_tree.nodes.new('ShaderNodeTexImage');node.image=im;mat.node_tree.nodes.active=node
    # Blender clears per bake; all receiver objects share the image and are selected in one call.
    bpy.context.view_layer.objects.active=objs[0]
    bpy.ops.object.join()
    s.render.engine='CYCLES';s.render.bake.margin=3;s.render.bake.margin_type='EXTEND'
    s.cycles.samples=64;s.cycles.use_denoising=False;s.cycles.use_adaptive_sampling=False
    manifest={'size':SIZE,'densityPixelsPerMetre':density,'pass':'Cycles DIFFUSE, INDIRECT only, no albedo','uvChannel':2,
      'basis':'Blender world: x = Three x, y = -Three z, z = Three y','colorScale':1,'objects':list(receivers.values())}
    out=HERE/'baked'
    (out/'surfaces.json').write_text(json.dumps(manifest,separators=(',',':')))
    print('R08 BAKING',len(objs),'objects',len(charts),'charts at',density,'pixels per meter',flush=True)
    bpy.ops.object.bake(type='DIFFUSE',pass_filter={'INDIRECT'},uv_layer='R08_BAKE',margin=3,margin_type='EXTEND',use_clear=True)
    values=np.empty(4*SIZE*SIZE,dtype='f');im.pixels.foreach_get(values)
    rgb=values.reshape(SIZE,SIZE,4)[:,:,:3]
    np.save('/tmp/r08-indirect-linear.npy',rgb)
    from filter_atlas import filter_charts,smooth_large_receivers
    rgb=smooth_large_receivers(filter_charts(rgb,manifest,PAD),manifest,PAD)
    manifest['denoise']='per-chart, 5x5 scene-linear bilateral; 19x19 edge-aware smoothing on broad architectural planes; four guard texels'
    scale=max(.125,float(np.quantile(rgb.max(axis=2),.99999)))
    scale=math.ceil(scale*32)/32
    manifest['colorScale']=scale
    (out/'surfaces.json').write_text(json.dumps(manifest,separators=(',',':')))
    # Save manually as 8-bit sRGB to preserve linear scale across Blender and browser.
    rgba=np.clip(rgb/scale,0,1)
    srgb=np.where(rgba<=.0031308,12.92*rgba,1.055*rgba**(1/2.4)-.055)
    import struct,zlib
    def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data))
    pixels=np.uint8(np.rint(srgb*255))[::-1]
    png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',SIZE,SIZE,8,2,0,0,0))+chunk(b'sRGB',b'\x00')+chunk(b'IDAT',zlib.compress(b''.join(b'\x00'+row.tobytes() for row in pixels),7))+chunk(b'IEND',b'')
    (out/'indirect.png').write_bytes(png)
    print('R08 RAW',rgb.min(),rgb.max(),np.quantile(rgb,[.1,.5,.8,.95,.99]),'scale',scale,flush=True)
if __name__=='__main__':run()
