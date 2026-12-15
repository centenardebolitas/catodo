// Pruebas del contador: node --test cloudflare/contador (sin dependencias).
import test from "node:test";
import assert from "node:assert/strict";
import worker, { entregar, huella, recortarIp } from "./worker.js";

const CONTENIDO = new Uint8Array(1000).map((_, i) => i % 256);

// Un bucket R2 de mentira con lo justo de su API (get con rango y onlyIf, head).
function bucket(objetos = { "episodios/catodo-2026-12-15-abcd.mp3": CONTENIDO }) {
  const objeto = (clave, datos, range) => ({
    key: clave, size: datos.length, httpEtag: '"e1"', uploaded: new Date("2026-12-15T04:00:00Z"), range,
    writeHttpMetadata: (h) => h.set("Content-Type", clave.endsWith(".mp3") ? "audio/mpeg" : "image/jpeg"),
  });
  return {
    async head(clave) {
      return objetos[clave] ? objeto(clave, objetos[clave]) : null;
    },
    async get(clave, { range, onlyIf } = {}) {
      const datos = objetos[clave];
      if (!datos) return null;
      if (onlyIf && onlyIf.get("If-None-Match") === '"e1"') return objeto(clave, datos);
      let inicio = 0, fin = datos.length - 1;
      const m = range && /bytes=(\d*)-(\d*)/.exec(range.get("Range") || "");
      if (m) {
        if (m[1] === "") { inicio = datos.length - Number(m[2]); } else {
          inicio = Number(m[1]);
          if (m[2] !== "") fin = Math.min(Number(m[2]), datos.length - 1);
        }
        if (inicio >= datos.length) throw new Error("get: The requested range is not satisfiable (10039)");
      }
      const parte = datos.slice(inicio, fin + 1);
      return { ...objeto(clave, datos, m ? { offset: inicio, length: parte.length } : undefined),
               body: new Blob([parte]).stream() };
    },
  };
}

function entorno() {
  const puntos = [];
  return { puntos, env: { AUDIO: bucket(), SECRETO_HUELLA: "s", DESCARGAS: { writeDataPoint: (p) => puntos.push(p) } } };
}

async function pedir(env, ruta, opciones = {}) {
  const esperas = [];
  const ctx = { waitUntil: (p) => esperas.push(p) };
  const peticion = new Request(`https://audio.catodo.es/${ruta}`, opciones);
  Object.defineProperty(peticion, "cf", { value: { country: "ES", asn: 3352 } });
  const r = await worker.fetch(peticion, env, ctx);
  await Promise.all(esperas);
  return r;
}

test("entrega el MP3 entero con sus cabeceras y lo apunta", async () => {
  const { env, puntos } = entorno();
  const r = await pedir(env, "episodios/catodo-2026-12-15-abcd.mp3", { headers: { "User-Agent": "AppleCoreMedia/1.0", "CF-Connecting-IP": "1.2.3.4" } });
  assert.equal(r.status, 200);
  assert.equal(r.headers.get("Content-Type"), "audio/mpeg");
  assert.equal(r.headers.get("Accept-Ranges"), "bytes");
  assert.equal(r.headers.get("ETag"), '"e1"');
  assert.equal((await r.arrayBuffer()).byteLength, 1000);
  assert.equal(puntos.length, 1);
  const p = puntos[0];
  assert.deepEqual(p.indexes, ["episodios/catodo-2026-12-15-abcd.mp3"]);
  assert.equal(p.blobs[1], "GET");
  assert.equal(p.blobs[2], "AppleCoreMedia/1.0");
  assert.equal(p.blobs[4], "ES");
  assert.deepEqual(p.doubles.slice(0, 5), [0, 999, 1000, 200, 3352]);
  assert.ok(!JSON.stringify(p).includes("1.2.3.4"), "la IP no se guarda");
});

