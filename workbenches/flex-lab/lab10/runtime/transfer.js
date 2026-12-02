// Transfer previews use the real accessory and its seating anchor. Clearance is a display parameter.
import { Box3, Matrix4, Quaternion, Vector3 } from 'three';

export function anchor(root,name) {
  if (!root || !name) return null;
  let found=root.getObjectByName(name);
  if (!found) root.traverse(node=>{if(!found && node.userData.fdt_source_node_name===name)found=node;});
  return found;
}
function surfacePose(payload,mate,destination) {
  payload.updateWorldMatrix(true,true);
  destination.updateWorldMatrix(true,false);
  payload.parent.updateWorldMatrix(true,false);
  const mating=new Matrix4().copy(payload.matrixWorld).invert().multiply(mate.matrixWorld);
  return new Matrix4().copy(payload.parent.matrixWorld).invert()
    .multiply(destination.matrixWorld).multiply(mating.invert());
}
export function align(payload,mate,seat) {
  surfacePose(payload,mate,seat).decompose(payload.position,payload.quaternion,payload.scale);
  payload.updateMatrixWorld(true);
}
export function transferPreview(payload,mate,source,target,commit) {
  if (!payload?.parent || !mate || !source || !target) throw Error('需要匹配的载具和两个停靠位置');
  mate.updateWorldMatrix(true,false);source.updateWorldMatrix(true,false);
  const point=new Vector3(),expected=new Vector3();
  mate.getWorldPosition(point);source.getWorldPosition(expected);
  if (point.distanceTo(expected)>.003) throw Error('载具尚未就位，请选择与当前停靠位一致的方向');
  const pos=payload.position.clone(), rot=payload.quaternion.clone(), scale=payload.scale.clone();
  const end=new Vector3(), endRot=new Quaternion(), endScale=new Vector3();
  surfacePose(payload,mate,target).decompose(end,endRot,endScale);
  const height=new Box3().setFromObject(payload).getSize(new Vector3()).y;
  const lift=Math.max(.036,Math.min(.12,height+.018));
  const delta=payload.parent.worldToLocal(expected.clone().add(new Vector3(0,lift,0)))
    .sub(payload.parent.worldToLocal(expected.clone()));
  const smooth=t=>t*t*(3-2*t);
  function sample(t) {
    const across=smooth(Math.max(0,Math.min(1,(t-.25)/.5)));
    const up=smooth(Math.max(0,Math.min(1,Math.min(t,1-t)*4)));
    payload.position.lerpVectors(pos,end,across).addScaledVector(delta,up);
    payload.quaternion.slerpQuaternions(rot,endRot,across);
    payload.scale.lerpVectors(scale,endScale,across);
    payload.updateMatrixWorld(true);
  }
  return {duration:2.2,sample,finish(ok){sample(ok?1:0);if(ok)commit?.();}};
}
