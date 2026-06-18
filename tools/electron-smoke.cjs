const fs = require('fs/promises')
const path = require('path')
const { app, BrowserWindow } = require('electron')

const targetUrl = process.env.SMOKE_URL || 'http://127.0.0.1:5174'
const timeoutMs = Number(process.env.SMOKE_TIMEOUT_MS || 15000)
const screenshotPath = process.env.SMOKE_SCREENSHOT_PATH
app.disableHardwareAcceleration()
app.setPath('userData', path.resolve(__dirname, '..', '.tmp', 'electron-smoke-user-data'))
app.commandLine.appendSwitch('disable-gpu')
app.commandLine.appendSwitch('disable-gpu-compositing')
const resourceEvents = []
const consoleErrors = []

function delay(ms) {
  return new Promise(resolve => setTimeout(resolve, ms))
}

function withTimeout(promise, label) {
  let timer
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error(`${label} timed out after ${timeoutMs}ms`)), timeoutMs)
  })
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer))
}

async function runSmoke() {
  const win = new BrowserWindow({
    width: 1280,
    height: 820,
    show: false,
    webPreferences: {
      backgroundThrottling: false,
    },
  })

  win.webContents.session.webRequest.onCompleted(details => {
    if (/\.(glb|hdr)(\?|$)/i.test(details.url)) {
      resourceEvents.push({
        url: details.url,
        statusCode: details.statusCode,
      })
    }
  })

  win.webContents.on('console-message', (...args) => {
    const event = args[0]
    const level = typeof event?.level === 'number' ? event.level : typeof args[1] === 'number' ? args[1] : 0
    const message =
      typeof event?.message === 'string' ? event.message : typeof args[2] === 'string' ? args[2] : ''
    if (level >= 3 && !/favicon|Electron Security Warning|THREE\.WebGLProgram/i.test(message)) {
      consoleErrors.push(message)
    }
  })

  await withTimeout(win.loadURL(targetUrl), 'loadURL')
  await delay(3000)

  const pageState = await win.webContents.executeJavaScript(`
    (() => {
      const canvas = document.querySelector('canvas')
      const appShell = document.querySelector('.app-shell')
      return {
        title: document.title,
        hasCanvas: canvas != null,
        canvasWidth: canvas?.width ?? 0,
        canvasHeight: canvas?.height ?? 0,
        hasAppShell: appShell != null,
        bodyText: document.body.innerText.slice(0, 500)
      }
    })()
  `)

  const image = await win.webContents.capturePage()
  if (screenshotPath != null && screenshotPath.length > 0) {
    await fs.mkdir(path.dirname(screenshotPath), { recursive: true })
    await fs.writeFile(screenshotPath, image.toPNG())
  }
  const bitmap = image.toBitmap()
  let sampled = 0
  let brightPixels = 0
  for (let i = 0; i < bitmap.length; i += 400) {
    const b = bitmap[i]
    const g = bitmap[i + 1]
    const r = bitmap[i + 2]
    if (r + g + b > 90) brightPixels += 1
    sampled += 1
  }

  const loadedAssets = resourceEvents.filter(item => item.statusCode >= 200 && item.statusCode < 300)
  const failedAssets = resourceEvents.filter(item => item.statusCode >= 400)
  const result = {
    url: targetUrl,
    pageState,
    loadedAssets,
    failedAssets,
    consoleErrors,
    sampledPixels: sampled,
    brightPixels,
  }

  const failures = []
  if (!pageState.hasAppShell) failures.push('App shell was not rendered.')
  if (!pageState.hasCanvas) failures.push('Three canvas was not rendered.')
  if (pageState.canvasWidth < 640 || pageState.canvasHeight < 400) failures.push('Canvas size is too small.')
  if (brightPixels < 16) failures.push('Captured page appears blank or nearly blank.')
  if (failedAssets.length > 0) failures.push(`Some 3D/HDR assets failed to load: ${JSON.stringify(failedAssets)}`)
  if (consoleErrors.length > 0) failures.push(`Console errors were emitted: ${JSON.stringify(consoleErrors)}`)

  console.log(JSON.stringify(result, null, 2))
  if (failures.length > 0) {
    failures.forEach(failure => console.error(`FAIL ${failure}`))
    win.destroy()
    app.exit(1)
  } else {
    console.log('PASS Electron smoke test rendered the FLEX workbench.')
    win.destroy()
    app.exit(0)
  }
}

app.whenReady()
  .then(runSmoke)
  .catch(error => {
    console.error(error)
    app.exit(1)
  })
