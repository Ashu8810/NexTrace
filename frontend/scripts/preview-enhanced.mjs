// A separate local Vite server/cache, preserving an existing original-fixture dev server.
import { createServer } from 'vite'
import { fileURLToPath } from 'node:url'
const root=fileURLToPath(new URL('..',import.meta.url))
const server=await createServer({root,cacheDir:'node_modules/.vite-territory',clearScreen:false,
  server:{host:'127.0.0.1',port:Number(process.env.NEXTRACE_PREVIEW_PORT||5174),strictPort:true}})
await server.listen()
server.printUrls()
