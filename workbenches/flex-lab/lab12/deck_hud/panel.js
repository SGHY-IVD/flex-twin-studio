import {Box3, BufferGeometry, DynamicDrawUsage, Float32BufferAttribute, LineBasicMaterial, LineSegments, Vector3} from 'three';

const byId = id => document.getElementById(id);
const portNames = {work:'承载面', dock:'停靠位', 'lid-seat':'灯盖座', manifold:'歧管', plate:'孔板位', lid:'盖座'};
const slotNames = {TOP:'机身顶部', HEAD:'移液头挂座'};

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function kindOf(asset) {
  if (asset.role === 'module') return 'module';
  if (asset.family === 'vacuum') return 'accessory';
  if (['payload','tiprack','tip','labware'].includes(asset.role) || asset.id.includes('/flex_empty_tiprack_')) return 'labware';
  return 'accessory';
}

function footprint(world, host, redraw) {
  const geometry = new BufferGeometry();
  const positions = new Float32BufferAttribute(new Float32Array(48),3).setUsage(DynamicDrawUsage);
  geometry.setAttribute('position',positions);
  const ink = new LineBasicMaterial({color:0x7af5bb,depthTest:false,depthWrite:false,toneMapped:false});
  const outline = new LineSegments(geometry,ink);
  outline.visible = false;
  outline.renderOrder = 505;
  outline.frustumCulled = false;
  world.add(outline);
  const tiles = new Map();
  host.traverse(node=>{
    const match = /^tile_([0-2])_([0-3])$/.exec(node.userData.fdt_instance_id || '');
    if (match) tiles.set('DCBA'[Number(match[2])] + (Number(match[1])+1),node);
  });
  return (slots, record, port, anchor, occupied) => {
    const box = new Box3();
    if (record && port) {
      const named = record.object.getObjectByName('WELL_'+port+'_TOP_ANCHOR') ||
        (anchor?.targetAnchor && record.object.getObjectByName(anchor.targetAnchor));
      if (named) {
        box.setFromCenterAndSize(named.getWorldPosition(new Vector3()),new Vector3(.018,.001,.018));
      } else if (occupied) {
        box.setFromObject(occupied.animationRoot || occupied.object);
        box.max.y=box.min.y;
      } else if (anchor?.offset) {
        const [x,y,z]=anchor.offset;
        const center=record.object.localToWorld(new Vector3(x/1000,z/1000,-y/1000));
        box.setFromCenterAndSize(center,new Vector3(.026,.001,.026));
      } else {
        box.setFromObject(record.animationRoot || record.object);
      }
    } else {
      for (const slot of slots) {
        const tile = tiles.get(slot);
        if (tile) box.union(new Box3().setFromObject(tile));
      }
      if (box.isEmpty() && record) box.setFromObject(record.animationRoot || record.object);
    }
    outline.visible = !box.isEmpty();
    if (outline.visible) {
      const p = [], y=box.max.y+.002, width=box.max.x-box.min.x, depth=box.max.z-box.min.z;
      for (const x of [box.min.x,box.max.x]) for (const z of [box.min.z,box.max.z]) {
        p.push(x+(x===box.min.x?1:-1)*width*.22,y,z, x,y,z,
               x,y,z, x,y,z+(z===box.min.z?1:-1)*depth*.22);
      }
      positions.array.set(p);positions.needsUpdate=true;
    }
    redraw();
  };
}

