import { builtinModules } from 'node:module'
import { defineConfig } from 'vite'

const external = ['electron', ...builtinModules, ...builtinModules.map(moduleName => `node:${moduleName}`)]

export default defineConfig({
  build: {
    ssr: true,
    target: 'node22',
    outDir: 'dist/main',
    emptyOutDir: true,
    rollupOptions: {
      input: {
        main: 'src/main/main.ts',
        preload: 'src/main/preload.ts',
      },
      output: {
        entryFileNames: '[name].cjs',
        format: 'cjs',
      },
      external,
    },
  },
})
