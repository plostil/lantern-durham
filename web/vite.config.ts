import { readFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

// The built site may only load its own files. The development server needs inline scripts, so it is left out there.
const policy: Plugin = {
  name: "content-policy",
  apply: "build",
  transformIndexHtml: () => [{
    tag: "meta", injectTo: "head-prepend",
    attrs: {
      "http-equiv": "Content-Security-Policy",
      content: "default-src 'self'; font-src 'self' data:; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; worker-src 'self' blob:; object-src 'none'; base-uri 'none'; form-action 'self'",
    },
  }],
};

// The build carries other people's code and a font, whose licences must travel with it.
const licences: Plugin = {
  name: "licences",
  apply: "build",
  generateBundle() {
    const files = { "MapLibre GL JS": "maplibre-gl/LICENSE.txt", React: "react/LICENSE", "React DOM": "react-dom/LICENSE",
      Scheduler: "scheduler/LICENSE", "Hanken Grotesk": "@fontsource-variable/hanken-grotesk/LICENSE" };
    const source = Object.entries(files).map(([name, f]) => `${name}\n${"=".repeat(name.length)}\n\n${readFileSync(`node_modules/${f}`, "utf8").trim()}\n`).join("\n\n");
    this.emitFile({ type: "asset", fileName: "licences.txt", source });
  },
};

export default defineConfig({
  plugins: [react(), policy, licences],
  worker: { format: "es" },
  build: { chunkSizeWarningLimit: 1400 },
});
