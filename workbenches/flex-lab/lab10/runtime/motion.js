// Standard glTF clips hold local TRS; per-instance state describes which physical action can follow.
import { AnimationMixer, LoopOnce, PropertyBinding } from 'three';

export function createMotionPlayer({ dirty, changed, event, permit, resolveTransfer, identify }) {
  const roots = new WeakMap();
  const running = new Map();
  function register(gl, assetId) {
    gl.scene.traverse(object => {
      const spec = object.userData.fdt_module_motion;
      if (spec?.schemaVersion !== 1 || !Array.isArray(spec.actions)) return;
      const id = spec.assetId || (object === gl.scene ? assetId : identify(object,assetId));
      roots.set(object, {object, assetId:id, spec, state:{...spec.initialState},
        clips:new Map(gl.animations.map(clip => [clip.name,clip]))});
    });
  }
  function nearest(object) {
    for (let node=object;node;node=node.parent) if (roots.has(node)) return roots.get(node);
    return null;
  }
  function scope(object) {
    if (!object) return null;
    if (roots.has(object)) return roots.get(object);
    let result=null;
    object.traverse(node=>{if (!result && roots.has(node)) result=roots.get(node);});
    return result;
  }
  function available(record, action) {
    return !!record && !running.has(record) &&
      Object.entries(action.requires || {}).every(([key,value])=>record.state[key] === value);
  }
  function finish(record, commit) {
    const job=running.get(record);
    if (!job) return;
    running.delete(record);
    if (job.mixer) {
      // Uncache restores the reference pose. Reapply only the held channels, so an
      // independent latch or a mounted child keeps its completed transform.
      const held=job.bindings.map(item=>{
        const value=new Float32Array(item.size);
        item.binding.getValue(value,0);
        return value;
      });
      job.mixer.stopAllAction();
      job.mixer.uncacheRoot(record.object);
      if (commit && job.action.holdLast) {
        job.bindings.forEach((item,i)=>item.binding.setValue(held[i],0));
      }
      job.bindings.forEach(item=>item.binding.unbind());
    }
    if (job.transfer) job.transfer.finish(commit);
    if (commit) Object.assign(record.state,job.action.sets);
    event(record,job.action,commit?'finish':'cancel');
    changed(record);
  }
  function start(record,actionId,speed=1) {
    const action=record?.spec.actions.find(a=>a.id===actionId);
    if (!action || !available(record,action)) throw Error('当前机构状态无法执行此动作');
    const result=permit(record,action);
    if (result && result.ok===false) throw Error(result.reason || '该操作需要先完成上一步');
    const job={action,start:performance.now(),speed,bindings:[],duration:0};
    if (action.clip) {
      const clip=record.clips.get(action.clip);
      if (!clip) throw Error('此实体缺少对应的动画片段');
      job.duration=clip.duration;
      job.mixer=new AnimationMixer(record.object);
      for (const track of clip.tracks) {
        const binding=PropertyBinding.create(record.object,track.name);
        binding.bind();
        job.bindings.push({binding,size:track.getValueSize()});
      }
      const player=job.mixer.clipAction(clip);
      player.setLoop(LoopOnce,1);player.clampWhenFinished=true;player.play();
    } else if (action.transfer) {
      job.transfer=resolveTransfer(record,action);
      job.duration=job.transfer.duration;
    } else if (!action.stateOnly) throw Error('动作缺少可执行的数据');
    running.set(record,job);
    event(record,action,'start');
    if (!job.duration) finish(record,true);
    changed(record);
    dirty();
  }
  function tick(now,world) {
    let shadow=false;
    for (const [record,job] of running) {
      let top=record.object;while(top.parent) top=top.parent;
      if (!top.isScene || (job.transfer?.valid && !job.transfer.valid())) {finish(record,false);continue;}
      const time=Math.min(job.duration,Math.max(0,(now-job.start)*job.speed/1000));
      job.mixer?.setTime(time);
      job.transfer?.sample(time/job.duration);
      if (top===world) shadow=true;
      if (time>=job.duration) finish(record,true);
    }
    return shadow;
  }
  return {register,scope,nearest,available,start,tick,active:()=>running.size>0,busy:record=>running.has(record)};
}
