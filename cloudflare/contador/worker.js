// El contador de descargas de Cátodo: entrega lo que hay en el almacén de audio (R2, el
// bucket catodo-audio) en audio.catodo.es y apunta cada petición de un MP3 en Analytics
// Engine, para que src/audiencia.py cuente las descargas según la guía IAB v2.3.
//
// Lo que entrega es igual que lo que daba el dominio de R2: mismo contenido, cabeceras,
// rangos (206), HEAD y peticiones condicionales. Apuntar nunca puede impedir la descarga:
// si falla, se entrega igual.
//
// De cada petición de un MP3 se apunta el episodio, la app (User-Agent), el país, la red
// (número de AS, para descartar centros de datos), el rango pedido y una huella de la
// conexión: SHA-256 de (sal del día, IP, User-Agent), recortada. La sal sale de un secreto
// del Worker (SECRETO_HUELLA) y de la fecha UTC, así que la huella de una misma persona
// cambia cada día y no se puede volver a la IP. La IP no se guarda nunca; las IPv6 se
// recortan a /64, como pide IAB.
//
// Columnas en Analytics Engine (dataset catodo_descargas), en este orden:
//   index1  clave del objeto (episodios/catodo-AAAA-MM-DD-xxxx.mp3)
//   blob1   clave del objeto        blob2  método (GET, HEAD)     blob3  User-Agent
//   blob4   huella del día          blob5  país (ISO)            blob6  Referer (solo el host)
//   double1 primer byte entregado   double2 último byte entregado (incluido)
//   double3 tamaño del fichero      double4 estado HTTP           double5 número de AS
//   double6 versión de este formato

const VERSION = 1;  // double6: por si un día cambia lo que se apunta

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const clave = decodeURIComponent(url.pathname.slice(1));
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response("Método no permitido", { status: 405, headers: { Allow: "GET, HEAD" } });
    }
    if (!clave) return new Response("No encontrado", { status: 404 });

    const [respuesta, entregado] = await entregar(request, env, clave);
    if (clave.endsWith(".mp3")) {
      ctx.waitUntil(apuntar(request, env, clave, respuesta.status, entregado).catch(() => {}));
    }
    return respuesta;
  },
};

// [respuesta, [primer byte, último byte, tamaño]] de lo que se entrega (-1, -1 si nada).
export async function entregar(request, env, clave) {
  const nada = (tamano = 0) => [-1, -1, tamano];
  if (request.method === "HEAD") {
    const objeto = await env.AUDIO.head(clave);
    if (!objeto) return [new Response(null, { status: 404 }), nada()];
    const cabeceras = cabecerasDe(objeto);
    cabeceras.set("Content-Length", String(objeto.size));
    return [new Response(null, { status: 200, headers: cabeceras }), nada(objeto.size)];
  }

  let objeto;
  try {
    // Con If-Range no se sabe si el rango sigue valiendo: se entrega entero (lo permite HTTP).
    const rango = request.headers.has("If-Range") ? undefined : request.headers;
    objeto = await env.AUDIO.get(clave, { range: rango, onlyIf: request.headers });
  } catch (e) {
    if (String(e && e.message).includes("(10039)")) {  // rango imposible
      const cabeza = await env.AUDIO.head(clave);
      const tamano = cabeza ? cabeza.size : 0;
      return [new Response(null, { status: 416, headers: { "Content-Range": `bytes */${tamano}` } }), nada(tamano)];
    }
    throw e;
  }
  if (!objeto) return [new Response("No encontrado", { status: 404 }), nada()];

  const cabeceras = cabecerasDe(objeto);
  if (!("body" in objeto) || !objeto.body) {
    // No se cumple la condición: 304 si era If-None-Match/If-Modified-Since, 412 si no.
    const noModificado = request.headers.has("If-None-Match") || request.headers.has("If-Modified-Since");
    return [new Response(null, { status: noModificado ? 304 : 412, headers: cabeceras }), nada(objeto.size)];
  }
  const r = objeto.range;
  if (r && typeof r.offset === "number" && typeof r.length === "number" && r.length > 0 && r.length < objeto.size) {
    const fin = r.offset + r.length - 1;
    cabeceras.set("Content-Range", `bytes ${r.offset}-${fin}/${objeto.size}`);
    return [new Response(objeto.body, { status: 206, headers: cabeceras }), [r.offset, fin, objeto.size]];
  }
  // El tamaño (Content-Length) lo pone el propio Workers: el cuerpo de R2 tiene longitud conocida.
  return [new Response(objeto.body, { status: 200, headers: cabeceras }), [0, objeto.size - 1, objeto.size]];
}

function cabecerasDe(objeto) {
  const cabeceras = new Headers();
  objeto.writeHttpMetadata(cabeceras);
  cabeceras.set("ETag", objeto.httpEtag);
  cabeceras.set("Accept-Ranges", "bytes");
  if (objeto.uploaded) cabeceras.set("Last-Modified", objeto.uploaded.toUTCString());
  return cabeceras;
}

export async function apuntar(request, env, clave, estado, [inicio, fin, tamano]) {
  if (!env.DESCARGAS) return;
  const cf = request.cf || {};
  const ua = (request.headers.get("User-Agent") || "").slice(0, 400);
  env.DESCARGAS.writeDataPoint({
    indexes: [clave.slice(0, 96)],
    blobs: [clave, request.method, ua, await huella(env, request, ua), cf.country || "",
            hostDe(request.headers.get("Referer"))],
    doubles: [inicio, fin, tamano, estado, Number(cf.asn) || 0, VERSION],
  });
}

export async function huella(env, request, ua, ahora = new Date()) {
  const ip = recortarIp(request.headers.get("CF-Connecting-IP") || "");
  const dia = ahora.toISOString().slice(0, 10);
  const texto = `${env.SECRETO_HUELLA || ""}|${dia}|${ip}|${ua}`;
  const resumen = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(texto));
  return [...new Uint8Array(resumen)].slice(0, 12).map((b) => b.toString(16).padStart(2, "0")).join("");
}

// IPv4 entera; IPv6 recortada a sus primeros 64 bits (IAB v2.3).
export function recortarIp(ip) {
  if (!ip.includes(":")) return ip;
  let [cabeza, cola] = ip.split("::");
  const partes = cabeza ? cabeza.split(":") : [];
  if (cola !== undefined) {
    const resto = cola ? cola.split(":") : [];
    while (partes.length + resto.length < 8) partes.push("0");
    partes.push(...resto);
  }
  return partes.slice(0, 4).map((p) => (p || "0").toLowerCase().replace(/^0+(?=.)/, "")).join(":");
}

function hostDe(referer) {
  try {
    return referer ? new URL(referer).host : "";
  } catch {
    return "";
  }
}
