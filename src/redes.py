"""Difusión en redes del episodio publicado: Bluesky, Instagram, Facebook, Threads, YouTube y Telegram.

Uso:
    python src/redes.py --fecha AAAA-MM-DD [--simulacro] [--solo red,red]
    python src/redes.py --semana AAAA-Www [--simulacro] [--solo red,red]   # el resumen del sábado
    python src/redes.py autorizar-youtube     # una vez, en el Mac: saca el refresh token
    python src/redes.py autorizar-threads     # una vez: token largo de Threads

Lo lanza ops cuando Ulises elige «Difundir en redes» en el aviso del episodio publicado
(catodo.preparar, src/ops.py responder): espera, si hace falta, a que el episodio esté en
catodo.es. Solo publica en las redes de `redes.activas` (config/settings.yaml)
que tengan sus credenciales. Para cada episodio:

  - Bluesky: un mensaje con el titular y una tarjeta con el enlace a la página del episodio.
  - Instagram (Reel), Facebook (vídeo de la página) y Threads: el clip vertical de la
    primera noticia (src/difusion.py), que antes se sube a R2 para que Meta lo descargue.
    Instagram va hoy por Buffer (BUFFER_API_KEY): se le sube el clip y lo publica al momento.
    Como en Instagram y en los Reels de Facebook no se puede pulsar el enlace del texto, el de la
    página del episodio va en un comentario de la cuenta (en Instagram, solo por la Graph API: el
    primer comentario de Buffer es de pago, y el plan de Cátodo es el gratuito).
  - YouTube: el episodio entero en vídeo, con sus capítulos, y el clip como Short. El vídeo
    entero entra además en la lista del pódcast del canal (`redes.youtube_podcast`).
  - Telegram: un mensaje en el canal (`redes.telegram_canal`) con el titular, los titulares y
    el enlace a la página del episodio, cuya vista previa grande (la portada) va encima.

El sábado, el resumen de la semana (src/semana.py) sale en Bluesky, Threads, Facebook y
Telegram (REDES_SEMANA): el titular, los temas y el enlace a su página, con las mismas etiquetas.

Toda red lleva etiquetas, en la forma y el número que admita (ETIQUETAS_RED): las del día,
sacadas de los temas de cada noticia, y si no hay, las fijas. Una red nueva entra en
ETIQUETAS_RED o en SIN_ETIQUETAS (con el motivo, solo si de verdad no las admite): los
tests fallan si no está en ninguna.

Lo ya publicado se apunta en R2 (difusion/FECHA.json) red a red, en cuanto sale: si se
repite, no se publica dos veces. Si una red falla, las demás siguen; al final, si alguna
ha fallado, termina con error: ops avisa y lo reintenta, y solo se repiten las que faltan.

Las credenciales llegan por el entorno (en el Mac, de .env): BLUESKY_APP_PASSWORD (la
cuenta, `redes.bluesky` de settings.yaml); META_TOKEN; THREADS_TOKEN (THREADS_USER_ID, opcional: si no, «me»);
YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET y YOUTUBE_REFRESH_TOKEN; BUFFER_API_KEY (clave personal
de publish.buffer.com › Settings › API, con permiso para subir archivos; caduca al año);
TELEGRAM_BOT_TOKEN (el del bot de @BotFather, administrador del canal con permiso para publicar).

Facebook e Instagram van con un solo token, META_TOKEN: el de un usuario del sistema del
porfolio empresarial «Cátodo» (business.facebook.com › Usuarios del sistema), que no caduca,
con la página y la cuenta de Instagram asignadas como activos. Sus ID no son secretos:
`redes.facebook_pagina` e `redes.instagram_id` de settings.yaml (o META_PAGE_ID e
INSTAGRAM_USER_ID en el entorno). Para publicar en la página se pide con él el token de la
página. El de Threads dura 60 días: se renueva solo cada semana y el renovado se guarda en
CATODO_ESTADO (en ops, el HOME del trabajo, que no se borra entre ejecuciones).
"""

import argparse
import hashlib
import html
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from comun import EPISODIOS, RAIZ, cargar_env, cargar_yaml

REDES = ["bluesky", "instagram", "facebook", "threads", "youtube", "telegram"]
CARPETA_R2 = "difusion"
AJUSTES = cargar_yaml("settings.yaml").get("redes", {})
GRAPH = f"https://graph.facebook.com/{AJUSTES.get('version_graph', 'v24.0')}"
GRAPH_VIDEO = f"https://graph-video.facebook.com/{AJUSTES.get('version_graph', 'v24.0')}"
THREADS = "https://graph.threads.net/v1.0"
BLUESKY = "https://bsky.social/xrpc"
BUFFER = "https://api.buffer.com"
BUFFER_SUBIDAS = "https://uploads.buffer.com"
TELEGRAM = "https://api.telegram.org"
ESPERA_MAX_S = 600


class ErrorRed(Exception):
    pass


class ErrorProcesado(ErrorRed):
    """Meta ha recibido el vídeo, pero no lo ha podido procesar (contenedor en ERROR o EXPIRED)."""


def pedir(metodo, url, **kwargs):
    """Una petición HTTP que, si falla, dice por qué (sin mostrar tokens)."""
    kwargs.setdefault("timeout", 120)
    r = requests.request(metodo, url, **kwargs)
    if r.status_code >= 400:
        cuerpo = re.sub(r"(access_token=)[^&\s\"]+", r"\1***", r.text[:600])
        raise ErrorRed(f"{metodo} {url.split('?')[0]}: HTTP {r.status_code}: {cuerpo}")
    return r.json() if r.content and "json" in r.headers.get("Content-Type", "") else {}


# ---------------------------------------------------------------- textos

def titulares(capitulos):
    return [c["title"] for c in capitulos if c["title"] not in ("Apertura", "Cierre")]


def url_pagina(fecha):
    return f"{cargar_yaml('podcast.yaml')['web'].rstrip('/')}/episodios/{fecha}.html"


def graphemes(texto):
    import regex
    return len(regex.findall(r"\X", texto))


def con_lista(cabecera, lista, pie, limite, medir=len):
    """cabecera + tantos titulares como quepan + pie, sin pasar de `limite`."""
    for n in range(len(lista), -1, -1):
        cuerpo = "\n".join(f"• {t}" for t in lista[:n])
        texto = "\n\n".join(p for p in (cabecera, cuerpo, pie) if p)
        if medir(texto) <= limite:
            return texto
    return cabecera[:limite]


# ---------------------------------------------------------------- etiquetas

ETIQUETAS_FIJAS = ["tecnología", "podcast"]
MAX_ETIQUETA = 20


def _comparable(texto):
    import unicodedata
    sin = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in sin if not unicodedata.combining(c))


def etiqueta(tema):
    """Un tema de la memoria como etiqueta (sin #), o None si no vale: hasta dos palabras de
    solo letras y cifras, unidas sin espacio y con la inicial en mayúscula si van en minúsculas
    («Dario Amodei» → DarioAmodei, «iPhone Duo» → iPhoneDuo; «.NET Framework», no)."""
    palabras = tema.split()
    if not 1 <= len(palabras) <= 2 or not all(re.fullmatch(r"[^\W_]+", p) for p in palabras):
        return None
    if len(palabras) > 1:
        palabras = [p[0].upper() + p[1:] if p.islower() else p for p in palabras]
    resultado = "".join(palabras)
    return resultado if len(resultado) <= MAX_ETIQUETA else None


