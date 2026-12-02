// Added only to a temporary, instrumented copy of the published HTML.
window.flexCameraAudit = {
  aimAtDoor() {
    const camera = __CAMERA__;
    const door = __ROOT__.getObjectByName('FRONT_UPPER_DOOR_HINGE_X');
    const at = __BOUNDS__(door).getCenter(camera.position.clone());
    camera.lookAt(at);
    camera.updateMatrixWorld(true);
  },
  bounds() {
    const box = __BOUNDS__(__PREVIEW__);
    return [box.min.toArray(), box.max.toArray()];
  },
  frame({eye, target, fov, near, size}) {
    const camera = __CAMERA__;
    const renderer = __RENDERER__;
    if (size && (renderer.domElement.width !== size[0] || renderer.domElement.height !== size[1])) {
      renderer.setSize(size[0], size[1], false);
    }
    const scene = (window.flexReview.state().preview ? __PREVIEW__ : __ROOT__).parent;
    camera.position.fromArray(eye);
    camera.lookAt(...target);
    camera.fov = fov;
    camera.near = near;
    camera.aspect = renderer.domElement.width / renderer.domElement.height;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld(true);
    renderer.render(scene, camera);
    return {
      image: renderer.domElement.toDataURL('image/png'),
      exposure: renderer.toneMappingExposure,
      size: [renderer.domElement.width, renderer.domElement.height]
    };
  }
};
