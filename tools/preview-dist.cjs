const http = require('http')
const fs = require('fs')
const path = require('path')

const args = process.argv.slice(2)
const portArgIndex = args.findIndex(arg => arg === '--port')
const port = Number(
  portArgIndex >= 0 ? args[portArgIndex + 1] : process.env.PORT || 5175
)
const host = process.env.HOST || '127.0.0.1'
const root = path.resolve(process.cwd(), 'dist/renderer')

const contentTypes = {
  '.css': 'text/css;charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.hdr': 'application/octet-stream',
  '.html': 'text/html;charset=utf-8',
  '.jpeg': 'image/jpeg',
  '.jpg': 'image/jpeg',
  '.js': 'text/javascript;charset=utf-8',
  '.json': 'application/json;charset=utf-8',
  '.png': 'image/png',
  '.svg': 'image/svg+xml;charset=utf-8',
}

function resolveRequestPath(req) {
  let urlPath = '/'
  try {
    urlPath = decodeURIComponent((req.url || '/').split('?')[0])
  } catch {
    urlPath = '/'
  }

  if (urlPath === '/' || urlPath === '') return path.join(root, 'index.html')
  return path.resolve(root, `.${urlPath.replace(/\\/g, '/')}`)
}

const server = http.createServer((req, res) => {
  const requestedPath = resolveRequestPath(req)
  if (!requestedPath.startsWith(root)) {
    res.writeHead(403)
    res.end('Forbidden')
    return
  }

  fs.stat(requestedPath, (statError, stat) => {
    const filePath = statError || !stat.isFile()
      ? path.join(root, 'index.html')
      : requestedPath

    fs.readFile(filePath, (readError, data) => {
      if (readError) {
        res.writeHead(404)
        res.end('Not found')
        return
      }

      res.writeHead(200, {
        'Cache-Control': 'no-cache',
        'Content-Type': contentTypes[path.extname(filePath).toLowerCase()] || 'application/octet-stream',
      })
      res.end(data)
    })
  })
})

server.listen(port, host, () => {
  console.log(`FLEX Twin Studio web preview: http://${host}:${port}/`)
})
