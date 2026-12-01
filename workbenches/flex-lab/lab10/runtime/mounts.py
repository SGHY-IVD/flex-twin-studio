"""Extend a staged workbench's mounting graph with part-local moving supports and docking ports."""
import json
from pathlib import Path


READER = "R03/modules/absorbance_reader_v1"
READER_LID = "R03/modules/opentrons_flex_lid_absorbance_plate_reader_module"
STACKER = "R03/stacker/flex_stacker_gen1"
THERMOCYCLER = "R03/modules/flex_thermocycler_module_v2"
SHUTTLE_PLATES = (
    "R04/core/nest_96_wellplate_100ul_pcr_full_skirt",
    "R04/core/nest_96_wellplate_200ul_flat",
    "R04/core/nest_96_wellplate_2ml_deep",
    "R04/core/opentrons_96_wellplate_200ul_pcr_full_skirt",
)


def extend_links(data):
    links = data["links"]

    def dual_port(parent, child, group, anchor, mate, port, label, endpoint):
        old_dock, = links[parent][child]
        old_dock.update(legacyDefault=True, targetAnchor=anchor, payloadAnchor=mate, exclusiveGroup=group)
        links[parent][child].append({"port": port, "label": label, "targetAnchor": endpoint,
                                     "payloadAnchor": mate, "exclusiveGroup": group})

    dual_port(READER, READER_LID, "reader-illuminator", "LID_DOCK_ORIGIN_ANCHOR", "LID_SEATING_ORIGIN_ANCHOR",
              "lid-seat", "检测位 · 灯盖", "READER_LID_SEATED_ORIGIN_ANCHOR")
    for variant in ("QC", "v10.1.0"):
        prefix = "R03/vacuum/" + variant + "/"
        for height in ("short", "tall"):
            dual_port(prefix + "vacuum_module_v1", prefix + "vacuum_collar_" + height, "vacuum-collar",
                      "DOCK_PLACEMENT_ORIGIN_ANCHOR", "ASSET_ORIGIN_ANCHOR", "manifold", "A3 歧管",
                      "LABWARE_PLACEMENT_ORIGIN_ANCHOR")

    # The old work links are the separate column-3 deck area. Its origin differs
    # from the explicitly modeled moving shuttle anchor by 161 mm X and 31 mm height.
    racks = ["R04/tips/opentrons_flex_96_" + kind + "_" + size + "ul"
             for kind in ("tiprack", "filtertiprack") for size in ("50", "200", "1000")]
    for payload in [*SHUTTLE_PLATES, *racks]:
        ports = links[STACKER].setdefault(payload, [])
        for original in ports:
            if original["port"] == "work":
                original["legacyDefault"] = True
        ports.append({"port": "shuttle", "label": "移动托盘", "targetAnchor": "LABWARE_PLACEMENT_ORIGIN_ANCHOR",
                      "payloadAnchor": "LABWARE_ORIGIN_ANCHOR", "explicitPort": True})

    # The lift fingers share a rigid linkage. A single finger's small local deflection
    # does not translate the whole rigid plate. Calibration adapters stay on the block.
    for payload, ports in links[THERMOCYCLER].items():
        if payload.startswith("R04/core/"):
            for port in ports:
                port["carrier"] = "PLATE_LIFT_MECHANISM"


