// Runs the prototype's own feats() and train() on given counts, outside the browser.
// Usage: node prototype_model.cjs <index.html> <input.json> ; prints JSON
const fs = require('fs');
const [html, input] = process.argv.slice(2);
const src = fs.readFileSync(html, 'utf8'), from = src.indexOf("const FN=['Last month'"), to = src.indexOf('const rank=v=>');
if (from < 0 || to < from) throw new Error('Prototype has changed: model code not found.');
const { nx, ny, first, counts, months, fit } = JSON.parse(fs.readFileSync(input, 'utf8'));
const { feats, train } = new Function('NX', 'NY', 'N', src.slice(from, to) + ';return {feats,train}')(nx, ny, nx * ny);
const C = counts.map(r => Float32Array.from(r)); C.m0 = first;
console.log(JSON.stringify(months.map(t => ({ t, features: [...feats(C, t)],
  forecast: fit ? [...train(C, 12, t).predict(feats(C, t))] : null }))));