export function installDeckHud({assembly, world, lookup, thumbs, redraw, getMode, transact}) {
  const dialog=byId('deckHud'), openButton=byId('deckHudOpen'), targetSelect=byId('dhTarget');
  const slots=byId('dhGrid'), extra=byId('dhAux'), list=byId('dhChoices'), applyButton=byId('dhApply');
  const removeButton=byId('dhRemove'), status=byId('dhStatus'), confirmBox=byId('dhConfirmBox');
  const regions=byId('dhRegions'), nativeRegions=byId('regions');
  const categories = [...dialog.querySelectorAll('[data-kind]')];
  const mark = footprint(world,assembly.host,redraw);
  const title = assetId => lookup.get(assetId)?.title || assetId;
  let slot='A1', context='slot', selectedKind='', choices=[], choice=null, current=null;
  let contexts=new Map(), buttons=new Map(), busy=false, pending=null;
  const message = (text='',error=false) => {status.textContent=text;status.classList.toggle('error',error);};
  const optionKey=(id,port)=>'@'+id+':'+port;
  const rowFor=id=>id && assembly.list().find(r=>r.id===id);
  const selectedContext=()=>contexts.get(context);
  function syncRegions() { regions.setAttribute('aria-pressed',nativeRegions.getAttribute('aria-pressed') || 'false'); }
  regions.onclick=()=>{nativeRegions.click();syncRegions();};

  function showChoice(next) {
    choice=next;
    const target=selectedContext(), proposed=choice?.occupied || current?.occupied || [slot];
    for (const [slotId,button] of buttons) button.classList.toggle('dh-span',proposed.length>1 && proposed.includes(slotId));
    if (target) {
      const parent=target.parentId?rowFor(target.parentId):null;
      const anchor=parent && choice && !choice.replaceId ? assembly.options(choice.assetId).find(o=>o.id===choice.targetId)?.policy : null;
      mark(proposed,parent || current,target.port,anchor,current);
    }
    for (const button of list.querySelectorAll('[data-candidate]')) {
      button.setAttribute('aria-pressed',String(button.dataset.candidate===choice?.assetId));
    }
    applyButton.textContent=choice?.replaceId?'替换':'装入';
    applyButton.disabled=busy || !choice;
  }

  function drawChoices(prefer='') {
    const available = choices.filter(c=>kindOf(lookup.get(c.assetId))===selectedKind);
    for (const tab of categories) {
      tab.hidden=!choices.some(c=>kindOf(lookup.get(c.assetId))===tab.dataset.kind);
      tab.setAttribute('aria-pressed',String(selectedKind===tab.dataset.kind));
    }
    byId('dhCount').textContent=available.length ? available.length+' 件' : '';
    list.replaceChildren();
    if (!available.length) list.append(element('p','此位置没有兼容候选。','dh-empty'));
    for (const row of available) {
      const button=element('button');button.type='button';button.dataset.candidate=row.assetId;
      if(thumbs[row.assetId]){const img=element('img');img.src=thumbs[row.assetId];img.alt='';button.append(img);}
      const label=title(row.assetId);
      button.append(element('span',label));
      button.title=label+(row.occupied?.length>1?' · 占用 '+row.occupied.join('、'):'');
      button.onclick=()=>{showChoice(row);message(row.occupied?.length>1?'占用 '+row.occupied.join('、'):'');};
      list.append(button);
    }
    showChoice(available.find(c=>c.assetId===prefer) || available[0] || null);
    list.scrollTop=0;
  }

  function refreshTarget() {
    const target=selectedContext(), rootSlot=assembly.deckSlots().find(s=>s.id===slot);
    if (!target || !rootSlot) return;
    current=rowFor(target.occupantId);
    const parent=rowFor(target.parentId), carrier=byId('dhCarrier');
    carrier.hidden=!parent;
    carrier.textContent=parent?'承载件 · '+title(parent.assetId):'';
    byId('dhCurrent').textContent=current?title(current.assetId):'空位';
    removeButton.hidden=!current;
    choices=assembly.choicesFor(target.parentId?{parentId:target.parentId,port:target.port}:{slot})
      .filter(c=>lookup.has(c.assetId));
    const kinds=new Set(choices.map(c=>kindOf(lookup.get(c.assetId))));
    if (!kinds.has(selectedKind)) {
      const order=target.parentId?['labware','accessory','module']:['module','labware','accessory'];
      selectedKind=order.find(k=>kinds.has(k)) || '';
    }
    drawChoices(choice?.assetId);
  }

  function refresh(desired=context) {
    const rows=assembly.list(), deck=assembly.deckSlots();
    const selected=deck.find(s=>s.id===slot) || deck[0];
    slot=selected.id;
    for (const s of deck) {
      const node=buttons.get(s.id), item=rows.find(r=>r.id===s.occupantId);
      node.classList.toggle('occupied',Boolean(item));
      node.setAttribute('aria-pressed',String(slot===s.id));
      const label=(slotNames[s.id]||s.id)+' · '+(item?title(item.assetId):'空位');
      node.setAttribute('aria-label',label);node.title=label;
    }
    contexts=new Map();
    targetSelect.replaceChildren();
    contexts.set('slot',{occupantId:selected.occupantId});
    const alias=selected.id!==selected.anchorSlot?'（锚位 '+selected.anchorSlot+'）':'';
    targetSelect.add(new Option((slotNames[slot] || slot+' 甲板')+alias,'slot'));
    for (const row of rows.filter(r=>r.slot===selected.anchorSlot)) {
      const ports=assembly.ports(row.id);
      if (!ports.length) continue;
      const group=element('optgroup');group.label=title(row.assetId);
      for (const p of ports) {
        const key=optionKey(row.id,p.port);
        contexts.set(key,{...p,parentId:row.id});
        const child=rows.find(r=>r.id===p.occupantId);
        const portName=portNames[p.label] || p.label || p.port;
        const isWell=/^[A-H](?:[1-9]|1[0-2])$/.test(p.port);
        const label=(isWell?'孔 '+p.port:portName)+(child?' · '+title(child.assetId):' · 空位');
        group.append(new Option(label,key));
      }
      targetSelect.append(group);
    }
    context=contexts.has(desired)?desired:'slot';
    targetSelect.value=context;
    refreshTarget();
  }

  function drawMap() {
    for (const s of [...assembly.deckSlots()].sort((a,b)=>a.id.localeCompare(b.id))) {
      const node=element('button',slotNames[s.id] || s.id);node.type='button';node.dataset.slot=s.id;
      (/^[A-D][1-3]$/.test(s.id)?slots:extra).append(node);buttons.set(s.id,node);
      node.onclick=()=>{slot=s.id;selectedKind='';choice=null;refresh('slot');message();};
    }
  }
  for (const tab of categories) tab.onclick=()=>{selectedKind=tab.dataset.kind;message();drawChoices();};
  targetSelect.onchange=()=>{context=targetSelect.value;selectedKind='';choice=null;refreshTarget();message();};

  function setLocked(locked) {
    for (const selector of ['.dh-work','.dh-catalog','.dh-footer']) dialog.querySelector(selector).inert=locked;
    dialog.setAttribute('aria-busy',String(busy));
    byId('dhClose').disabled=busy;
    regions.disabled=busy;
    byId('dhConfirm').disabled=busy;
    byId('dhCancel').disabled=busy;
  }

  function clearConfirmation() {
    pending=null;confirmBox.hidden=true;setLocked(busy);
  }

  async function commit(command) {
    if (busy) return;
    busy=true;setLocked(true);message('正在更新甲板…');
    try {
      const confirmation={removeChildren:command.children.map(r=>r.id),token:command.token};
      const result=await transact(()=>{
        if (command.remove) return assembly.removeConfirmed(command.oldId,confirmation);
        if (command.oldId) return assembly.replace(command.oldId,command.assetId,confirmation);
        return assembly.mount(command.assetId,command.targetId);
      });
      clearConfirmation();
      selectedKind='';choice=null;
      let next=context;
      if (result?.id) {
        const port=assembly.ports(result.id).find(p=>!p.occupantId);
        if (port) next=optionKey(result.id,port.port);
        window.dispatchEvent(new CustomEvent('flex:deck-installed',{detail:{id:result.id}}));
      }
      refresh(next);
      message((command.remove?'已移除 ':command.oldId?'已替换为 ':'已装入 ')+title(command.assetId));
    } catch(e) {
      clearConfirmation();refresh(context);message(e?.message || '装配未完成，请重试。',true);
    } finally {
      busy=false;setLocked(false);showChoice(choice);targetSelect.focus({preventScroll:true});
    }
  }

  function perform(remove=false) {
    if (busy || pending || (remove?!current:!choice)) return;
    const oldId=remove?current.id:choice.replaceId;
    let impact;
    try {impact=oldId?assembly.impact(oldId):null;}
    catch(e){refresh(context);message(e.message,true);return;}
    const command={remove,oldId,assetId:remove?current.assetId:choice.assetId,targetId:choice?.targetId,token:impact?.token,children:impact?.children || []};
    if (!remove && !command.children.length) {void commit(command);return;}
    pending=command;
    byId('dhConfirmTitle').textContent=remove?'移除当前部件？':'替换当前部件？';
    byId('dhConfirmText').textContent=remove?'从 '+slot+' 移除 '+title(impact.assetId)+'。':
      '将 '+title(impact.assetId)+' 替换为 '+title(command.assetId)+'。';
    const effects=byId('dhEffects');effects.replaceChildren();
    for(const child of command.children)effects.append(element('li','同时取下 '+title(child.assetId)));
    effects.hidden=!command.children.length;
    byId('dhConfirm').textContent=remove?'确认移除':'确认替换';
    confirmBox.hidden=false;setLocked(true);byId('dhCancel').focus();
  }
  applyButton.onclick=()=>perform();
  removeButton.onclick=()=>perform(true);
  byId('dhConfirm').onclick=()=>{if(pending)void commit(pending);};
  byId('dhCancel').onclick=()=>{clearConfirmation();message('已取消');(choice?applyButton:targetSelect).focus();};

  function open() {
    if(getMode()!=='walk' || dialog.open) return;
    const controls=window.flexWalkControls;
    if(!controls) return;
    const target=controls.target();
    const owner=target?.entry || (target?.object && assembly.owner(target.object));
    const hit=owner?.parentId?optionKey(owner.parentId,owner.port):'slot';
    if(owner?.slot)slot=owner.slot;
    controls.suspend();
    document.body.classList.add('deck-editing');
    if(!buttons.size)drawMap();
    selectedKind='';choice=null;refresh(owner?hit:'slot');message();syncRegions();
    dialog.showModal();buttons.get(slot)?.focus({preventScroll:true});
  }
  function close() {
    if(!dialog.open || busy) return;
    clearConfirmation();dialog.close();document.body.classList.remove('deck-editing');mark([],null,null);
    window.flexWalkControls?.resume({capture:false});
    openButton.focus({preventScroll:true});
  }
  openButton.onclick=open;
  byId('dhClose').onclick=close;
  dialog.addEventListener('cancel',event=>{event.preventDefault();if(pending && !busy)byId('dhCancel').click();else close();});
  window.addEventListener('keydown',event=>{
    if(event.repeat || event.altKey || event.ctrlKey || event.metaKey || event.isComposing) return;
    if(getMode()==='walk' && event.code==='KeyF' && !event.target?.matches?.('input,textarea,[contenteditable=true]')) {
      event.preventDefault();event.stopImmediatePropagation();dialog.open?close():open();return;
    }
    if(!dialog.open)return;
    if(event.code==='Tab') {
      const focusables=[...dialog.querySelectorAll('button:not(:disabled), select:not(:disabled)')]
        .filter(node=>node.getClientRects().length && !node.closest('[inert]'));
      const first=focusables[0],last=focusables[focusables.length-1];
      if (first && ((!event.shiftKey && document.activeElement===last) ||
                    (event.shiftKey && document.activeElement===first))) {
        event.preventDefault();(event.shiftKey?last:first).focus();
      }
      return;
    }
    if(event.code==='Escape') {
      event.preventDefault();event.stopImmediatePropagation();if(pending && !busy)byId('dhCancel').click();else close();
    } else if(['KeyW','KeyA','KeyS','KeyD','KeyE','KeyQ','KeyL'].includes(event.code)) {
      event.stopImmediatePropagation();
    }
  },true);
  return {open,close};
}
