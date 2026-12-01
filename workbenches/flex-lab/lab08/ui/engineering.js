// Keep placement-region overlays on a separate camera layer. Solid model surfaces stay available for normal picking.
import {EdgesGeometry, LineBasicMaterial, LineSegments} from 'three';

export const regionLayer=3;

export async function addRegionOutlines(gltf) {
  const regions=[];
  gltf.scene.traverse(node=>{
    if(Number.isInteger(node.userData.fdt_overlay_mesh))regions.push(node);
  });
  await Promise.all(regions.map(async node=>{
    const original=await gltf.parser.getDependency('mesh',node.userData.fdt_overlay_mesh);
    original.updateMatrixWorld(true);
    const inverseParent=original.matrixWorld.clone().invert();
    original.traverse(part=>{
      if (!part.isMesh) return;
      const edges=new EdgesGeometry(part.geometry);
      edges.applyMatrix4(inverseParent.clone().multiply(part.matrixWorld));
      const lines=new LineSegments(edges,new LineBasicMaterial({color:0x32dbed,depthTest:false,depthWrite:false,toneMapped:false}));
      lines.name='Engineering region outline';
      lines.layers.set(regionLayer);
      lines.renderOrder=1000;
      node.add(lines);
    });
  }));
}
