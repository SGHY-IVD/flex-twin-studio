import profiles from './profiles.json';
export {profiles};

const labels = {
  idle:'待机', busy:'忙碌', success:'操作完成 · 双闪', running:'运行', complete:'运行完成', paused:'暂停',
  softwareError:'软件错误', recovery:'错误恢复', emergency:'物理故障 · 三闪',off:'熄灯',
  heating:'升温', hot:'高温保持', cooling:'降温', cold:'低温保持', error:'故障', hotError:'高温故障',
  selfTest:'上电自检', plate:'有孔板', read450:'读数 · 蓝', read562:'读数 · 绿', read600:'读数 · 橙',
  read650:'读数 · 红',attention:'需要处理', fanOn:'开启过滤风扇',fanOff:'关闭过滤风扇',
  uvOn:'启动 UV 演示',uvOff:'结束 UV 演示',on:'开启工作灯'
};
export function choices(kind) {
  let keys;
  if(kind==='hepa') keys=['uvOn','uvOff','fanOn','fanOff'];
  else if(kind==='chamber') keys=['on','off'];
  else keys=Object.keys(profiles[kind] || {});
  return keys.map(id=>({id,label:kind==='chamber' && id==='off'?'关闭工作灯':labels[id] || id}));
}

// Durations and display colour values are visual approximations. The order and
// number of flashes come from the individual manuals.
export function sample(pattern, ms) {
  let [colour,shape,second] = pattern;
  let level=1.5, active=true, complete=false;
  const pulse=(period)=>.22+.78*(.5+.5*Math.cos(2*Math.PI*ms/period));
  switch(shape) {
    case 'pulse': level*=pulse(1900); break;
    case 'once': level*=pulse(1450); complete=ms>=1450; break;
    case 'twice': level*=(Math.floor(ms/180)%2===0?1:.045); complete=ms>=720; break;
    case 'triple': level*=([0,2,4].includes(Math.floor((ms%1700)/165))?1:.045); break;
    case 'blink': level*=(ms%800<400?1:.045); break;
    case 'alternate': {
      const index=Math.floor(ms/850); colour=index%2?second:colour;
      level*=.28+.72*Math.sin(Math.PI*(ms%850)/850); break;
    }
    default: active=false;
  }
  return {colour,level:colour==='#000000'?0:level,active,complete};
}
