import path from 'node:path'
import { fileURLToPath } from 'node:url'
import fs from 'node:fs/promises'
import { BrowserWindow, app } from 'electron'

const currentDir = path.dirname(fileURLToPath(import.meta.url))
const projectRoot = path.resolve(currentDir, '..', '..')
const smokeReportPath = process.env.FLEX_SMOKE_REPORT_PATH
const smokeScreenshotPath = process.env.FLEX_SMOKE_SCREENSHOT_PATH
const shouldSmoke = process.env.FLEX_SMOKE === '1'

async function createWindow(): Promise<void> {
  const window = new BrowserWindow({
    width: 1440,
    height: 940,
    minWidth: 1120,
    minHeight: 760,
    title: 'FLEX Twin Studio',
    backgroundColor: '#0e1116',
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      preload: path.join(currentDir, 'preload.cjs'),
    },
  })

  const devServerUrl = process.env.VITE_DEV_SERVER_URL
  if (devServerUrl != null && devServerUrl.length > 0) {
    await window.loadURL(devServerUrl)
    if (shouldSmoke) await runSmokeCheck(window)
    return
  }

  await window.loadFile(path.join(projectRoot, 'dist', 'renderer', 'index.html'))
  if (shouldSmoke) await runSmokeCheck(window)
}

async function runSmokeCheck(window: BrowserWindow): Promise<void> {
  await new Promise(resolve => setTimeout(resolve, 3000))
  const pageState = await window.webContents.executeJavaScript(`
    (() => {
      const canvas = document.querySelector('canvas')
      const shell = document.querySelector('.app-shell')
      return {
        hasShell: shell != null,
        hasCanvas: canvas != null,
        canvasWidth: canvas?.width ?? 0,
        canvasHeight: canvas?.height ?? 0,
        text: document.body.innerText.slice(0, 400)
      }
    })()
  `)
  const image = await window.webContents.capturePage()
  if (smokeScreenshotPath != null && smokeScreenshotPath.length > 0) {
    await fs.mkdir(path.dirname(smokeScreenshotPath), { recursive: true })
    await fs.writeFile(smokeScreenshotPath, image.toPNG())
  }
  const bitmap = image.toBitmap()
  let sampled = 0
  let brightPixels = 0
  for (let index = 0; index < bitmap.length; index += 400) {
    const b = bitmap[index]
    const g = bitmap[index + 1]
    const r = bitmap[index + 2]
    if (r + g + b > 90) brightPixels += 1
    sampled += 1
  }
  const failures: string[] = []
  if (!pageState.hasShell) failures.push('App shell was not rendered.')
  if (!pageState.hasCanvas) failures.push('Three canvas was not rendered.')
  if (pageState.canvasWidth < 640 || pageState.canvasHeight < 400) failures.push('Canvas size is too small.')
  if (brightPixels < 16) failures.push('Captured page appears blank or nearly blank.')

  const report = {
    ok: failures.length === 0,
    pageState,
    sampled,
    brightPixels,
    failures,
  }
  if (smokeReportPath != null && smokeReportPath.length > 0) {
    await fs.mkdir(path.dirname(smokeReportPath), { recursive: true })
    await fs.writeFile(smokeReportPath, JSON.stringify(report, null, 2))
  }
  if (failures.length > 0) process.exitCode = 1
  app.quit()
}

app.whenReady().then(createWindow)

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit()
})

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) {
    void createWindow()
  }
})

