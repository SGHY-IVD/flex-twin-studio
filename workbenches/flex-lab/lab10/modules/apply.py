"""Produce portable R10 digital module mechanisms from the released R09 meshes."""
from math import atan2, cos, pi, sin

from .clips import action, append_clip, node_index, reverse_clip, set_motion

HEATER_LEFT="R03/modules/flex_heater_shaker_module_v1_left"
HEATER_RIGHT="R03/modules/flex_heater_shaker_module_v1_right"
CYCLER="R03/modules/flex_thermocycler_module_v2"
MAGNET="R03/modules/flex_magnetic_block_v1"
TEMPERATURE={"R03/modules/temperature_module_v2_left","R03/modules/temperature_module_v2_right"}
FIRMWARE=("https://github.com/Opentrons/opentrons-modules/blob/"
          "a7ce71d74b6d6c19e79ecd82bf3fad7231b736ee/stm32-modules/include/")
HEATER_MANUAL="https://docs.opentrons.com/flex/modules/heater-shaker/"
TC_MANUAL="https://docs.opentrons.com/python-api/modules/thermocycler/"
SPRING_MANUAL="https://docs.opentrons.com/flex/modules/magnetic-block/"
TEMPERATURE_MANUAL="https://docs.opentrons.com/flex/modules/temperature/"


def translated(value, axis, step):
    result=list(value)
    result[axis]+=step
    return result


def rest(doc,name):
    return doc["nodes"][node_index(doc,name)].get("translation",[0.,0.,0.])


def yaw_matrix_to_trs(node):
    """Only the R09 right-caddy platform uses a rigid yaw+translation matrix."""
    if "matrix" not in node:
        return
    m=node["matrix"]
    yaw=atan2(m[8],m[0])
    c,s=cos(yaw),sin(yaw)
    expected=[c,0,-s,0,0,1,0,0,s,0,c,0,*m[12:15],1]
    if max(abs(x-y) for x,y in zip(m,expected))>1e-9:
        raise ValueError("R09 right shaker's rest transform changed")
    node["translation"]=m[12:15]
    node["rotation"]=[0,sin(yaw/2),0,cos(yaw/2)]
    del node["matrix"]


def state_only(key,label,requires,sets):
    return {"id":key,"label":label,"kind":"powered","stateOnly":True,"playback":"once",
            "holdLast":False,"requires":requires,"sets":sets,"targets":[]}


def orbit_track(center):
    # 200 rpm equals 10/3 revolutions per second. The start/stop envelopes are
    # presentation timing. Orbit orientation is +X toward +Z from directly above.
    ticks=[]; positions=[]
    turns, steps_per_turn=6,32
    for k in range(turns*steps_per_turn+1):
        turn=k/steps_per_turn
        envelope=max(0., min(turn,turns-turn,1.))
        radius=.001 * envelope*envelope*(3-2*envelope)
        theta=2*pi*turn
        ticks.append(turn*.30)
        positions.append([center[0]+radius*cos(theta),center[1],center[2]+radius*sin(theta)])
    return ("SHAKER_PLATFORM","translation",ticks,positions)


def heater_shaker(doc,binary):
    jaws=["LATCH_INBOARD_JAW","LATCH_OUTBOARD_JAW"]
    times=[0,.16,.44,.60]
    eased=[0,.16,.84,1]
    opening=[(name,"translation",times,[translated(rest(doc,name),0,d*.003*t) for t in eased])
             for name,d in zip(jaws,(1,-1))]
    binary=append_clip(doc,binary,"R10_HS_Latch_Open",opening)
    binary=reverse_clip(doc,binary,"R10_HS_Latch_Open","R10_HS_Latch_Close")
    platform=doc["nodes"][node_index(doc,"SHAKER_PLATFORM")]
    yaw_matrix_to_trs(platform)
    binary=append_clip(doc,binary,"R10_HS_Orbit",[orbit_track(rest(doc,"SHAKER_PLATFORM"))])
    actions=[
        action("hs-latch-open","打开夹轨","powered","R10_HS_Latch_Open",jaws,requires={"latch":"closed"},sets={"latch":"open"},hold=True),
        action("hs-latch-close","闭合夹轨","powered","R10_HS_Latch_Close",jaws,requires={"latch":"open"},sets={"latch":"closed"},hold=True),
        action("hs-orbit","演示轨道振荡","powered","R10_HS_Orbit",["SHAKER_PLATFORM"],requires={"latch":"closed"}),
    ]
    set_motion(doc,{"latch":"closed"},actions,[
        {"id":"labware-latch","kind":"powered","axis":"module-local opposed X","strokeMmPerJaw":3,
         "basis":"Opposed jaws on existing mesh. Stroke and 0.60 s easing are visual estimates, not measured hardware travel.",
         "reference":"https://docs.opentrons.com/python-api/reference/heater-shaker/"},
        {"id":"shaker-platform","kind":"powered","carrier":"SHAKER_PLATFORM","diameterMm":2,
         "topViewDirection":"clockwise","displaySpeedRpm":200,"steadyWindowSeconds":[.3,1.5],
         "reference":HEATER_MANUAL},
        {"id":"temperature-control","kind":"powered","visibleMotion":False,"reference":HEATER_MANUAL},
    ])
    return doc,binary


def x_rotation(degrees):
    a=degrees*pi/360
    return [sin(a),0,0,cos(a)]


