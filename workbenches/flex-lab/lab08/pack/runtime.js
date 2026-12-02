// Binary pages are embedded in the HTML. Only the pages needed for a selected model are inflated.
const indexNode = document.getElementById('flex-pack-index');
const index = indexNode ? JSON.parse(indexNode.textContent) : { catalog: [], models: {}, pages: [] };
export const catalog = index.catalog;
export const familyLabels = index.families || {};

const decoded = new Map();
const pending = new Map();
let usedBytes = 0;
const budget = 42 * 1024 * 1024;

async function openPage(key) {
  if (decoded.has(key)) {
    const data = decoded.get(key);
    decoded.delete(key);
    decoded.set(key, data);
    return data;
  }
  if (pending.has(key)) return pending.get(key);
  const task = (async () => {
    const meta = index.pages[key];
    const tag = document.getElementById('flex-page-' + key);
    if (!meta || !tag) throw new Error('缺少资产数据页 ' + key);
    const text = tag.textContent;
    let data;
    if (typeof Uint8Array.fromBase64 === 'function') {
      data = Uint8Array.fromBase64(text);
    } else {
      const source = atob(text);
      data = new Uint8Array(source.length);
      for (let i = 0; i < source.length; i++) data[i] = source.charCodeAt(i);
    }
    if (meta[1]) {
      const stream = new Blob([data]).stream().pipeThrough(new DecompressionStream('gzip'));
      data = new Uint8Array(await new Response(stream).arrayBuffer());
    }
    if (data.byteLength !== meta[0]) throw new Error('资产页长度校验失败');
    if (data.byteLength <= budget && !decoded.has(key)) {
      decoded.set(key, data);
      usedBytes += data.byteLength;
      while (usedBytes > budget && decoded.size > 1) {
        const first = decoded.keys().next().value;
        usedBytes -= decoded.get(first).byteLength;
        decoded.delete(first);
      }
    }
    return data;
  })();
  pending.set(key, task);
  try { return await task; }
  finally { pending.delete(key); }
}

export async function loadHDR() {
  const bytes = await openPage(index.hdr);
  return bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
}

export async function loadModelData(id) {
  const key = id === '@room' ? 'room' : id;
  if (!Object.prototype.hasOwnProperty.call(index.models, key)) throw new Error('未知资产 ' + key);
  const rec = JSON.parse(new TextDecoder().decode(await openPage(index.models[key])));
  const json = new TextEncoder().encode(rec.json);
  const jsize = Math.ceil(json.length / 4) * 4;
  const bsize = Math.ceil(rec.size / 4) * 4;
  const result = new ArrayBuffer(28 + jsize + bsize);
  const full = new Uint8Array(result);
  const head = new DataView(result);
  head.setUint32(0, 0x46546c67, true); head.setUint32(4, 2, true);
  head.setUint32(8, full.length, true); head.setUint32(12, jsize, true);
  head.setUint32(16, 0x4e4f534a, true);
  full.set(json, 20);
  full.fill(32, 20 + json.length, 20 + jsize);
  head.setUint32(20 + jsize, bsize, true); head.setUint32(24 + jsize, 0x004e4942, true);
  const output = new Uint8Array(result, 28 + jsize);
  await Promise.all(rec.pages.map(async ([page, spans]) => {
    const data = await openPage(page);
    for (let i = 0; i < spans.length; i += 3) {
      const [src, dst, len] = [spans[i], spans[i+1], spans[i+2]];
      output.set(data.subarray(src, src + len), dst);
    }
  }));
  return result;
}
