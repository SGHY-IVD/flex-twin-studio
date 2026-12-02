import * as T from 'three';
import {HDRLoader} from 'three/addons/loaders/HDRLoader.js';
const environmentFilters = new WeakMap();
export function environment(renderer,bytes){
 const hdr=new HDRLoader().parse(bytes);const tex=new T.DataTexture(hdr.data,hdr.width,hdr.height,T.RGBAFormat,hdr.type);
 tex.mapping=T.EquirectangularReflectionMapping;tex.colorSpace=T.LinearSRGBColorSpace;tex.flipY=true;tex.needsUpdate=true;
 let filter=environmentFilters.get(renderer);
 if(!filter){filter=new T.PMREMGenerator(renderer);environmentFilters.set(renderer,filter);}
 try{return filter.fromEquirectangular(tex);}finally{tex.dispose();}
}
export function prepare(root){
 root.traverse(o=>{
  if(!o.isMesh)return;
  const materials=Array.isArray(o.material)?o.material:[o.material];const pane=materials.some(m=>m.transmission>.6);
  let arch=false;for(let p=o;p;p=p.parent){if(['architecture'].includes(p.userData.fdt_category)){arch=true;break;}}
  o.castShadow=!pane&&!arch&&!materials.some(m=>/TIP_PP|WELL_PP/.test(m.name)||m.transparent);
  o.receiveShadow=!pane&&!materials.some(m=>/TIP_PP/.test(m.name));o.frustumCulled=true;
 });return root;
}
export function sceneBounds(root){
 root.updateWorldMatrix(true,true);const box=new T.Box3(),temp=new T.Box3();
 root.traverseVisible(o=>{if(!o.isMesh||!o.geometry)return;const g=o.isInstancedMesh?o:o.geometry;if(!g.boundingBox)g.computeBoundingBox();temp.copy(g.boundingBox).applyMatrix4(o.matrixWorld);box.union(temp);});
 return box;
}
export function disposeObject(root){const materials=new Set(),geo=new Set(),tex=new Set();
 root.traverse(o=>{if(o.isMesh||o.isLineSegments){if(o.isInstancedMesh)o.dispose();geo.add(o.geometry);for(const m of (Array.isArray(o.material)?o.material:[o.material])){if(!m)continue;materials.add(m);for(const v of Object.values(m))if(v?.isTexture&&!v.isRenderTargetTexture)tex.add(v);}}});
 for(const g of geo)g.dispose();for(const m of materials)m.dispose();for(const t of tex){t.dispose();t.source?.data?.close?.();}
}
// A full rack repeats the same 96 stable tip meshes. Batch only these shells;
// retain the source objects, physical well anchors and editable exported GLB.
export function batchTipRack(group){
 group.updateWorldMatrix(true,true);const inverse=group.matrixWorld.clone().invert(),sets=new Map();
 group.traverseVisible(o=>{if(!o.isMesh||o.isInstancedMesh||o.children.length||Array.isArray(o.material)||o.material.name!=='MAT_TIP_PP_R07')return;const key=o.geometry.uuid+o.material.uuid;const rows=sets.get(key)||[];rows.push(o);sets.set(key,rows);});
 let saved=0;
 for(const rows of sets.values()){if(rows.length<8)continue;const first=rows[0],batch=new T.InstancedMesh(first.geometry,first.material,rows.length);batch.name='R07_TIP_SHELL_INSTANCES';batch.castShadow=first.castShadow;batch.receiveShadow=first.receiveShadow;
  const m=new T.Matrix4();rows.forEach((o,i)=>{batch.setMatrixAt(i,m.multiplyMatrices(inverse,o.matrixWorld));o.visible=false;});
  batch.instanceMatrix.needsUpdate=true;batch.computeBoundingBox();batch.computeBoundingSphere();group.add(batch);saved+=rows.length-1;
 }return saved;
}