def etiquetas_dia(datos, n):
    """Hasta `n` etiquetas del episodio: de cada noticia, en orden, el primer tema que valga
    (suele ser la empresa o la persona principal), sin repetir ni pisar las fijas."""
    vistas, elegidas = {_comparable(e) for e in ETIQUETAS_FIJAS}, []
    if n <= 0:
        return elegidas
    for temas in datos.get("temas") or []:
        for tema in temas:
            candidata = etiqueta(tema)
            if candidata and _comparable(candidata) not in vistas:
                vistas.add(_comparable(candidata))
                elegidas.append(candidata)
                break
        if len(elegidas) >= n:
            break
    return elegidas


def almohadillas(etiquetas):
    return " ".join(f"#{e}" for e in etiquetas)


def facetas_bluesky(texto):
    """Las #etiquetas del texto como facetas de Bluesky (posiciones en bytes UTF-8): sin
    ellas, Bluesky no las trata como etiquetas ni las buscan sus feeds."""
    facetas = []
    for m in re.finditer(r"(?<![\w#])#([^\W_][\w]*)", texto):
        inicio = len(texto[:m.start()].encode())
        facetas.append({"index": {"byteStart": inicio, "byteEnd": inicio + len(m.group(0).encode())},
                        "features": [{"$type": "app.bsky.richtext.facet#tag", "tag": m.group(1)}]})
    return facetas


def tema_threads(datos):
    """El tema del post en Threads (solo admite uno): el fijo de `redes.threads_tema` en
    settings.yaml si lo hay (uno general como «Tecnología» lo sigue mucha más gente que el de
    una noticia) y, si no, la etiqueta de la primera noticia."""
    fijo = (AJUSTES.get("threads_tema") or "").strip()
    if fijo:
        return fijo
    dia = etiquetas_dia(datos, 1)
    return dia[0] if dia else None


def etiquetas_bluesky(datos):
    """Las candidatas, de más a menos importante: primero las fijas (en Bluesky las etiquetas
    sirven para que te encuentren los feeds por tema y la búsqueda, y #tecnología es la de los
    que siguen tecnología en español; una de empresa, como #OpenAI, se pierde entre las de
    inglés) y luego la de la primera noticia. texto_bluesky quita del final las que no quepan."""
    return ETIQUETAS_FIJAS + etiquetas_dia(datos, 1)


def etiquetas_meta(datos):
    """Instagram y Facebook: 3 del día y las fijas (Instagram admite como mucho 5)."""
    return etiquetas_dia(datos, 5 - len(ETIQUETAS_FIJAS)) + ETIQUETAS_FIJAS


def etiquetas_telegram(datos):
    """Como Facebook: 3 del día y las fijas, al final del texto (en Telegram se pueden pulsar)."""
    return etiquetas_meta(datos)


def etiquetas_threads(datos):
    tema = tema_threads(datos)
    return [tema] if tema else []


# ---------------------------------------------------------------- textos

def texto_bluesky(datos):
    """Caben 300 caracteres. Los titulares van antes que las etiquetas: se quitan etiquetas del
    final hasta que quepan todos, pero siempre queda una; si ni así caben, se quitan titulares."""
    cabecera = f"{datos['titulo']}\n\nEpisodio {datos['publicacion']['numero']} de Cátodo 🎧"
    lista, etiquetas = titulares(datos["capitulos"]), etiquetas_bluesky(datos)
    for n in range(len(etiquetas), 1, -1):
        texto = con_lista(cabecera, lista, almohadillas(etiquetas[:n]), 300, graphemes)
        if texto.count("\n• ") + texto.startswith("• ") == len(lista):
            return texto
    return con_lista(cabecera, lista, almohadillas(etiquetas[:1]), 300, graphemes)


AVISO_IA_CORTO = "Guion y voz generados con IA y revisados por personas."


# En los Reels solo se ve la primera línea del texto (el resto, tras «más»), y en Instagram no se
# puede pulsar ningún enlace salvo el del perfil: por eso cómo escuchar el episodio entero va lo primero.
LLAMADA_INSTAGRAM = "🎧 El episodio completo, en el enlace del perfil o buscando «Cátodo» en tu app de pódcast."


def texto_instagram(datos):
    pie = f"{AVISO_IA_CORTO}\n\n{almohadillas(etiquetas_meta(datos))}"
    return con_lista(f"{LLAMADA_INSTAGRAM}\n\n{datos['titulo']}\n\nHoy en Cátodo:", titulares(datos["capitulos"]),
                     pie, 2200)


def texto_facebook(datos):
    pie = (f"🎧 Escúchalo entero: {url_pagina(datos['fecha'])}\n\n{AVISO_IA_CORTO}\n\n"
           f"{almohadillas(etiquetas_meta(datos))}")
    return con_lista(f"{datos['titulo']}\n\nHoy en Cátodo:", titulares(datos["capitulos"]), pie, 5000)


def texto_threads(datos):
    pie = f"🎧 {url_pagina(datos['fecha'])}"
    return con_lista(datos["titulo"], titulares(datos["capitulos"]), pie, 500)


# Un mensaje de Telegram admite 4096 caracteres una vez quitado el HTML: midiendo con él, sobra.
MAX_TELEGRAM = 4096


def texto_telegram(datos):
    """En HTML de la Bot API (lo que viene del episodio va escapado). La portada no va en el texto:
    es la vista previa del enlace, grande y encima (ver telegram)."""
    cabecera = f"<b>{html.escape(datos['titulo'])}</b>\n\nEpisodio {datos['publicacion']['numero']} de Cátodo"
    pie = (f'🎧 <a href="{url_pagina(datos["fecha"])}">Escúchalo entero, con las fuentes</a>\n\n'
           f"{AVISO_IA_CORTO}\n\n{almohadillas(etiquetas_telegram(datos))}")
    return con_lista(cabecera, [html.escape(t) for t in titulares(datos["capitulos"])], pie, MAX_TELEGRAM)


def titulo_youtube(datos):
    sufijo = f" | Cátodo {datos['publicacion']['numero']}"
    titulo = datos["titulo"]
    if len(titulo) + len(sufijo) > 100:
        titulo = titulo[:100 - len(sufijo) - 1].rsplit(" ", 1)[0] + "…"
    return re.sub(r"[<>]", "", titulo + sufijo)


def descripcion_youtube(datos):
    from feed import marca
    podcast = cargar_yaml("podcast.yaml")
    capitulos = "\n".join(f"{marca(c['startTime'])} {c['title']}" for c in datos["capitulos"])
    escuchar = "\n".join(f"{e['nombre']}: {e['url']}" for e in podcast.get("escuchar", []) if (e.get("url") or "").startswith("http"))
    texto = (f"Episodio {datos['publicacion']['numero']} de Cátodo, el pódcast diario de noticias de tecnología "
             f"en español ({datos['fecha']}).\n\n{capitulos}\n\n"
             f"Fuentes y notas del episodio: {url_pagina(datos['fecha'])}\n\n{escuchar}\n\n{podcast['aviso_ia']}")
    # YouTube enseña las tres primeras etiquetas de la descripción encima del título.
    etiquetas = almohadillas(etiquetas_dia(datos, 3) or ETIQUETAS_FIJAS)
    return re.sub(r"[<>]", "", texto)[:4800] + f"\n\n{etiquetas}"


