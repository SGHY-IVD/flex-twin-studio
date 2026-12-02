// Only startup asks for a byte counter. Later selections keep the ordinary arrayBuffer path.
async function readResponse(response, onProgress) {
  if (!onProgress || !response.body) return response.arrayBuffer();
  const encoding = response.headers.get('content-encoding');
  const length = Number(response.headers.get('content-length'));
  const totalBytes = (!encoding || encoding === 'identity') && Number.isSafeInteger(length) && length > 0 ? length : 0;
  const reader = response.body.getReader();
  const chunks = [];
  let bytes = 0;
  onProgress({bytes, totalBytes});
  try {
    for (;;) {
      const {done, value} = await reader.read();
      if (done) break;
      chunks.push(value);
      bytes += value.byteLength;
      onProgress({bytes, totalBytes});
    }
  } finally {
    reader.releaseLock();
  }
  const all = new Uint8Array(bytes);
  let offset = 0;
  for (const part of chunks) {
    all.set(part, offset);
    offset += part.byteLength;
  }
  return all.buffer;
}
