"""Use nearest accepted hardware finish by part role, never blanket darkening."""
from copy import deepcopy
import json
from pathlib import Path
def assignments():
 out={}
 def add(ref,parts):
  for name,part in parts:out[(name,part)]=ref
 add(('Heater-Shaker GEN1','R12_CADDY_SOCKET_HEAD_STEEL'),[(k,0) for k in (
     'TC2_B1_DECK_SOCKET_HEAD_LEFT','TC2_B1_DECK_SOCKET_HEAD_RIGHT','TC17_CLAMP_DRIVE_PIVOT_1','TC17_CLAMP_DRIVE_PIVOT_2')])
 add(('Temperature GEN2','R125_CADDY_FASTENER_STEEL'),[(k,0) for k in ('TC16_CADDY_UPPER_STANDOFF_SCREWS','TC16_CADDY_LOWER_STANDOFF_SCREWS')])
 add(('Heater-Shaker GEN1','HS3_BLACKENED_FASTENER_STEEL'),[
     ('TC4_CADDY_CABLE_BRACKET_HANGER',0),('TC14_BOTTOM_FRAME_SCREWS',0),('TC14_DUCT_TOP_MOUNTS',2),
     ('R125_TC_FIXED_REAR_GUARD',2),('UNDERSIDE_FOOT_MESH',2),('TC3_PROUD_POWER_RECEPTACLE',6),
     ('CHAMBER_SURROUND_MESH',2),('THERMAL_BLOCK_96_CAVITIES_MESH',3)])
 add(('Magnetic Block GEN1','MAG1_BLACK_TAMPER_FOIL'),[(k,0) for k in ('TC1_TAMPER_FRONT_CORNER','TC1_TAMPER_REAR_CORNER')])
 add(('Magnetic Block GEN1','MAG2_TAMPER_LAMINATE_EDGE'),[(k,1) for k in ('TC1_TAMPER_FRONT_CORNER','TC1_TAMPER_REAR_CORNER')])
 add(('Temperature GEN2','SERIAL_BARCODE_LABEL'),[('TC1_SERIAL_SAMPLE',0)])
 add(('Temperature GEN2','SERIAL_BARCODE_LABEL_CUT_EDGE'),[('TC1_SERIAL_SAMPLE',1)])
 return out
def accepted():
 return json.loads(Path(__file__).with_name('finish-reference.json').read_text())
def apply(d,by):
 mats=d['materials'];cache={}
 sources=accepted()
 for (name,i),(family,key) in assignments().items():
  node=d['nodes'][by[name]];p=d['meshes'][node['mesh']]['primitives'][i]
  before=mats[p['material']]
  canonical=sources[family]['materials'][key]
  previous=before['pbrMetallicRoughness'];tex=previous.get('baseColorTexture')
  ck=(family,key,tex.get('index') if tex else None)
  if ck not in cache:
   a=deepcopy(before);a['name']=key
   a['pbrMetallicRoughness']=deepcopy(canonical['pbrMetallicRoughness'])
   a['pbrMetallicRoughness'].pop('baseColorTexture',None)
   if tex:a['pbrMetallicRoughness']['baseColorTexture']=tex
   a.setdefault('extras',{}).update(canonical.get('extras',{}))
   if name.startswith('TC1_TAMPER') or name=='TC1_SERIAL_SAMPLE':
    a['extras']['fdt_material_token']='flex.surface.print'
   a['extras']['fdt_finish_reference']=family+' / '+key
   cache[ck]=len(mats);mats.append(a)
  p['material']=cache[ck]
