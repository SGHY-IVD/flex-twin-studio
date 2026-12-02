// This controller precedes the asset pack so even a pack or bundle error can offer a retry.
(() => {
  const shell = document.getElementById('startup');
  const label = document.getElementById('startup-label');
  const detail = document.getElementById('startup-detail');
  const count = document.getElementById('startup-count');
  const bar = document.getElementById('startup-progress');
  const retry = document.getElementById('startup-retry');
  const catalog = document.getElementById('startup-catalog');
  const phases = [
    ['document', '正在读取工作台', '载入三维装配工作台'],
    ['graphics', '正在初始化图形环境', '创建三维画布和环境光'],
    ['room', '正在读取实验室模型', '打开场景数据'],
    ['structure', '正在解析三维结构', '构建实验室、主机和甲板'],
    ['materials', '正在设置灯光与材质', '绑定照明、接触阴影与观察窗'],
    ['assembly', '正在恢复甲板装配', '读取工作台配置'],
    ['frame', '正在绘制初始视图', '准备主机视角']
  ];
  let index = 0, pending = true, drawn = false, catalogReady = false;
  let models = 0;
  const mark = name => performance.mark('flex.startup.' + name);
  const yieldForPaint = () => new Promise(resolve => {
    if (document.hidden) { resolve(); return; }
    const finish = () => {
      document.removeEventListener('visibilitychange', finish);
      resolve();
    };
    requestAnimationFrame(() => setTimeout(finish, 0));
    document.addEventListener('visibilitychange', finish, {once:true});
  });
  function setPhase(key) {
    if (!pending) return;
    const next = phases.findIndex(p => p[0] === key);
    if (next <= index) return;
    index = next;
    const [name, heading, caption] = phases[index];
    label.textContent = heading;
    detail.textContent = caption;
    count.textContent = '阶段 ' + String(index + 1).padStart(2,'0') + ' / 07';
    bar.value = index;
    mark(name);
    return yieldForPaint();
  }
  function release() {
    document.querySelectorAll('body > [data-workbench]').forEach(node => {
      node.inert = false;
      node.removeAttribute('aria-hidden');
    });
    document.body.removeAttribute('data-startup');
    shell.hidden = true;
  }
  function fail(err) {
    if (!pending) return;
    pending = false;
    shell.dataset.failed = '';
    mark('error');
    const stopped = phases[index][1].replace(/^正在/,'');
    label.textContent = '工作台启动中断';
    detail.textContent = stopped + ' · ' + String(err?.message || err || '无法打开三维工作台');
    shell.querySelector('.launch-actions').hidden = false;
    catalog.hidden = !catalogReady;
    retry.focus({preventScroll:true});
  }
  retry.onclick = () => location.reload();
  catalog.onclick = () => {
    const poster = document.getElementById('poster');
    poster.src = document.getElementById('startup-poster').src;
    poster.hidden = false;
    release();
    document.getElementById('search')?.focus();
  };
  window.addEventListener('error', e => { if (e.error || e.message) fail(e.error || e.message); });
  window.addEventListener('unhandledrejection', e => fail(e.reason));
  window.addEventListener('keydown', e => {
    if (document.body.hasAttribute('data-startup') && !shell.contains(e.target)) e.stopImmediatePropagation();
  }, true);
  mark('document');
  window.flexStartup = {
    phase:setPhase, fail,
    get pending() {return pending;},
    enableCatalog() {catalogReady = true;},
    progress({pages, totalPages, bytes, totalBytes}) {
      if (!pending || phases[index][0] !== 'room') return;
      if (totalBytes > 0 || totalPages > 0) {
        const fraction = totalBytes > 0 ? bytes / totalBytes : pages / totalPages;
        bar.value = index + Math.min(1, Math.max(0, fraction));
      }
      const mib = n => (n / 1048576).toFixed(1);
      let text = pages === undefined ? '已读取 ' : '已解包 ' + pages + ' / ' + totalPages + ' 页 · ';
      text += mib(bytes) + (totalBytes ? ' / ' + mib(totalBytes) : '') + ' MiB';
      if (detail.textContent !== text) detail.textContent = text;
    },
    loadedModel() {
      if (pending && phases[index][0] === 'assembly') detail.textContent = '已载入 ' + (++models) + ' 个装配模型';
    },
    firstFrame() {
      if (!pending || drawn || phases[index][0] !== 'frame') return;
      drawn = true;
      mark('rendered');
      requestAnimationFrame(() => {
        if (!pending) return;
        pending = false;
        release();
        mark('interactive');
      });
    }
  };
})();
