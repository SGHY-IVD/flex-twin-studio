import { contextBridge } from 'electron'

contextBridge.exposeInMainWorld('flexDigitalTwin', {
  version: '0.1.0',
})
