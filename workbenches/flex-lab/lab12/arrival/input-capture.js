  const help = document.getElementById('walkHelp');
  const coarse = () => matchMedia('(pointer: coarse)').matches && !matchMedia('(any-pointer: fine)').matches;
  function setState(value) {
    state = value;
    document.body.dataset.walkInput = value;
    document.body.classList.toggle('touch-walk', value === 'touch');
    help.toggleAttribute('hidden', value === 'suspended' || value === 'idle');
    if (value === 'waiting') {
      help.setAttribute('role','button');
      help.tabIndex = 0;
      help.textContent = '点击场景，接管视角 · F 配置';
    } else {
      help.removeAttribute('role');
      help.removeAttribute('tabindex');
      help.textContent = value === 'touch' ? '滑动转向 · 轻点选择准星处部件' :
        value === 'pending' ? '正在接管鼠标' : 'WASD 移动 · E 操作 · Q 切换 · L 工作灯 · F 配置 · Esc 环视';
    }
    walk.redraw();
  }
  function capture() {
    if (!walk.active || state !== 'waiting') return;
    const id = ++generation;
    setState('pending');
    try {
      if (!canvas.requestPointerLock) {deny();return;}
      const result = canvas.requestPointerLock();
      result?.catch(() => {if (id === generation) deny();});
    } catch {deny();}
  }
  function park(value) {
    ++generation;
    walk.keys.clear();
    touch = null;
    setState(value);
    if (document.pointerLockElement === canvas) document.exitPointerLock();
  }
  function resume(captureNow = false) {
    if (!walk.active) return;
    setState(coarse() ? 'touch' : 'waiting');
    if (captureNow) capture();
  }
  function pauseOnBlur() {
    walk.keys.clear();
    if (walk.active && ['locked','pending','touch'].includes(state)) park(coarse() ? 'touch' : 'waiting');
  }
  help.addEventListener('click', capture);
  help.addEventListener('keydown', e => {
    if (state === 'waiting' && ['Enter','Space'].includes(e.code)) {
      e.preventDefault();
      capture();
    }
  });