def descripcion_short(datos, url_video):
    completo = f"Episodio completo: {url_video}\n\n" if url_video else ""
    etiquetas = almohadillas(["Shorts"] + etiquetas_dia(datos, 2) + ETIQUETAS_FIJAS[:1])
    return f"{completo}Fuentes: {url_pagina(datos['fecha'])}\n\n{AVISO_IA_CORTO}\n\n{etiquetas}"


def etiquetas_youtube(datos):
    """Las etiquetas del vídeo (campo tags): las fijas y el tema principal de cada noticia.
    YouTube las cuenta juntas, con comas, hasta 500 caracteres."""
    lista = ["tecnología", "noticias", "podcast", "Cátodo"]
    vistas = {_comparable(e) for e in lista}
    for temas in datos.get("temas") or []:
        for tema in temas[:2]:
            if _comparable(tema) not in vistas and not re.search(r"[<>,]", tema):
                vistas.add(_comparable(tema))
                lista.append(tema)
    while len(",".join(lista)) > 450:
        lista.pop()
    return lista


# ---------------------------------------------------------------- estado en R2

def cliente_r2(env):
    import ops
    return ops.cliente_r2(env)


def leer_estado(cliente, bucket, fecha):
    try:
        objeto = cliente.get_object(Bucket=bucket, Key=f"{CARPETA_R2}/{fecha}.json")
    except cliente.exceptions.NoSuchKey:
        return {}
    return json.loads(objeto["Body"].read())


def guardar_estado(cliente, bucket, fecha, estado):
    cliente.put_object(Bucket=bucket, Key=f"{CARPETA_R2}/{fecha}.json", ContentType="application/json",
                       CacheControl="no-store", Body=json.dumps(estado, ensure_ascii=False, indent=2).encode())


def subir_clip(cliente, env, fecha, clip):
    """Sube el clip a R2 (Meta lo descarga de una URL pública) y devuelve esa URL."""
    huella = hashlib.sha256(clip.read_bytes()).hexdigest()[:8]
    clave = f"{CARPETA_R2}/catodo-{fecha}-clip-{huella}.mp4"
    cliente.upload_file(str(clip), env.get("R2_BUCKET", "catodo-audio"), clave, ExtraArgs={
        "ContentType": "video/mp4", "CacheControl": "public, max-age=31536000, immutable"})
    return f"{env.get('R2_PUBLIC_BASE_URL', 'https://audio.catodo.es').rstrip('/')}/{clave}"


# ---------------------------------------------------------------- redes

def falta(env, *nombres):
    faltan = [n for n in nombres if not env.get(n)]
    if faltan:
        raise ErrorRed(f"faltan las credenciales {', '.join(faltan)}")


