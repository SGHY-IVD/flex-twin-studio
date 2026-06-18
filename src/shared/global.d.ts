export {}

declare global {
  interface Window {
    readonly flexDigitalTwin?: {
      readonly version: string
    }
  }
}
