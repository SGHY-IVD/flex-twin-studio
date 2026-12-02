"""Physical action bindings for Flex Stacker, plate reader, HEPA/UV and vacuum modules."""
from .clips import action, reverse_clip, set_motion


DOCS = "https://docs.opentrons.com/"
UPSTREAM = ("https://github.com/Opentrons/opentrons/blob/"
            "c88bdbc483320989df7416ad430713a7cabfa7bc/shared-data/module/definitions/3/")
DECK = "shared-data/deck/definitions/5/ot3_standard.json"
READER_LID = "R03/modules/opentrons_flex_lid_absorbance_plate_reader_module"
LID_DEFINITION = "shared-data/labware/definitions/2/opentrons_flex_lid_absorbance_plate_reader_module/1.json"
VAC_API = "https://staging.docs.opentrons.com/python-api/modules/vacuum/"


def state_action(key, label, kind, requires, sets, targets=()):
    item = action(key, label, kind, None, targets, requires=requires, sets=sets)
    item.pop("clip")
    item["stateOnly"] = True
    return item


def transfer_action(key, label, data, requires, sets):
    item = action(key, label, "external", None, [data["sourceAnchor"], data["destinationAnchor"]],
                  requires=requires, sets=sets)
    item.pop("clip")
    item["transfer"] = {**data, "actor": "flexGripper", "basis": "selectedModuleInstance",
                        "carryChildren": True}
    return item


def stacker(doc, binary):
    hinge = "LOADING_DOOR_HINGE"
    original = "Hopper_door"
    closing = "R10_Stacker_Close_Hopper_Door"
    binary = reverse_clip(doc, binary, original, closing)
    node_names = ["HOPPER_LATCH_1", "HOPPER_LATCH_2", "HOPPER_LIFT_SADDLE",
                  "SHUTTLE_X_CARRIAGE", "SHUTTLE_Z_PLATFORM"]
    actions = [
        action("stacker-open-door", "手动打开装载门", "manual", original, [hinge],
               requires={"door": "closed"}, sets={"door": "open"}, hold=True),
        action("stacker-close-door", "手动关上装载门", "manual", closing, [hinge],
               requires={"door": "open"}, sets={"door": "closed"}, hold=True),
        action("stacker-shuttle-cycle", "演示托盘进仓和返回", "powered", "Shuttle_transfer",
               node_names, requires={"door": "closed"})
    ]
    mechanisms = [
        {"id": "stacker-hopper-door", "kind": "manual", "carrier": hinge,
         "purpose": "由操作者开门装卸或补充耗材，开门角及演示时长来自项目原始模型。",
         "evidence": [DOCS + "stacker/", DOCS + "stacker/loading-labware/"]},
        {"id": "stacker-shuttle", "kind": "powered", "carrier": "REMOVABLE_LABWARE_SHUTTLE",
         "placementAnchor": "LABWARE_PLACEMENT_ORIGIN_ANCHOR",
         "movingAxes": ["SHUTTLE_X_CARRIAGE", "SHUTTLE_Z_PLATFORM"],
         "fixedDatums": ["SHUTTLE_HOME_DATUM_ANCHOR", "SHUTTLE_STOWED_DATUM_ANCHOR"],
         "api": ["FlexStackerContext.retrieve", "FlexStackerContext.store"],
         "handoff": {"retrieve": "bottomOfStackToShuttle", "store": "shuttleToBottomOfStack",
                     "deckPickupActor": "flexGripperOrOperator"},
         "purpose": "原有循环展示滑车进退、升降和仓底锁爪配合。只有宿主确实转移耗材时才应更新库存。",
         "evidence": [DOCS + "python-api/modules/flex-stacker/", UPSTREAM + "flexStackerModuleV1.json", DECK]}
    ]
    set_motion(doc, {"door": "closed"}, actions, mechanisms)
    return doc, binary