def bluesky(datos, env, medios):
    env = {"BLUESKY_HANDLE": AJUSTES.get("bluesky"), **{k: v for k, v in env.items() if v}}
    falta(env, "BLUESKY_HANDLE", "BLUESKY_APP_PASSWORD")
    sesion = pedir("POST", f"{BLUESKY}/com.atproto.server.createSession",
                   json={"identifier": env["BLUESKY_HANDLE"], "password": env["BLUESKY_APP_PASSWORD"]})
    cabeceras = {"Authorization": f"Bearer {sesion['accessJwt']}"}
    tarjeta = {"uri": url_pagina(datos["fecha"]), "title": datos["titulo"],
               "description": " · ".join(titulares(datos["capitulos"]))[:300]}
    miniatura = datos["publicacion"].get("url_portada_web")
    if miniatura:
        imagen = requests.get(miniatura, timeout=60)
        if imagen.ok and len(imagen.content) < 1_000_000:
            blob = pedir("POST", f"{BLUESKY}/com.atproto.repo.uploadBlob", data=imagen.content,
                         headers={**cabeceras, "Content-Type": "image/jpeg"})
            tarjeta["thumb"] = blob["blob"]
    texto = texto_bluesky(datos)
    registro = {"$type": "app.bsky.feed.post", "text": texto, "langs": ["es"],
                "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                "embed": {"$type": "app.bsky.embed.external", "external": tarjeta}}
    facetas = facetas_bluesky(texto)
    if facetas:
        registro["facets"] = facetas
    hecho = pedir("POST", f"{BLUESKY}/com.atproto.repo.createRecord", headers=cabeceras,
                  json={"repo": sesion["did"], "collection": "app.bsky.feed.post", "record": registro})
    clave = hecho["uri"].rsplit("/", 1)[-1]
    return {"id": hecho["uri"], "url": f"https://bsky.app/profile/{env['BLUESKY_HANDLE']}/post/{clave}"}


def esperar(comprobar, nombre, espera=10, limite=ESPERA_MAX_S):
    """Espera a que Meta termine de procesar un vídeo. `comprobar` devuelve (estado, detalle):
    el detalle es lo que Meta dice del fallo (error_message en Threads, status en Instagram)."""
    inicio = time.monotonic()
    while True:
        estado, detalle = comprobar()
        if estado in ("FINISHED", "PUBLISHED"):
            return
        if estado in ("ERROR", "EXPIRED"):
            motivo = f"{estado}: {detalle}" if detalle else estado
            raise ErrorProcesado(f"{nombre}: el vídeo no se ha podido procesar ({motivo})")
        if time.monotonic() - inicio > limite:
            raise ErrorRed(f"{nombre}: el vídeo sigue procesándose tras {limite} s")
        time.sleep(espera)


def id_de(env, variable, ajuste):
    """Un identificador que no es secreto (la página, la cuenta, el canal): del entorno o de settings.yaml."""
    valor = env.get(variable) or AJUSTES.get(ajuste)
    if not valor:
        raise ErrorRed(f"falta {variable} (o redes.{ajuste} en settings.yaml)")
    return str(valor)


def instagram(datos, env, medios):
    """Con BUFFER_API_KEY, a través de Buffer (la vía de hoy: Meta no deja asignar la cuenta al
    porfolio); si no, directo con la Graph API y META_TOKEN."""
    return instagram_buffer(datos, env, medios) if env.get("BUFFER_API_KEY") else instagram_meta(datos, env, medios)


def instagram_meta(datos, env, medios):
    falta(env, "META_TOKEN")
    token, usuario = env["META_TOKEN"], id_de(env, "INSTAGRAM_USER_ID", "instagram_id")
    contenedor = pedir("POST", f"{GRAPH}/{usuario}/media", data={
        "media_type": "REELS", "video_url": medios["url_clip"], "caption": texto_instagram(datos),
        "share_to_feed": "true", "access_token": token})["id"]
    def comprobar():
        r = pedir("GET", f"{GRAPH}/{contenedor}", params={"fields": "status_code,status", "access_token": token})
        return r.get("status_code"), r.get("status")
    esperar(comprobar, "Instagram")
    publicado = pedir("POST", f"{GRAPH}/{usuario}/media_publish",
                      data={"creation_id": contenedor, "access_token": token})["id"]
    enlace = pedir("GET", f"{GRAPH}/{publicado}", params={"fields": "permalink", "access_token": token})
    resultado = {"id": publicado, "url": enlace.get("permalink")}
    # Como en Facebook: el enlace al episodio, en un comentario. Si falla, el Reel ya está publicado.
    try:
        resultado["comentario"] = pedir("POST", f"{GRAPH}/{publicado}/comments", data={
            "message": texto_comentario(datos["fecha"]), "access_token": token})["id"]
    except (ErrorRed, requests.RequestException, KeyError) as e:
        resultado["comentario_error"] = str(e)
        print(f"  Instagram: el Reel está publicado, pero no el comentario con el enlace ({e}).", file=sys.stderr)
    return resultado


def buffer(env, consulta, variables=None):
    """Una consulta a la API GraphQL de Buffer. Los errores de GraphQL llegan con HTTP 200."""
    r = pedir("POST", BUFFER, json={"query": consulta, "variables": variables or {}},
              headers={"Authorization": f"Bearer {env['BUFFER_API_KEY']}"})
    if r.get("errors"):
        raise ErrorRed(f"Buffer: {'; '.join(e.get('message', '?') for e in r['errors'])}")
    return r["data"]


def canal_buffer(env):
    """(organización, canal) de Instagram en Buffer: el de `redes.buffer_instagram` o, si no
    está, el único canal de Instagram conectado de la cuenta."""
    orgs = buffer(env, "{ account { organizations { id } } }")["account"]["organizations"]
    for org in orgs:
        canales = buffer(env, """query($org: OrganizationId!) { channels(input: {organizationId: $org}) {
            id name service type isDisconnected isLocked } }""", {"org": org["id"]})["channels"]
        for c in canales:
            if c["service"] == "instagram" and AJUSTES.get("buffer_instagram") in (None, c["id"], c["name"]):
                if c["isDisconnected"] or c["isLocked"]:
                    raise ErrorRed(f"Buffer: el canal de Instagram {c['name']} está desconectado o bloqueado")
                return org["id"], c["id"]
    raise ErrorRed("Buffer: no hay ningún canal de Instagram conectado")


def subir_buffer(env, organizacion, clip):
    """Sube el clip a Buffer (tus, de una vez: el clip pesa unos pocos MB) y devuelve el asset."""
    import base64
    b64 = lambda s: base64.b64encode(s.encode()).decode()
    r = requests.post(f"{BUFFER_SUBIDAS}/uploads", data=clip.read_bytes(), timeout=300, headers={
        "Authorization": f"Bearer {env['BUFFER_API_KEY']}", "Tus-Resumable": "1.0.0",
        "Content-Type": "application/offset+octet-stream", "Upload-Length": str(clip.stat().st_size),
        "Upload-Metadata": f"filename {b64(clip.name)},organizationId {b64(organizacion)}"})
    if r.status_code >= 400:
        raise ErrorRed(f"Buffer: la subida del clip da HTTP {r.status_code}: {r.text[:300]}")
    asset = r.json()
    if asset.get("status") != "ready":
        raise ErrorRed(f"Buffer: el clip ha quedado {asset.get('status')} al subirlo")
    return asset["id"]


def instagram_buffer(datos, env, medios):
    """El clip como Reel (también en el feed), publicado al momento por Buffer. Sin el comentario con el
    enlace al episodio: el primer comentario (firstComment) es de pago y Buffer rechaza el post entero en el
    plan gratuito; el texto ya empieza por cómo escuchar el episodio (LLAMADA_INSTAGRAM). Una vez creado el
    post, Buffer lo publica: si tarda más de la cuenta, cuenta como hecho (pendiente) para que un
    reintento no lo duplique. Si Buffer da error al publicarlo, falla y el reintento lo repite."""
    organizacion, canal = canal_buffer(env)
    asset = subir_buffer(env, organizacion, Path(medios["clip"]))
    hecho = buffer(env, """mutation($input: CreatePostInput!) { createPost(input: $input) {
        ... on PostActionSuccess { post { id status externalLink } }
        ... on MutationError { message } } }""", {"input": {
        "channelId": canal, "text": texto_instagram(datos), "schedulingType": "automatic", "mode": "shareNow",
        "assets": [{"video": {"id": asset}}],
        "metadata": {"instagram": {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": True}}}})["createPost"]
    if "post" not in hecho:
        raise ErrorRed(f"Buffer no crea el post: {hecho.get('message', hecho)}")
    post = hecho["post"]["id"]
    resultado = {"id": post, "via": "buffer"}

    def comprobar():
        p = buffer(env, """query($id: PostId!) { post(input: {id: $id}) {
            status externalLink error { message } } }""", {"id": post})["post"]
        resultado["url"] = p.get("externalLink")
        estado = {"sent": "PUBLISHED", "error": "ERROR"}.get(p["status"], p["status"])
        return estado, (p.get("error") or {}).get("message")
    try:
        esperar(comprobar, "Instagram (Buffer)", espera=15)
    except ErrorProcesado:
        raise
    except (ErrorRed, requests.RequestException, KeyError, TypeError) as e:
        print(f"  Instagram: Buffer aún no lo ha publicado ({e}); lo dejo como hecho para no duplicarlo.",
              file=sys.stderr)
        resultado["pendiente"] = True
    return resultado


def facebook(datos, env, medios):
    falta(env, "META_TOKEN")
    pagina = id_de(env, "META_PAGE_ID", "facebook_pagina")
    # Con el token del usuario del sistema se pide el de la página, que es el que publica en ella.
    token = pedir("GET", f"{GRAPH}/{pagina}", params={
        "fields": "access_token", "access_token": env["META_TOKEN"]})["access_token"]
    hecho = pedir("POST", f"{GRAPH_VIDEO}/{pagina}/videos", data={
        "file_url": medios["url_clip"], "title": datos["titulo"][:250], "description": texto_facebook(datos),
        "access_token": token})
    resultado = {"id": hecho["id"], "url": f"https://www.facebook.com/{pagina}/videos/{hecho['id']}"}
    # El vertical sale como Reel, donde el enlace del texto no se puede pulsar: va en un comentario de la
    # página. Si falla, el vídeo ya está publicado y no se repite; queda apuntado y se avisa.
    try:
        resultado["comentario"] = comentar_facebook(token, hecho["id"], datos["fecha"])
    except (ErrorRed, requests.RequestException, KeyError) as e:
        resultado["comentario_error"] = str(e)
        print(f"  Facebook: el vídeo está publicado, pero no el comentario con el enlace ({e}).", file=sys.stderr)
    return resultado


def texto_comentario(fecha):
    """El comentario de la cuenta bajo el Reel de Facebook e Instagram, con el enlace al episodio
    (en Instagram no se puede pulsar, pero sí copiar)."""
    return (f"🎧 El episodio completo, con las fuentes de cada noticia: {url_pagina(fecha)}\n\n"
            "También en Spotify, Apple Podcasts, YouTube, iVoox y tu app de pódcast: busca «Cátodo».")


def comentar_facebook(token_pagina, video, fecha, intentos=6, espera=20):
    """Comenta como la página el vídeo recién publicado con el enlace al episodio. Mientras Facebook
    procesa el vídeo, el comentario puede fallar: se reintenta unas cuantas veces."""
    for intento in range(intentos):
        try:
            return pedir("POST", f"{GRAPH}/{video}/comments", data={
                "message": texto_comentario(fecha), "access_token": token_pagina})["id"]
        except ErrorRed:
            if intento == intentos - 1:
                raise
            time.sleep(espera)


# Tokens de 60 días que se renuevan: (variable con el de las credenciales, URL y grant_type).
RENOVABLES = {
    "threads": ("THREADS_TOKEN", f"{THREADS.rsplit('/', 1)[0]}/refresh_access_token", "th_refresh_token"),
}


def token_threads(env):
    return token_renovable(env, "threads")


def token_renovable(env, red):
    """Un token de 60 días (hoy, el de Threads): el último renovado (CATODO_ESTADO) o el de
    las credenciales. Si tiene más de una semana, lo renueva (dura 60 días desde la última)."""
    variable, url, tipo = RENOVABLES[red]
    estado_dir = Path(env.get("CATODO_ESTADO") or RAIZ / "cache")
    ruta = estado_dir / f"{red}-token.json"
    guardado = json.loads(ruta.read_text()) if ruta.exists() else {}
    original = env.get(variable, "")
    if guardado.get("origen") != hashlib.sha256(original.encode()).hexdigest()[:12]:
        guardado = {}  # han cambiado la credencial: manda la nueva
    token = guardado.get("token") or original
    if time.time() - guardado.get("renovado", 0) > 7 * 86400:
        try:
            nuevo = pedir("GET", url, params={"grant_type": tipo, "access_token": token})
            token = nuevo["access_token"]
            estado_dir.mkdir(parents=True, exist_ok=True)
            ruta.write_text(json.dumps({"token": token, "renovado": time.time(),
                                        "origen": hashlib.sha256(original.encode()).hexdigest()[:12]}))
            ruta.chmod(0o600)
        except ErrorRed as e:
            print(f"  {red.capitalize()}: no se ha podido renovar el token ({e}); sigo con el que hay.")
    return token


def threads(datos, env, medios):
    """El clip con el texto. Si Threads no procesa el vídeo, la portada del episodio como imagen
    con el mismo texto: el post sale igual y queda apuntado (sin_video, video_error). Desde que
    @catodo.es se separó de Instagram (9 de diciembre de 2026) todo vídeo da ERROR/UNKNOWN por la API."""
    falta(env, "THREADS_TOKEN")
    token, usuario = token_threads(env), env.get("THREADS_USER_ID") or "me"
    texto, tema = texto_threads(datos), tema_threads(datos)
    resultado = {}

    def crear(medio):
        """El contenedor con el tema del post. Si Threads rechaza el tema, se crea sin él: el post
        sale igual y queda apuntado (sin_tema)."""
        nonlocal tema
        datos_post = {**medio, "text": texto, "access_token": token}
        if tema:
            try:
                return pedir("POST", f"{THREADS}/{usuario}/threads", data={**datos_post, "topic_tag": tema})["id"]
            except ErrorRed as e:
                print(f"  Threads no acepta el tema «{tema}» ({e}): publico sin él.", file=sys.stderr)
                resultado.update(sin_tema=True, tema_error=str(e))
                tema = None
        return pedir("POST", f"{THREADS}/{usuario}/threads", data=datos_post)["id"]

    def contenedor(**medio):
        id_ = crear(medio)

        def comprobar():
            r = pedir("GET", f"{THREADS}/{id_}", params={"fields": "status,error_message", "access_token": token})
            return r.get("status"), r.get("error_message")
        esperar(comprobar, f"Threads (contenedor {id_})")
        return id_

    try:
        listo = contenedor(media_type="VIDEO", video_url=medios["url_clip"])
    except ErrorProcesado as e:
        portada = datos["publicacion"].get("url_portada_web")
        if not portada:
            raise
        print(f"  {e}: publico la portada como imagen.", file=sys.stderr)
        resultado.update(sin_video=True, video_error=str(e))
        listo = contenedor(media_type="IMAGE", image_url=portada)
    publicado = pedir("POST", f"{THREADS}/{usuario}/threads_publish",
                      data={"creation_id": listo, "access_token": token})["id"]
    enlace = pedir("GET", f"{THREADS}/{publicado}", params={"fields": "permalink", "access_token": token})
    return {"id": publicado, "url": enlace.get("permalink"), **({"tema": tema} if tema else {}), **resultado}


def token_google(env):
    falta(env, "YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
    return pedir("POST", "https://oauth2.googleapis.com/token", data={
        "client_id": env["YOUTUBE_CLIENT_ID"], "client_secret": env["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": env["YOUTUBE_REFRESH_TOKEN"], "grant_type": "refresh_token"})["access_token"]


def subir_youtube(token, fichero, titulo, descripcion, etiquetas=None):
    """Subida reanudable a YouTube: público, en español, declarado como contenido sintético."""
    metadatos = {
        "snippet": {"title": titulo, "description": descripcion, "categoryId": "28",
                    "defaultLanguage": "es", "defaultAudioLanguage": "es",
                    "tags": etiquetas or ["tecnología", "noticias", "podcast", "Cátodo"]},
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True},
    }
    tam = fichero.stat().st_size
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos",
                      params={"uploadType": "resumable", "part": "snippet,status"}, json=metadatos, timeout=60,
                      headers={"Authorization": f"Bearer {token}", "X-Upload-Content-Type": "video/mp4",
                               "X-Upload-Content-Length": str(tam)})
    if r.status_code >= 400:
        raise ErrorRed(f"YouTube: HTTP {r.status_code}: {r.text[:600]}")
    with open(fichero, "rb") as f:
        subida = requests.put(r.headers["Location"], data=f, timeout=1800,
                              headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4",
                                       "Content-Length": str(tam)})
    if subida.status_code >= 400:
        raise ErrorRed(f"YouTube: HTTP {subida.status_code}: {subida.text[:600]}")
    video = subida.json()
    if video.get("status", {}).get("privacyStatus") != "public":
        print(f"  YouTube: el vídeo {video['id']} ha quedado {video.get('status', {}).get('privacyStatus')} "
              "(¿proyecto sin auditar?).")
    return video["id"]


def al_podcast(token, video, lista):
    """Mete el vídeo en la lista del pódcast de YouTube (playlistItems.insert, 50 unidades de
    cuota). Devuelve None si ha ido bien, o el problema: nunca lanza, porque el vídeo ya está
    subido y un reintento lo subiría otra vez. Pide el permiso `youtube` además del de subida:
    con un refresh token antiguo (solo `youtube.upload`) Google contesta 403."""
    try:
        r = requests.post("https://www.googleapis.com/youtube/v3/playlistItems", params={"part": "snippet"},
                          headers={"Authorization": f"Bearer {token}"}, timeout=60,
                          json={"snippet": {"playlistId": lista,
                                            "resourceId": {"kind": "youtube#video", "videoId": video}}})
    except requests.RequestException as e:
        return f"no se ha podido añadir al pódcast: {e}"
    if r.status_code >= 400:
        pista = " (falta el permiso: repite scripts/autorizar-youtube.sh)" if r.status_code == 403 else ""
        return f"no se ha podido añadir al pódcast: HTTP {r.status_code}{pista}: {r.text[:300]}"
    return None


def youtube(datos, env, medios):
    token = token_google(env)
    hecho = {}
    if medios.get("video"):
        video = subir_youtube(token, medios["video"], titulo_youtube(datos), descripcion_youtube(datos),
                              etiquetas_youtube(datos))
        hecho.update(id=video, url=f"https://youtu.be/{video}")
        lista = AJUSTES.get("youtube_podcast")
        if lista:
            problema = al_podcast(token, video, lista)
            if problema:
                hecho["podcast_error"] = problema
                print(f"  YouTube: {problema}", file=sys.stderr)
            else:
                hecho["podcast"] = lista
    if medios.get("clip"):
        noticia = medios.get("noticia") or datos["titulo"]
        short = subir_youtube(token, medios["clip"], f"{noticia[:90]} #Shorts",
                              descripcion_short(datos, hecho.get("url")), etiquetas_youtube(datos))
        hecho.update(short=short, url_short=f"https://youtube.com/shorts/{short}")
    return hecho


def api_telegram(env, metodo, **datos):
    """Una llamada a la Bot API. El token va en la URL: ningún error lo enseña."""
    falta(env, "TELEGRAM_BOT_TOKEN")
    token = env["TELEGRAM_BOT_TOKEN"]
    try:
        r = pedir("POST", f"{TELEGRAM}/bot{token}/{metodo}", json=datos)
    except (ErrorRed, requests.RequestException) as e:
        raise ErrorRed(f"Telegram {metodo}: {str(e).replace(token, '***')}") from None
    if not r.get("ok"):
        raise ErrorRed(f"Telegram {metodo}: {r.get('description', r)}")
    return r["result"]


def publicar_telegram(env, texto, url):
    """Un mensaje en el canal (`redes.telegram_canal`, como @usuario, o TELEGRAM_CANAL) con la
    vista previa de `url` grande y encima del texto: la portada de la página, como imagen del post."""
    canal = id_de(env, "TELEGRAM_CANAL", "telegram_canal")
    hecho = api_telegram(env, "sendMessage", chat_id=canal, text=texto, parse_mode="HTML", link_preview_options={
        "url": url, "prefer_large_media": True, "show_above_text": True})
    usuario = (hecho.get("chat") or {}).get("username") or canal.lstrip("@")
    return {"id": hecho["message_id"], "url": f"https://t.me/{usuario}/{hecho['message_id']}"}


def telegram(datos, env, medios):
    return publicar_telegram(env, texto_telegram(datos), url_pagina(datos["fecha"]))


# Las etiquetas que lleva cada red (ver el docstring del módulo). Una red que de verdad no
# las admita va en SIN_ETIQUETAS con el motivo.
ETIQUETAS_RED = {"bluesky": etiquetas_bluesky, "instagram": etiquetas_meta, "facebook": etiquetas_meta,
                 "threads": etiquetas_threads, "youtube": etiquetas_youtube, "telegram": etiquetas_telegram}
SIN_ETIQUETAS = {}

PUBLICAR = {"bluesky": bluesky, "instagram": instagram, "facebook": facebook, "threads": threads,
            "youtube": youtube, "telegram": telegram}
CON_CLIP = {"instagram", "facebook", "threads", "youtube"}


# ---------------------------------------------------------------- el día

def esta_publicado(datos):
    """El episodio está en la web y su audio se descarga."""
    for url in (url_pagina(datos["fecha"]), datos["publicacion"]["url_audio"]):
        r = requests.head(url, timeout=30, allow_redirects=True)
        if r.status_code != 200:
            return f"{url} da HTTP {r.status_code}"
    return None


def activas(solo=None):
    lista = [r for r in AJUSTES.get("activas") or [] if r in REDES]
    return [r for r in lista if r in solo] if solo else lista


def esperar_publicado(datos, segundos, cada=30):
    """Espera hasta `segundos` a que el episodio esté en la web (GitHub Pages tarda unos
    minutos tras el push). Devuelve el problema si sigue sin estar, o None."""
    limite = time.monotonic() + segundos
    while True:
        try:
            problema = esta_publicado(datos)
        except requests.RequestException as e:
            problema = str(e)
        if not problema or time.monotonic() + cada > limite:
            return problema
        print(f"Aún no está en la web ({problema}): espero {cada} s.", flush=True)
        time.sleep(cada)


def difundir(fecha, simulacro=False, solo=None, salida=None, esperar=0):
    """Publica el episodio en las redes activas. Devuelve {red: resultado o error}.
    `esperar`: segundos que aguarda a que el episodio esté en la web antes de rendirse."""
    import difusion

    # En simulacro, --solo vale aunque la red no esté activa: para ver los textos antes de activarla.
    redes = [r for r in solo if r in REDES] if simulacro and solo else activas(solo)
    if not redes:
        print("No hay redes activas (redes.activas en config/settings.yaml): nada que hacer.")
        return {}
    if not (EPISODIOS / fecha / "publicacion.json").exists():
        raise SystemExit(f"El episodio del {fecha} no está publicado (falta publicacion.json).")
    env = cargar_env()
    datos = difusion.datos_episodio(fecha)
    estado, cliente, bucket = {}, None, env.get("R2_BUCKET", "catodo-audio")
    if not simulacro:
        problema = esperar_publicado(datos, esperar)
        if problema:
            raise SystemExit(f"El episodio del {fecha} aún no está en la web: {problema}.")
        cliente = cliente_r2(env)
        estado = leer_estado(cliente, bucket, fecha)
    pendientes = [r for r in redes if r not in estado.get("redes", {})]
    for r in redes:
        if r not in pendientes:
            print(f"  {r}: ya publicado ({estado['redes'][r].get('url')})")
    if not pendientes:
        return {}

    medios = {}
    if CON_CLIP & set(pendientes):
        _, hecho = difusion.generar(fecha, salida, video="youtube" in pendientes)
        medios.update(clip=hecho["clip"], video=hecho.get("video"), noticia=hecho["clip_info"]["noticia"])
        if not simulacro and {"instagram", "facebook", "threads"} & set(pendientes):
            medios["url_clip"] = subir_clip(cliente, env, fecha, hecho["clip"])

    resultados = {}
    for red in pendientes:
        if simulacro:
            resultados[red] = {"simulacro": True}
            print(f"\n== {red} (simulacro)\n{textos_de(red, datos, medios)}")
            continue
        try:
            resultado = PUBLICAR[red](datos, env, medios)
            resultado["cuando"] = datetime.now().isoformat(timespec="seconds")
            estado.setdefault("redes", {})[red] = resultado
            guardar_estado(cliente, bucket, fecha, estado)
            resultados[red] = resultado
            print(f"  {red}: {resultado.get('url')}")
        except (ErrorRed, requests.RequestException, KeyError) as e:
            resultados[red] = {"error": str(e)}
            print(f"  {red}: ha fallado: {e}", file=sys.stderr)
    return resultados


# ---------------------------------------------------------------- el resumen de la semana

# Las redes en las que sale el resumen del sábado: un texto con el enlace a la página. Instagram
# no publica sin imagen ni vídeo (y el enlace no se puede pulsar) y la API de YouTube no publica
# posts de comunidad: se quedan fuera hasta que haya una imagen del resumen.
REDES_SEMANA = ["bluesky", "threads", "facebook", "telegram"]


def datos_semana(nombre):
    """Lo que necesitan los textos del resumen de una semana (semanas/AAAA-Www.json)."""
    import memoria
    import semana

    ruta = semana.SEMANAS / f"{nombre}.json"
    if not ruta.exists():
        raise SystemExit(f"No hay resumen de la semana {nombre} (falta {ruta.relative_to(RAIZ)}).")
    resumen = json.loads(ruta.read_text(encoding="utf-8"))
    lista, _ = semana.noticias(nombre)
    por_id = {n["id"]: n for n in lista}
    # Las etiquetas (etiquetas_dia: la primera que valga de cada grupo) salen una por tema de la
    # página, con los temas de todas sus noticias juntos, y después una por cada breve.
    grupos = [t["noticias"] for t in resumen["temas"]] + [[b["noticia"]] for b in resumen["breves"]]
    return {"semana": nombre, "titulo": resumen["titulo"], "entradilla": resumen["entradilla"],
            "nombres": [t["nombre"] for t in resumen["temas"]],
            "url": semana.url(cargar_yaml("podcast.yaml"), nombre),
            "temas": [[tema for i in grupo if i in por_id for tema in memoria.temas(por_id[i])] for grupo in grupos]}


CABECERA_SEMANA = "Resumen de la semana en Cátodo 🗞️"
AVISO_IA_SEMANA = "Escrito con IA a partir de los episodios de la semana, revisados por personas."


def texto_bluesky_semana(datos):
    """Como el del episodio: los temas antes que las etiquetas, en 300 caracteres."""
    cabecera = f"{CABECERA_SEMANA}\n\n{datos['titulo']}"
    etiquetas = etiquetas_bluesky(datos)
    for n in range(len(etiquetas), 1, -1):
        texto = con_lista(cabecera, datos["nombres"], almohadillas(etiquetas[:n]), 300, graphemes)
        if texto.count("\n• ") + texto.startswith("• ") == len(datos["nombres"]):
            return texto
    return con_lista(cabecera, datos["nombres"], almohadillas(etiquetas[:1]), 300, graphemes)


def texto_threads_semana(datos):
    return con_lista(f"{CABECERA_SEMANA}\n\n{datos['titulo']}", datos["nombres"], f"👉 {datos['url']}", 500)


def texto_facebook_semana(datos):
    pie = (f"👉 Cómo evolucionó cada historia, día a día: {datos['url']}\n\n"
           f"{AVISO_IA_SEMANA}\n\n{almohadillas(etiquetas_meta(datos))}")
    return con_lista(f"{CABECERA_SEMANA}\n\n{datos['titulo']}\n\n{datos['entradilla']}", datos["nombres"], pie, 5000)


def texto_telegram_semana(datos):
    pie = (f'👉 <a href="{datos["url"]}">Cómo evolucionó cada historia, día a día</a>\n\n'
           f"{AVISO_IA_SEMANA}\n\n{almohadillas(etiquetas_telegram(datos))}")
    cabecera = (f"{CABECERA_SEMANA}\n\n<b>{html.escape(datos['titulo'])}</b>\n\n"
                f"{html.escape(datos['entradilla'])}")
    return con_lista(cabecera, [html.escape(n) for n in datos["nombres"]], pie, MAX_TELEGRAM)


def bluesky_semana(datos, env):
    env = {"BLUESKY_HANDLE": AJUSTES.get("bluesky"), **{k: v for k, v in env.items() if v}}
    falta(env, "BLUESKY_HANDLE", "BLUESKY_APP_PASSWORD")
    sesion = pedir("POST", f"{BLUESKY}/com.atproto.server.createSession",
                   json={"identifier": env["BLUESKY_HANDLE"], "password": env["BLUESKY_APP_PASSWORD"]})
    cabeceras = {"Authorization": f"Bearer {sesion['accessJwt']}"}
    tarjeta = {"uri": datos["url"], "title": datos["titulo"], "description": datos["entradilla"][:300]}
    imagen = requests.get(cargar_yaml("podcast.yaml")["imagen"], timeout=60)
    if imagen.ok and len(imagen.content) < 1_000_000:
        blob = pedir("POST", f"{BLUESKY}/com.atproto.repo.uploadBlob", data=imagen.content,
                     headers={**cabeceras, "Content-Type": "image/jpeg"})
        tarjeta["thumb"] = blob["blob"]
    texto = texto_bluesky_semana(datos)
    registro = {"$type": "app.bsky.feed.post", "text": texto, "langs": ["es"],
                "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                "embed": {"$type": "app.bsky.embed.external", "external": tarjeta}}
    facetas = facetas_bluesky(texto)
    if facetas:
        registro["facets"] = facetas
    hecho = pedir("POST", f"{BLUESKY}/com.atproto.repo.createRecord", headers=cabeceras,
                  json={"repo": sesion["did"], "collection": "app.bsky.feed.post", "record": registro})
    clave = hecho["uri"].rsplit("/", 1)[-1]
    return {"id": hecho["uri"], "url": f"https://bsky.app/profile/{env['BLUESKY_HANDLE']}/post/{clave}"}


def threads_semana(datos, env):
    """Un post de texto con la vista previa del enlace (link_attachment) y el tema del post; si
    Threads rechaza el tema, sale sin él (sin_tema), como el del episodio."""
    falta(env, "THREADS_TOKEN")
    token, usuario = token_threads(env), env.get("THREADS_USER_ID") or "me"
    tema, resultado = tema_threads(datos), {}
    post = {"media_type": "TEXT", "text": texto_threads_semana(datos), "link_attachment": datos["url"],
            "access_token": token}
    try:
        if not tema:
            raise ErrorRed("sin tema")
        id_ = pedir("POST", f"{THREADS}/{usuario}/threads", data={**post, "topic_tag": tema})["id"]
    except ErrorRed as e:
        if tema:
            print(f"  Threads no acepta el tema «{tema}» ({e}): publico sin él.", file=sys.stderr)
            resultado.update(sin_tema=True, tema_error=str(e))
            tema = None
        id_ = pedir("POST", f"{THREADS}/{usuario}/threads", data=post)["id"]

    def comprobar():
        r = pedir("GET", f"{THREADS}/{id_}", params={"fields": "status,error_message", "access_token": token})
        return r.get("status"), r.get("error_message")
    esperar(comprobar, f"Threads (contenedor {id_})", espera=3)
    publicado = pedir("POST", f"{THREADS}/{usuario}/threads_publish",
                      data={"creation_id": id_, "access_token": token})["id"]
    enlace = pedir("GET", f"{THREADS}/{publicado}", params={"fields": "permalink", "access_token": token})
    return {"id": publicado, "url": enlace.get("permalink"), **({"tema": tema} if tema else {}), **resultado}


def facebook_semana(datos, env):
    """Una publicación de la página con el enlace (Facebook pone la vista previa de la página)."""
    falta(env, "META_TOKEN")
    pagina = id_de(env, "META_PAGE_ID", "facebook_pagina")
    token = pedir("GET", f"{GRAPH}/{pagina}", params={
        "fields": "access_token", "access_token": env["META_TOKEN"]})["access_token"]
    hecho = pedir("POST", f"{GRAPH}/{pagina}/feed", data={
        "message": texto_facebook_semana(datos), "link": datos["url"], "access_token": token})
    return {"id": hecho["id"], "url": f"https://www.facebook.com/{hecho['id']}"}


def telegram_semana(datos, env):
    return publicar_telegram(env, texto_telegram_semana(datos), datos["url"])


PUBLICAR_SEMANA = {"bluesky": bluesky_semana, "threads": threads_semana, "facebook": facebook_semana,
                   "telegram": telegram_semana}
TEXTOS_SEMANA = {"bluesky": texto_bluesky_semana, "threads": texto_threads_semana, "facebook": texto_facebook_semana,
                 "telegram": texto_telegram_semana}


def activas_semana(solo=None):
    return [r for r in activas(solo) if r in REDES_SEMANA]


def esperar_web(url, segundos, cada=30):
    """Espera hasta `segundos` a que `url` responda 200. Devuelve el problema si no, o None."""
    limite = time.monotonic() + segundos
    while True:
        try:
            r = requests.head(url, timeout=30, allow_redirects=True)
            problema = None if r.status_code == 200 else f"{url} da HTTP {r.status_code}"
        except requests.RequestException as e:
            problema = str(e)
        if not problema or time.monotonic() + cada > limite:
            return problema
        print(f"Aún no está en la web ({problema}): espero {cada} s.", flush=True)
        time.sleep(cada)


def difundir_semana(nombre, simulacro=False, solo=None, esperar=0):
    """Publica el resumen de la semana en las redes activas que lo admiten (REDES_SEMANA).
    Como el del episodio: lo publicado se apunta en R2 (difusion/semana-AAAA-Www.json) red a red,
    y si una falla las demás salen igual. Devuelve {red: resultado o error}."""
    redes = [r for r in solo if r in REDES_SEMANA] if simulacro and solo else activas_semana(solo)
    if not redes:
        print("No hay redes activas para el resumen de la semana: nada que hacer.")
        return {}
    datos = datos_semana(nombre)
    if simulacro:
        for red in redes:
            extra = f"\n\n-- Tema: {tema_threads(datos) or '(ninguno)'}" if red == "threads" else ""
            print(f"\n== {red} (simulacro)\n{TEXTOS_SEMANA[red](datos)}{extra}")
        return {r: {"simulacro": True} for r in redes}
    env = cargar_env()
    problema = esperar_web(datos["url"], esperar)
    if problema:
        raise SystemExit(f"El resumen de la semana {nombre} aún no está en la web: {problema}.")
    cliente, bucket = cliente_r2(env), env.get("R2_BUCKET", "catodo-audio")
    clave = f"semana-{nombre}"
    estado = leer_estado(cliente, bucket, clave)
    resultados = {}
    for red in redes:
        if red in estado.get("redes", {}):
            print(f"  {red}: ya publicado ({estado['redes'][red].get('url')})")
            continue
        try:
            resultado = PUBLICAR_SEMANA[red](datos, env)
            resultado["cuando"] = datetime.now().isoformat(timespec="seconds")
            estado.setdefault("redes", {})[red] = resultado
            guardar_estado(cliente, bucket, clave, estado)
            resultados[red] = resultado
            print(f"  {red}: {resultado.get('url')}")
        except (ErrorRed, requests.RequestException, KeyError) as e:
            resultados[red] = {"error": str(e)}
            print(f"  {red}: ha fallado: {e}", file=sys.stderr)
    return resultados


def textos_de(red, datos, medios):
    if red == "bluesky":
        return texto_bluesky(datos)
    if red == "instagram":
        return texto_instagram(datos)
    if red == "facebook":
        return texto_facebook(datos)
    if red == "threads":
        return f"{texto_threads(datos)}\n\n-- Tema: {tema_threads(datos) or '(ninguno)'}"
    if red == "telegram":
        return f"{texto_telegram(datos)}\n\n-- Vista previa grande, encima: {url_pagina(datos['fecha'])}"
    return (f"{titulo_youtube(datos)}\n\n{descripcion_youtube(datos)}\n\n-- Short --\n{descripcion_short(datos, None)}"
            f"\n\n-- Etiquetas: {', '.join(etiquetas_youtube(datos))}")


# ---------------------------------------------------------------- autorizaciones (una vez, a mano)

# Subir vídeos y meterlos en la lista del pódcast (playlistItems.insert pide `youtube`).
ALCANCES_YOUTUBE = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube"]


def autorizar_youtube():
    """Abre el navegador para dar permiso a YouTube (subir y gestionar las listas) y escribe el refresh token en
    la salida estándar (para pasarlo directo a ops). Los mensajes van a stderr."""
    import http.server
    import secrets
    import urllib.parse
    import webbrowser

    env = cargar_env()
    falta(env, "YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET")
    recibido = {}

    class Respuesta(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            recibido.update(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query))
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Listo: ya puedes cerrar esta pestaña.".encode())

        def log_message(self, *args):
            pass

    servidor = http.server.HTTPServer(("127.0.0.1", 0), Respuesta)
    redirige = f"http://127.0.0.1:{servidor.server_port}"
    estado = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": env["YOUTUBE_CLIENT_ID"], "redirect_uri": redirige, "response_type": "code",
        "scope": " ".join(ALCANCES_YOUTUBE), "access_type": "offline",
        "prompt": "consent", "state": estado})
    print(f"Abre esto si no se abre solo:\n{url}", file=sys.stderr)
    webbrowser.open(url)
    servidor.handle_request()
    if recibido.get("state", [None])[0] != estado or "code" not in recibido:
        sys.exit(f"No ha llegado el permiso: {recibido.get('error', ['?'])[0]}")
    tokens = pedir("POST", "https://oauth2.googleapis.com/token", data={
        "code": recibido["code"][0], "client_id": env["YOUTUBE_CLIENT_ID"],
        "client_secret": env["YOUTUBE_CLIENT_SECRET"], "redirect_uri": redirige,
        "grant_type": "authorization_code"})
    if "refresh_token" not in tokens:
        sys.exit("Google no ha devuelto refresh token: quita el acceso de la app en tu cuenta y repite.")
    print("Permiso concedido. El refresh token va a la salida estándar.", file=sys.stderr)
    print(tokens["refresh_token"])


def autorizar_threads():
    """Abre el permiso de Threads; pega luego la dirección a la que te lleva (catodo.es/?code=...)."""
    import urllib.parse
    import webbrowser

    env = cargar_env()
    falta(env, "THREADS_APP_ID", "THREADS_APP_SECRET")
    redirige = "https://catodo.es/"
    url = "https://threads.net/oauth/authorize?" + urllib.parse.urlencode({
        "client_id": env["THREADS_APP_ID"], "redirect_uri": redirige,
        "scope": "threads_basic,threads_content_publish", "response_type": "code"})
    print(f"Abre esto, acepta y pega aquí la dirección de catodo.es a la que te lleve:\n{url}", file=sys.stderr)
    webbrowser.open(url)
    vuelta = input("> " if sys.stdin.isatty() else "")
    codigo = urllib.parse.parse_qs(urllib.parse.urlparse(vuelta.strip()).query).get("code", [""])[0].split("#")[0]
    corto = pedir("POST", "https://graph.threads.net/oauth/access_token", data={
        "client_id": env["THREADS_APP_ID"], "client_secret": env["THREADS_APP_SECRET"], "code": codigo,
        "grant_type": "authorization_code", "redirect_uri": redirige})
    largo = pedir("GET", "https://graph.threads.net/access_token", params={
        "grant_type": "th_exchange_token", "client_secret": env["THREADS_APP_SECRET"],
        "access_token": corto["access_token"]})
    print(f"THREADS_USER_ID={corto['user_id']}. El token largo va a la salida estándar.", file=sys.stderr)
    print(largo["access_token"])


def main():
    if len(sys.argv) > 1 and sys.argv[1].startswith("autorizar-"):
        {"autorizar-youtube": autorizar_youtube, "autorizar-threads": autorizar_threads}.get(sys.argv[1], lambda: sys.exit("¿Qué red?"))()
        return
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cual = p.add_mutually_exclusive_group(required=True)
    cual.add_argument("--fecha", help="el episodio de ese día")
    cual.add_argument("--semana", nargs="?", const="", help="el resumen de esa semana (AAAA-Www; sin valor, la última)")
    p.add_argument("--simulacro", action="store_true", help="hace los vídeos y enseña los textos; no publica")
    p.add_argument("--solo", help="solo estas redes (separadas por comas)")
    p.add_argument("--salida", help="carpeta para los vídeos (por defecto episodes/FECHA/difusion)")
    args = p.parse_args()
    solo = args.solo.split(",") if args.solo else None
    if args.semana is not None:
        import semana
        resultados = difundir_semana(args.semana or semana.semana_terminada(), args.simulacro, solo)
    else:
        resultados = difundir(args.fecha, args.simulacro, solo, args.salida)
    fallos = {r: v["error"] for r, v in resultados.items() if "error" in v}
    if fallos:
        sys.exit(f"Han fallado: {', '.join(fallos)}.")


if __name__ == "__main__":
    main()
