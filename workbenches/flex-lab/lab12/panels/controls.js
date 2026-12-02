// Existing mechanism menus are shared by the single-asset inspector and walk mode.
const chassis = new Set(['R03/robot/flex_robot_base_deck_rim_r02','R05/device/flex','room']);
const seats = new Map([
  ['LEFT_FRONT','左前侧盖'], ['LEFT_REAR','左后侧盖'],
  ['RIGHT_FRONT','右前侧盖'], ['RIGHT_REAR','右后侧盖']
]);

export function sideCoverControls(world, getPreview) {
  function graph(entityId) {
    return entityId === 'preview' ? getPreview() : world;
  }
  function node(root, seat) {
    return root?.getObjectByName('R12_SIDE_COVER_' + seat);
  }
  function list(assetId, entityId) {
    if (!chassis.has(assetId)) return [];
    const root = graph(entityId);
    const actions = [];
    for (const [seat, label] of seats) {
      const cover = node(root, seat);
      if (cover?.userData.flexSideCover) {
        actions.push({id:'cover/' + seat, label:(cover.visible ? '拆下' : '装回') + label, enabled:true});
      }
    }
    return actions;
  }
  function toggle(assetId,entityId,seat) {
    if (!chassis.has(assetId) || !seats.has(seat)) throw Error('侧盖位置无效');
    const object = node(graph(entityId), seat);
    if (!object?.userData.flexSideCover) throw Error('此视图未载入侧盖');
    object.visible = !object.visible;
    if (entityId !== 'preview') {
      world.traverseVisible(o => { if (o.castShadow && o.shadow) o.shadow.needsUpdate = true; });
    }
  }
  return {list,toggle};
}
