import { Euler, MathUtils } from 'three';

const movement = new Set(['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowUp', 'ArrowLeft', 'ArrowDown', 'ArrowRight']);

export function bindWalkInput(walk, { select, use, exit, rejected }) {
  const { canvas, camera } = walk;
  const angles = new Euler(0, 0, 0, 'YXZ');
  let state = 'idle', generation = 0, touch = null;

  function turn(dx, dy) {
    if (!dx && !dy) return;
    angles.setFromQuaternion(camera.quaternion, 'YXZ');
    angles.y -= dx * 0.0025;
    angles.x = MathUtils.clamp(angles.x - dy * 0.0025, -1.40, 1.40);
    angles.z = 0;
    camera.quaternion.setFromEuler(angles);
    walk.redraw();
  }

  function deny() {
    if (walk.active && state === 'pending') rejected();
  }

  document.addEventListener('pointerlockchange', () => {
    if (document.pointerLockElement === canvas) {
      if (!walk.active || state === 'idle') {
        document.exitPointerLock();
        return;
      }
      state = 'locked';
      canvas.focus({ preventScroll: true });
      walk.redraw();
    } else if (state === 'locked') {
      exit();
    }
  });
  document.addEventListener('pointerlockerror', deny);
  document.addEventListener('mousemove', e => {
    if (state === 'locked') turn(e.movementX, e.movementY);
  });
  window.addEventListener('keydown', e => {
    if (!walk.active || !['locked','touch'].includes(state) || e.ctrlKey || e.metaKey || e.altKey) return;
    if (movement.has(e.code)) {
      e.preventDefault();
      walk.keys.add(e.code);
      walk.start();
    }
    if (e.code === 'KeyE' && !e.repeat) {
      e.preventDefault();
      use();
    }
  });
  window.addEventListener('keyup', e => walk.keys.delete(e.code));
  window.addEventListener('blur', () => {
    walk.keys.clear();
    if (state === 'locked' || state === 'pending') exit();
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden && walk.active) exit();
  });
  canvas.addEventListener('click', e => {
    if (state === 'locked' && e.button === 0) select();
  });

  canvas.addEventListener('pointerdown', e => {
    if (state !== 'touch' || touch) return;
    touch = { id: e.pointerId, x: e.clientX, y: e.clientY, travel: 0 };
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener('pointermove', e => {
    if (touch?.id !== e.pointerId) return;
    const dx = e.clientX - touch.x, dy = e.clientY - touch.y;
    touch.travel += Math.abs(dx) + Math.abs(dy);
    touch.x = e.clientX;
    touch.y = e.clientY;
    turn(dx, dy);
  });
  canvas.addEventListener('pointerup', e => {
    if (touch?.id !== e.pointerId) return;
    if (touch.travel < 5) select();
    touch = null;
  });
  canvas.addEventListener('pointercancel', () => { touch = null; });
  for (const b of document.querySelectorAll('[data-dir]')) {
    b.onpointerdown = e => {
      if (state !== 'touch') return;
      e.preventDefault();
      b.setPointerCapture(e.pointerId);
      walk.keys.add(b.dataset.dir);
      walk.start();
    };
    b.onpointerup = b.onpointercancel = () => walk.keys.delete(b.dataset.dir);
  }

  return {
    enter() {
      if (matchMedia('(pointer: coarse)').matches && !matchMedia('(any-pointer: fine)').matches) {
        state = 'touch';
        document.body.classList.add('touch-walk');
        return;
      }
      const id = ++generation;
      state = 'pending';
      try {
        if (!canvas.requestPointerLock) {
          deny();
          return;
        }
        const result = canvas.requestPointerLock();
        result?.catch(() => { if (id === generation) deny(); });
      } catch {
        deny();
      }
    },
    leave() {
      ++generation;
      state = 'idle';
      touch = null;
      document.body.classList.remove('touch-walk');
      if (document.pointerLockElement === canvas) document.exitPointerLock();
    },
    get state() { return state; }
  };
}
