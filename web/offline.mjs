// Folds the built site into one page that opens with a double-click: no server, no internet. Run with: npm run offline
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";

const read = (f, as = "utf8") => readFileSync(`dist/${f}`, as);
const swap = (text, from, to) => { // exactly once, or the page would quietly be missing a part
  if (text.split(from).length !== 2) throw new Error(`Expected one ${from}`);
  return text.replace(from, () => to);
};
const text = (id, body) => `<script type="text/plain" id="${id}">${body.replaceAll("<", "\\u003c")}</script>`;
const code = (js) => js.replace(/<(?=\/script|!--|script)/gi, "\\x3c"); // or the page would end early

let page = read("index.html");
const [, script] = page.match(/src="\/(assets\/index-[^"]+\.js)"/), [, style] = page.match(/href="\/(assets\/index-[^"]+\.css)"/);
const worker = `assets/${readdirSync("dist/assets").find((f) => f.startsWith("maplibre-gl-worker"))}`;

const css = read(style).replace(/url\(\/(assets\/[^)]+\.woff2)\)/g, (_, f) => `url(data:font/woff2;base64,${read(f, "base64")})`);
// A browser will not start a worker from a file on disk, but will from text the page already holds.
const js = swap(read(script), `\`/${worker}\``, `URL.createObjectURL(new Blob([JSON.parse('"'+document.getElementById("offline-worker").textContent+'"')],{type:"text/javascript"}))`);

page = page.replace(/<meta http-equiv="Content-Security-Policy"[^>]*>/, // it can read itself and connect to nothing else
  `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' blob:; style-src 'unsafe-inline'; font-src data:; img-src data: blob:; worker-src blob: data:; connect-src blob:; base-uri 'none'; form-action 'none'">`);
page = page.replace(/<link rel="icon"[^>]*>/, () => `<link rel="icon" href="data:image/svg+xml;base64,${read("icon.svg", "base64")}">`);
page = page.replace(/<link rel="stylesheet"[^>]*>/, () => `<style>${css}</style>`).replace(/<script type="module"[^>]*><\/script>/, "");
page = swap(page, "</body>", [
  text("offline-release", read("data/release.json")), text("offline-streets", read("data/streets.json")),
  text("offline-licences", JSON.stringify(read("licences.txt"))), text("offline-worker", JSON.stringify(read(worker)).slice(1, -1)),
  `<script type="module">${code(js)}</script>`, "</body>"].join("\n"));
if (/(src|href)="\/|url\(\/assets/.test(page.replace(/<script[\s\S]*?<\/script>/g, ""))) throw new Error("The page still points at another file.");

mkdirSync("dist-offline", { recursive: true });
writeFileSync("dist-offline/lantern-durham-offline.html", page);
console.log(`dist-offline/lantern-durham-offline.html, ${(Buffer.byteLength(page) / 1e6).toFixed(1)} MB`);
