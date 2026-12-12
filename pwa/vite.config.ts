import { defineConfig } from "vite";

// La PWA se sirve en /checar/ desde Django (WhiteNoise, carpeta web/).
export default defineConfig({
  base: "/checar/",
  build: {
    outDir: "../web/checar",
    emptyOutDir: true,
    rollupOptions: { input: { index: "index.html", sw: "src/sw.ts" }, output: { entryFileNames: (c) => (c.name === "sw" ? "sw.js" : "assets/[name]-[hash].js") } },
  },
  test: { environment: "node" },
});
