import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

const here = fileURLToPath(new URL('./src/jsx-runtime.ts', import.meta.url))

export default defineConfig({
  plugins: [react({ jsxImportSource: 'lang' }), tailwindcss()],
  resolve: { alias: [{ find: /^lang(\/jsx-(dev-)?runtime)?$/, replacement: here }] }, // src/jsx-runtime.ts puts Hindi on the screen
  server: { proxy: { '/api': process.env.PROOFLINE_API ?? 'http://127.0.0.1:8766' } },
  test: { environment: 'jsdom', globals: true },
})