def reader(doc, binary):
    seat = "READER_LID_SEATED_ORIGIN_ANCHOR"
    dock = "LID_DOCK_ORIGIN_ANCHOR"
    common = {"assetId": READER_LID, "payloadAnchor": "LID_SEATING_ORIGIN_ANCHOR",
              "pickupAnchor": "GRIPPER_PICKUP_CENTER_ANCHOR",
              "dropAnchor": "GRIPPER_DROP_CENTER_ANCHOR", "requiresOccupant": True}
    actions = [
        transfer_action("reader-open-lid", "夹爪将灯盖移至停靠位",
                        {**common, "sourceAnchor": seat, "destinationAnchor": dock,
                         "sourcePort": "lid-seat", "destinationPort": "dock"},
                        {"lid": "seat"}, {"lid": "dock"}),
        transfer_action("reader-close-lid", "夹爪将灯盖放回检测位",
                        {**common, "sourceAnchor": dock, "destinationAnchor": seat,
                         "sourcePort": "dock", "destinationPort": "lid-seat"},
                        {"lid": "dock"}, {"lid": "seat"}),
    ]
    mechanisms = [
        {"id": "reader-detachable-illuminator", "kind": "external", "actor": "flexGripper",
         "payload": READER_LID, "previewAttachment": {"assetId": READER_LID, "port": "lid-seat",
                                                       "hostAnchor": seat, "payloadAnchor": common["payloadAnchor"]},
         "ports": {"lid-seat": seat, "dock": dock},
         "api": ["AbsorbanceReaderContext.open_lid", "AbsorbanceReaderContext.close_lid"],
         "pose": "Align payload seating anchor to the host port world transform, preserving the modeled local frame.",
         "pathEvidence": "Only supported endpoint poses are fixed. Intervening clearance and gripper trajectories belong to the host.",
         "evidence": [DOCS + "python-api/modules/absorbance-plate-reader/",
                      DOCS + "flex/modules/absorbance-plate-reader/", UPSTREAM + "absorbanceReaderV1.json",
                      DECK, LID_DEFINITION]},
        {"id": "reader-optics", "kind": "powered", "stateOnly": True,
         "api": ["AbsorbanceReaderContext.initialize", "AbsorbanceReaderContext.read"],
         "purpose": "检测器在基座，照明单元随独立灯盖。初始化与读取属于闭盖后的设备状态。",
         "evidence": [DOCS + "python-api/modules/absorbance-plate-reader/"]}
    ]
    set_motion(doc, {"lid": "seat"}, actions, mechanisms)
    return doc, binary


def hepa(doc, binary):
    initial = {"power": "on", "cover": "installed", "h14": "installed", "prefilter": "installed",
               "frontBulb": "installed", "rearBulb": "installed"}
    all_installed = {k: v for k, v in initial.items() if k != "power"}
    actions = [
        state_action("hepa-power-off", "关闭模块电源", "manual", {"power": "on"}, {"power": "off"}),
        state_action("hepa-power-on", "恢复模块电源", "manual", {"power": "off", **all_installed}, {"power": "on"})
    ]
    for key, label, node, removing in [
        ("cover", "顶盖", "FILTER_SERVICE_COVER", "HEPA_cover_service"),
        ("h14", "H14 滤芯", "H14_FILTER", "H14_filter_service"),
        ("prefilter", "金属预滤网", "MESH_PREFILTER", "Prefilter_service")
    ]:
        installing = "R10_HEPA_Install_" + key
        binary = reverse_clip(doc, binary, removing, installing)
        clearance = {"power": "off"}
        if key != "cover":
            clearance["cover"] = "removed"
        actions.append(action("hepa-" + key + "-remove", "手动取下" + label, "manual", removing, [node],
                              requires={**clearance, key: "installed"}, sets={key: "removed"}, hold=True))
        install_guard = {**clearance, key: "removed"}
        if key == "cover":
            install_guard.update({"h14": "installed", "prefilter": "installed"})
        actions.append(action("hepa-" + key + "-install", "手动装回" + label, "manual", installing, [node],
                              requires=install_guard, sets={key: "installed"}, hold=True))

    bulbs = {}
    for side, field, label in [("front", "frontBulb", "前灯管"), ("rear", "rearBulb", "后灯管")]:
        prefix = side.upper()
        node = prefix + "_UV_BULB"
        bulbs[field] = {"carrier": node, "seatAnchor": prefix + "_BULB_BASE_ANCHOR",
                        "emissiveMeshes": [prefix + "_GLASS_TUBE_1_MESH", prefix + "_GLASS_TUBE_2_MESH"]}
        for operation, verb, old, new in [("remove", "取下", "installed", "removed"),
                                          ("install", "装回", "removed", "installed")]:
            item = state_action("hepa-" + side + "-bulb-" + operation, "手动" + verb + label,
                                "manual", {"power": "off", field: old}, {field: new}, [node])
            item["visibility"] = {node: new == "installed"}
            actions.append(item)
    mechanisms = [
        {"id": "hepa-filter-service", "kind": "manual",
         "carriers": ["FILTER_SERVICE_COVER", "H14_FILTER", "MESH_PREFILTER"],
         "purpose": "原始检修动画按模型路径演示盖和滤芯的取放。关电、松防脱螺钉后揭盖；图中停放位置和时间为展示值。",
         "evidence": [DOCS + "hepa-uv/maintenance/"]},
        {"id": "hepa-uv-lamps", "kind": "manual", "components": bulbs,
         "visibilityByState": {k: {"installed": True, "removed": False, "node": b["carrier"]}
                               for k, b in bulbs.items()},
         "purpose": "两支 2G11 插接灯由下侧卡扣和插座固定。仅切换已取下/已就位的服务状态；厂家没有给出脱扣姿态和轨迹。",
         "evidence": [DOCS + "hepa-uv/installation/", DOCS + "hepa-uv/maintenance/"]},
        {"id": "hepa-fan-and-uv", "kind": "powered", "stateOnly": True,
         "frontControls": ["FAN_CONTROL_ANCHOR", "UV_LIGHT_CONTROL_ANCHOR"],
         "externalInterlocks": ["moduleMountedOnFlexRoof", "robotFrontDoorClosed"],
         "purpose": "滤风和紫外为独立开关。紫外发光条件还取决于主机门和模块安装检测，由宿主按实例检查。",
         "evidence": [DOCS + "flex/modules/hepa-uv/"]}
    ]
    set_motion(doc, initial, actions, mechanisms)
    return doc, binary


