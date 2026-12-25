// node tools/prueba_mando.cjs : mando.js sin navegador (mapas, reportes y sensaciones)
const fs = require("fs"), path = require("path"), assert = require("assert");
const raiz = path.join(__dirname, "..");
global.window = global;
global.localStorage = { getItem: () => null };
global.addEventListener = () => {};
global.document = { addEventListener() {}, getElementById: () => null };
Object.defineProperty(global, "navigator", { value: {}, configurable: true });
(0, eval)(fs.readFileSync(path.join(raiz, "mando.js"), "utf8"));

const { JUEGOS, TACTO, armar } = mhwMando;
const html = fs.readFileSync(path.join(raiz, "index.html"), "utf8");
const teclas = [...html.match(/const KEYS = \{([\s\S]*?)\};/)[1].matchAll(/(\w+): \[/g)].map(m => m[1]);
const dir = path.join(raiz, "src/arcade/games");
const juegos = fs.readdirSync(dir).filter(g => fs.existsSync(path.join(dir, g, "game.toml")));
const ayuda = fs.readFileSync(path.join(raiz, "src/arcade/pixelkit/mando.py"), "utf8");
for (const g of juegos) {
  assert(JUEGOS[g], g + " no tiene mapa de mando");
  assert(ayuda.includes('"' + g + '": "'), g + " no explica su mando");
  for (const t of Object.values(JUEGOS[g].bot)) assert(teclas.includes(t), g + ": tecla desconocida " + t);
}
const fx = [...fs.readFileSync(path.join(raiz, "sonido.js"), "utf8").match(/const FX = \{([\s\S]*?)\n  \};/)[1].matchAll(/^    (\w+): /gm)].map(m => m[1]);
assert(fx.length > 30);
for (const n of fx) if (n !== "tiro") assert(TACTO[n], "no se siente: " + n);     // el tiro lo lleva el gatillo
for (const [n, h] of Object.entries(TACTO)) for (const [f, g, ms] of Array.isArray(h[0]) ? h : [h])
  assert(f >= 0 && f <= 1 && g >= 0 && g <= 1 && ms >= 35 && ms <= 450, n);

const libre = [5, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [id, d] = armar(1, 0.5, libre, [2, 45, 125, 220, 0, 0, 0, 0, 0, 0, 0], [1, 2, 3]);
assert.deepStrictEqual([id, d.length, d[2], d[3], [...d.slice(10, 14)], d[21], [...d.slice(44)]], [2, 47, 255, 127, [2, 45, 125, 220], 5, [1, 2, 3]]);
console.log("OK     mando: " + juegos.length + " juegos, " + Object.keys(TACTO).length + " sensaciones");