def thermocycler(doc,binary):
    hinge="HEATED_LID_HINGE"
    n=doc["nodes"][node_index(doc,hinge)]
    if n.get("rotation",[0,0,0,1])!=[0,0,0,1] or n["extras"]["fdt_open_angle_deg"]!=-90.:
        raise ValueError("Thermocycler rest pose or hinge changed")
    # The contact pad, seal surround and corresponding reference point translate
    # in the lid's local frame. Hardware retracts the seal before swinging open.
    seal=["LID_HEATED_FACE_MESH","LID_SEAL_CARRIER_MESH","LID_SEAL_TRIM_MESH",
          "LID_TRIM_PIN_01_MESH","LID_TRIM_PIN_02_MESH","LID_HEATED_FACE_CENTER_ANCHOR"]
    times=[0,.24,.48,1.10,1.68,1.85]
    tr=[(hinge,"rotation",times,[x_rotation(a) for a in (0,0,-8,-47,-87,-90)])]
    for part in seal:
        tr.append((part,"translation",times,[translated(rest(doc,part),1,v) for v in (0,.0014,.0014,.0014,.0014,.0014)]))
    binary=append_clip(doc,binary,"R10_TC_Lid_Open",tr)
    binary=reverse_clip(doc,binary,"R10_TC_Lid_Open","R10_TC_Lid_Close")
    lift="PLATE_LIFT_MECHANISM"
    finger="PLATE_LIFT_FINGER_1_MESH"
    times=[0,.28,.55,1.04,1.38,1.91,2.10]
    # The firmware nudges, raises and returns the linkage. Collapse repeated
    # nudges to one visible nudge. The rotation numbers are illustrative poses,
    # not firmware motor commands; the finger travel is model-fitted.
    motion=[(hinge,"rotation",times,[x_rotation(a) for a in (-90,-101,-95,-110,-110,-93,-90)]),
            (lift,"translation",times,[translated(rest(doc,lift),1,v) for v in (0,0,0,.0035,.0035,0,0)]),
            (finger,"translation",times,[translated(rest(doc,finger),1,v) for v in (0,.0006,0,0,0,0,0)])]
    binary=append_clip(doc,binary,"R10_TC_Plate_Lift",motion)
    actions=[
        action("tc-lid-open","打开热盖","powered","R10_TC_Lid_Open",[hinge,*seal],requires={"lid":"closed"},sets={"lid":"open"},hold=True),
        action("tc-lid-close","关闭热盖","powered","R10_TC_Lid_Close",[hinge,*seal],requires={"lid":"open"},sets={"lid":"closed"},hold=True),
        action("tc-plate-lift","演示升板拨指","powered","R10_TC_Plate_Lift",[hinge,lift,finger],requires={"lid":"open"}),
    ]
    set_motion(doc,{"lid":"closed"},actions,[
        {"id":"heated-lid","kind":"powered","axis":"hinge local X","openDegrees":-90,
         "reference":FIRMWARE+"thermocycler-gen2/thermocycler-gen2/motor_task.hpp"},
        {"id":"heated-seal","kind":"powered","axis":"lid local +Y","strokeMm":1.4,
         "basis":"Retract before opening; compress only after closing. Stroke is a visible fit inside the modeled seal carrier, not a measured hardware stroke.",
         "reference":"https://docs.opentrons.com/thermocycler/g-codes/"},
        {"id":"plate-release","kind":"powered","carrier":lift,"axis":"module local +Y","strokeMm":3.5,
         "basis":"Hardware-button action with lid open. One nudge depicted. Finger displacement and timing model-fitted; lid returns to 90 degrees.",
         "reference":TC_MANUAL},
    ])
    return doc,binary


def magnetic_block(doc,binary):
    name="SPRING_MOUNTED_BED"
    binary=reverse_clip(doc,binary,"Spring_bed_passive_load","R10_Mag_Bed_Release")
    actions=[
        action("mag-bed-load","演示被动受压","passive","Spring_bed_passive_load",[name],requires={"bed":"unloaded"},sets={"bed":"loaded"},hold=True),
        action("mag-bed-release","释放弹簧床","passive","R10_Mag_Bed_Release",[name],requires={"bed":"loaded"},sets={"bed":"unloaded"},hold=True)]
    set_motion(doc,{"bed":"unloaded"},actions,[
        {"id":"spring-bed","kind":"passive","carrier":name,"axis":"local -Y","strokeMm":.5,
         "basis":"Existing R09 compliance preview under an external load. Static ring magnets do not actuate. Spring travel is illustrative.",
         "reference":SPRING_MANUAL}])
    return doc,binary


def temperature(doc,binary):
    actions=[state_only("temp-control-heat","演示升温",{},{"thermal":"heating"}),
             state_only("temp-control-cool","演示降温",{},{"thermal":"cooling"}),
             state_only("temp-control-off","结束温控演示",{},{"thermal":"idle"})]
    set_motion(doc,{"thermal":"idle"},actions,[{"id":"thermal-block","kind":"powered","visibleMotion":False,
              "basis":"Fixed thermoelectric mounting surface. The exterior mesh and thermal block do not move when enabled.",
              "reference":TEMPERATURE_MANUAL}])
    return doc,binary


def apply(doc,binary,asset_id):
    """Apply all module families to one standalone GLB. Room mounts load these GLBs."""
    if asset_id in (HEATER_LEFT,HEATER_RIGHT):
        return heater_shaker(doc,binary)
    if asset_id==CYCLER:
        return thermocycler(doc,binary)
    if asset_id==MAGNET:
        return magnetic_block(doc,binary)
    if asset_id in TEMPERATURE:
        return temperature(doc,binary)
    from .accessories import apply as accessory_motion
    return accessory_motion(doc,binary,asset_id)