test("rango: 206 con Content-Range y lo entregado", async () => {
  const { env, puntos } = entorno();
  const r = await pedir(env, "episodios/catodo-2026-12-15-abcd.mp3", { headers: { Range: "bytes=100-199" } });
  assert.equal(r.status, 206);
  assert.equal(r.headers.get("Content-Range"), "bytes 100-199/1000");
  const cuerpo = new Uint8Array(await r.arrayBuffer());
  assert.equal(cuerpo.length, 100);
  assert.equal(cuerpo[0], 100);
  assert.deepEqual(puntos[0].doubles.slice(0, 4), [100, 199, 1000, 206]);
});

test("rango imposible: 416", async () => {
  const { env } = entorno();
  const r = await pedir(env, "episodios/catodo-2026-12-15-abcd.mp3", { headers: { Range: "bytes=5000-" } });
  assert.equal(r.status, 416);
  assert.equal(r.headers.get("Content-Range"), "bytes */1000");
});

test("HEAD: tamaño sin cuerpo, apuntado como HEAD (el informe lo descarta)", async () => {
  const { env, puntos } = entorno();
  const r = await pedir(env, "episodios/catodo-2026-12-15-abcd.mp3", { method: "HEAD" });
  assert.equal(r.status, 200);
  assert.equal(r.headers.get("Content-Length"), "1000");
  assert.equal(puntos[0].blobs[1], "HEAD");
  assert.deepEqual(puntos[0].doubles.slice(0, 2), [-1, -1]);
});

test("condicional: 304 sin cuerpo", async () => {
  const { env } = entorno();
  const r = await pedir(env, "episodios/catodo-2026-12-15-abcd.mp3", { headers: { "If-None-Match": '"e1"' } });
  assert.equal(r.status, 304);
});

test("lo que no es MP3 se entrega sin apuntarlo; lo que no existe da 404", async () => {
  const { env, puntos } = entorno();
  env.AUDIO = bucket({ "episodios/portada.jpg": new Uint8Array(10) });
  assert.equal((await pedir(env, "episodios/portada.jpg")).status, 200);
  assert.equal((await pedir(env, "nada.mp3")).status, 404);
  assert.equal(puntos.length, 1, "solo el 404 del MP3");
  assert.equal(puntos[0].doubles[3], 404);
});

test("otros métodos: 405", async () => {
  const { env } = entorno();
  assert.equal((await pedir(env, "episodios/catodo-2026-12-15-abcd.mp3", { method: "POST" })).status, 405);
});

test("si apuntar falla, la descarga sale igual", async () => {
  const { env } = entorno();
  env.DESCARGAS = { writeDataPoint: () => { throw new Error("roto"); } };
  const r = await pedir(env, "episodios/catodo-2026-12-15-abcd.mp3");
  assert.equal(r.status, 200);
  assert.equal((await r.arrayBuffer()).byteLength, 1000);
});

test("huella: cambia con el día y con la app, no con el puerto de la misma IPv6 /64", async () => {
  const env = { SECRETO_HUELLA: "s" };
  const pet = (ip) => new Request("https://audio.catodo.es/x.mp3", { headers: { "CF-Connecting-IP": ip } });
  const dia = new Date("2026-12-15T10:00:00Z");
  const a = await huella(env, pet("2a01:4f8:1:2:aaaa::1"), "App", dia);
  assert.equal(a, await huella(env, pet("2a01:4f8:1:2:bbbb::9"), "App", dia));
  assert.notEqual(a, await huella(env, pet("2a01:4f8:1:2:aaaa::1"), "Otra", dia));
  assert.notEqual(a, await huella(env, pet("2a01:4f8:1:2:aaaa::1"), "App", new Date("2026-12-16T10:00:00Z")));
  assert.equal(a.length, 24);
});

test("recortarIp", () => {
  assert.equal(recortarIp("1.2.3.4"), "1.2.3.4");
  assert.equal(recortarIp("2a01:04f8:0001:0002:aaaa::1"), "2a01:4f8:1:2");
  assert.equal(recortarIp("2a01:4f8::1"), "2a01:4f8:0:0");
  assert.equal(recortarIp("::1"), "0:0:0:0");
});