def vacuum(doc, binary, asset_id):
    variant = asset_id.rsplit("/", 1)[0]
    collars = [variant + "/vacuum_collar_short", variant + "/vacuum_collar_tall"]
    manifold = "LABWARE_PLACEMENT_ORIGIN_ANCHOR"
    dock = "DOCK_PLACEMENT_ORIGIN_ANCHOR"
    released = {"pump": "off", "pressure": "ambient"}
    common = {"assetId": collars[0], "assetIds": collars, "payloadAnchor": "ASSET_ORIGIN_ANCHOR",
              "pickupAnchor": "GRIP_CENTER_ANCHOR", "requiresOccupant": True, "spawnPreview": False}
    actions = [
        state_action("vacuum-start-pump", "展示真空泵抽气中", "powered", released,
                     {"pump": "on", "pressure": "underVacuum", "vent": "closed"}),
        state_action("vacuum-stop-pump", "停止真空泵", "powered", {"pump": "on"}, {"pump": "off"}),
        state_action("vacuum-vent", "放空并等至环境压力", "powered", {"pump": "off", "vent": "closed"},
                     {"vent": "open", "pressure": "ambient"}),
        state_action("vacuum-close-vent", "关闭通气阀", "powered", {"pump": "off", "vent": "open"},
                     {"vent": "closed"}),
        transfer_action("vacuum-seat-collar", "夹爪将已装围框移入歧管",
                        {**common, "sourceAnchor": dock, "destinationAnchor": manifold,
                         "sourcePort": "dock", "destinationPort": "manifold"}, released, {}),
        transfer_action("vacuum-dock-collar", "夹爪将已装围框移回停靠位",
                        {**common, "sourceAnchor": manifold, "destinationAnchor": dock,
                         "sourcePort": "manifold", "destinationPort": "dock"}, released, {})
    ]
    mechanisms = [
        {"id": "vacuum-pump-vent", "kind": "powered", "stateOnly": True,
         "api": ["VacuumModuleContext.start_set_vacuum_pressure", "VacuumModuleContext.stop_vacuum_pump",
                 "VacuumModuleContext.open_vent", "VacuumModuleContext.close_vent"],
         "purpose": "泵和阀不在甲板表面运动。停止泵不等于恢复常压，放空并回到环境压力后才允许搬运。展示状态不模拟压力曲线。",
         "evidence": [VAC_API, UPSTREAM + "vacuumModuleV1.json"]},
        {"id": "vacuum-collar-transfer", "kind": "external", "actor": "flexGripper",
         "ports": {"dock": dock, "manifold": manifold}, "payloadVariants": collars,
         "api": ["ProtocolContext.move_labware", "VacuumModuleContext.move_to_dock"],
         "purpose": "A3 歧管和 A4 停放位独立。匹配版本的高/矮围框连同已装在其上的板一起移动；歧管内部垫片和收集板留在原位。",
         "evidence": [VAC_API, DECK,
                      "shared-data/labware/definitions/2/opentrons_vacuum_manifold_collar_short/1.json",
                      "shared-data/labware/definitions/2/opentrons_vacuum_manifold_collar_tall/1.json"]}
    ]
    set_motion(doc, {**released, "vent": "open"}, actions, mechanisms)
    return doc, binary


def apply(doc, binary, asset_id):
    if asset_id == "R03/stacker/flex_stacker_gen1":
        return stacker(doc, binary)
    if asset_id == "R03/modules/absorbance_reader_v1":
        return reader(doc, binary)
    if asset_id == "R03/hepa/flex_hepa_uv_module":
        return hepa(doc, binary)
    if asset_id in {"R03/vacuum/QC/vacuum_module_v1", "R03/vacuum/v10.1.0/vacuum_module_v1"}:
        return vacuum(doc, binary, asset_id)
    return doc, binary
