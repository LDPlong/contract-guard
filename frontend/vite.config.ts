import { readdirSync, readFileSync } from 'node:fs'
import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [
    vue(),
    {
      name: 'pdfjs-cmaps',
      apply: 'build',
      generateBundle() {
        // PDF.js 按原文件名按需读取映射表，保留同目录的 Adobe 许可。
        const dir = new URL('./node_modules/pdfjs-dist/cmaps/', import.meta.url)
        for (const name of readdirSync(dir)) {
          if (!name.endsWith('.bcmap') && name !== 'LICENSE') continue
          this.emitFile({
            type: 'asset',
            fileName: `assets/cmaps/${name}`,
            source: readFileSync(new URL(name, dir)),
          })
        }
      },
    },
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    proxy: {
      // 后端契约前缀固定 /api/v1，见文档 8 节
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