PORT_CODE = r"""
  function named(root, name) {
    const direct=root?.getObjectByName(name);
    if(direct)return direct;
    let found=null;
    root?.traverse(node=>{if(!found && node.userData.fdt_source_node_name===name)found=node;});
    return found;
  }
  function exclusiveTaken(parentId, policy, exceptId) {
    return !!policy.exclusiveGroup && [...records.values()].some(r=>
      r.parentId===parentId && r.id!==exceptId && r.policy.exclusiveGroup===policy.exclusiveGroup);
  }
  function resolveOption(assetId, targetId) {
    const choices=options(assetId), exact=choices.find(o=>o.id===targetId);
    if(exact || !targetId.startsWith('@') || targetId.includes(':'))return exact;
    // Version-1 snapshots used an unqualified parent for the original single link.
    return choices.find(o=>o.parentId===targetId.slice(1) && o.policy.legacyDefault);
  }
  function attachChild(parent, object, payloadRoot, policy) {
    if(policy.targetAnchor) {
      const endpoint=named(parent.animationRoot,policy.targetAnchor);
      const mate=named(payloadRoot,policy.payloadAnchor);
      if(!endpoint||!mate)throw Error('载具或停靠位缺少定位锚点');
      object.updateWorldMatrix(true,true);
      const payloadToSeat=new THREE.Matrix4().copy(object.matrixWorld).invert().multiply(mate.matrixWorld);
      endpoint.add(object);
      payloadToSeat.invert().decompose(object.position,object.quaternion,object.scale);
      object.updateWorldMatrix(true,true);
      return;
    }
    parent.object.add(object);
    object.position.copy(cv(policy.offset));
    const carrierName=policy.carrier || (parent.assetId.includes('heater_shaker_module')?'SHAKER_PLATFORM':
      parent.assetId.endsWith('flex_magnetic_block_v1')?'SPRING_MOUNTED_BED':null);
    if(carrierName) {
      const carrier=named(parent.animationRoot,carrierName);
      if(!carrier)throw Error('装配缺少活动承载件 '+carrierName);
      parent.object.updateWorldMatrix(true,true);
      carrier.attach(object);
    }
  }
  function movePort(recordId,port) {
    const record=records.get(recordId), parent=records.get(record?.parentId);
    if(!parent || !record.policy.exclusiveGroup)throw Error('此载具不能切换停靠位');
    if(record.port===port)return record;
    const options=mounts.links[parent.assetId]?.[record.assetId] || [];
    const policy=options.find(p=>p.port===port && p.exclusiveGroup===record.policy.exclusiveGroup);
    if(!policy)throw Error('载具与目标停靠位不兼容');
    if(exclusiveTaken(parent.id,policy,recordId) || [...records.values()].some(r=>
      r.parentId===parent.id && r.id!==recordId && r.port===port))throw Error('目标停靠位已被占用');
    attachChild(parent,record.object,record.animationRoot,policy);
    record.port=port;
    record.policy=policy;
    record.targetId='@'+parent.id+':'+port;
    refresh();
    return record;
  }
"""


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Unexpected staged R09 assembly source near " + old[:60])
    return source.replace(old, new, 1)


def prepare(stage):
    directory = Path(stage) / "assembly"
    module_path = directory / "assembly.js"
    source = module_path.read_text()
    if "function movePort(recordId,port)" in source:
        return
    source = replace_once(source, "  function options(assetId) {", PORT_CODE + "\n  function options(assetId) {")
    source = replace_once(source, "        if(p.wellAnchors) {",
                          "        if(exclusiveTaken(r.id,p))continue;\n        if(p.wellAnchors) {")
    source = replace_once(source, "(links.length>1?':'+p.port:'')",
                          "((links.length>1 || p.explicitPort)?':'+p.port:'')")
    source = replace_once(source, "options(assetId).find(o=>o.id===targetId)", "resolveOption(assetId,targetId)")
    source = replace_once(source, "!options(assetId).some(o=>o.id===targetId)",
                          "resolveOption(assetId,targetId)?.id!==selected.id")
    start = source.index("      hostRec.object.add(object);")
    stop = source.index("\n    } else {", start)
    source = source[:start] + """      try { attachChild(hostRec,object,parts[0].object,p); }
      catch(error){object.removeFromParent();releaseAsset(object);throw error;}""" + source[stop:]
    source = replace_once(source, "assetId,slot:selected.slot,targetId,", "assetId,slot:selected.slot,targetId:selected.id,")
    source = replace_once(source, "return {options,mount,remove,list:", "return {options,mount,movePort,remove,list:")
    mount_path = directory / "mounts.json"
    mounts = json.loads(mount_path.read_text())
    extend_links(mounts)
    mount_path.write_text(json.dumps(mounts, ensure_ascii=False, indent=2) + "\n")
    module_path.write_text(source)
