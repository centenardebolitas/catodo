"""La audiencia de Cátodo: el informe semanal («La semana en cifras») y su histórico.

Uso:
    python src/audiencia.py [--semana AAAA-Www] [--json]   # el informe de esa semana (por defecto, la pasada)
    python src/audiencia.py --ops                           # lo que hace el trabajo catodo.audiencia de ops
    python src/audiencia.py --cifras "Spotify 120, Apple 80, Amazon 4" [--mes AAAA-MM]

Lo lanza su propio trabajo de ops, catodo.audiencia (scripts/ops/audiencia.sh), todos los días
a las 8:00: guarda en R2 la semana anterior, de lunes a domingo (metricas/AAAA-Www.json), cada
día más completa, y abre un aviso: el lunes, con la semana pasada entera; los demás días, con
cómo va la semana en curso. Con «Ejecutar ahora», desde el móvil, cuando se quiera: la salida
trae la semana en curso y la pasada, sin repetir el aviso del día. Va aparte del episodio para
que el histórico se guarde aunque un lunes no haya episodio. Si una fuente falla, el informe
sale sin ella y lo dice.

Fuentes (ver catodo-proyecto.md, «Audiencia»):

  - Descargas: el contador propio (cloudflare/contador), que entrega los MP3 en
    audio.catodo.es y apunta cada petición en Analytics Engine. Aquí se cuentan según la
    guía IAB v2.3 (las de Cathode, la edición en inglés, aparte: sus MP3 están en en/episodios/
    y se cuentan igual, pero no se suman a las de Cátodo); solo GET con 200 o 206; fuera robots y servicios (listas de OPAWG),
    centros de datos (`audiencia.asn_centros_datos`) y el Apple Watch; una descarga por
    huella (IP con hash + app), episodio y día UTC; y solo si entre todos sus rangos se ha
    bajado al menos la etiqueta ID3 más un minuto de audio. Spotify no pasa por aquí: copia
    el audio a sus servidores (su «Spotify/1.0» es un robot para OPAWG); sus escuchas, en su panel.
    Necesita CLOUDFLARE_ANALYTICS_TOKEN (Account Analytics: Read) y R2_ACCOUNT_ID.
  - YouTube: Analytics API (vistas, vistas comprometidas, minutos y suscriptores), con el
    refresh token de redes.py. Tarda de 2 a 3 días: los últimos días de la semana pueden faltar.
  - Instagram: métricas de Buffer (aggregatedPostMetrics), con BUFFER_API_KEY.
  - Bluesky: me gusta, reposts, respuestas y citas de lo publicado (difusion/FECHA.json en
    R2) y los seguidores; datos públicos, sin credenciales.
  - Web: Cloudflare Web Analytics (visitas por página y referentes), con el mismo token.
  - Spotify, Apple y Amazon: solo tienen panel. El primer lunes de cada mes el aviso del
    episodio (src/ops.py; el de catodo.audiencia no admite respuesta, porque no lleva IA) deja
    contestar con sus cifras del mes anterior, que se guardan en metricas/plataformas.json.

Threads y Facebook quedan para cuando sus tokens tengan los permisos de estadísticas
(threads_manage_insights, read_insights).
"""

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

import ediciones
from comun import EPISODIOS, cargar_env, cargar_yaml

AJUSTES = cargar_yaml("settings.yaml").get("audiencia", {}) or {}
CARPETA_R2 = "metricas"
CF_API = "https://api.cloudflare.com/client/v4"
DATASET = AJUSTES.get("dataset", "catodo_descargas")
OPAWG = "https://raw.githubusercontent.com/opawg/user-agents-v2/master/src/{}.json"
EPISODIO = re.compile(r"catodo-(\d{4}-\d{2}-\d{2})-[0-9a-f]+\.mp3$")
PLATAFORMAS = {"spotify": "Spotify", "apple": "Apple Podcasts", "amazon": "Amazon Music"}
# Si no se puede leer la lista de OPAWG, al menos esto (IAB: robots que se identifican).
ROBOTS_BASICOS = re.compile(r"bot|crawl|spider|curl/|wget/|python|go-http|okhttp|java/|^Spotify/1\.0$", re.I)
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]


class ErrorFuente(Exception):
    pass


def motivo_error(r):
    """Lo que dice una respuesta de error, en una línea. Si es una API de Google desactivada en
    su proyecto (SERVICE_DISABLED), cuál y dónde se activa: el JSON entero no cabe en el aviso
    y el recorte dejaba el enlace a medias."""
    try:
        cuerpo = r.json()
    except ValueError:
        return " ".join(r.text.split())[:300]
    error = cuerpo.get("error") if isinstance(cuerpo, dict) else None
    if isinstance(error, dict):
        for detalle in error.get("details") or []:
            meta = detalle.get("metadata") or {}
            if detalle.get("reason") == "SERVICE_DISABLED" and meta.get("activationUrl"):
                api = meta.get("serviceTitle") or meta.get("service") or "la API"
                proyecto = str(meta.get("consumer") or "").removeprefix("projects/")
                return (f"{api} desactivada en el proyecto {proyecto} de Google Cloud; "
                        f"se activa en {meta['activationUrl']}")
        if error.get("message"):
            return " ".join(str(error["message"]).split())[:300]
    if isinstance(error, str):  # OAuth: {"error": "invalid_grant", "error_description": "..."}
        return f"{error}: {cuerpo.get('error_description', '')}".rstrip(": ")[:300]
    return " ".join(r.text.split())[:300]


def pedir(metodo, url, **kwargs):
    kwargs.setdefault("timeout", 60)
    r = requests.request(metodo, url, **kwargs)
    if r.status_code >= 400:
        raise ErrorFuente(f"{metodo} {url.split('?')[0]}: HTTP {r.status_code}: {motivo_error(r)}")
    return r.json() if r.content else {}


# ---------------------------------------------------------------- fechas

def semana_iso(dia):
    a, s, _ = dia.isocalendar()
    return f"{a}-W{s:02d}"


def limites_semana(semana):
    """(lunes, domingo) de una semana ISO «AAAA-Www»."""
    lunes = datetime.strptime(semana + "-1", "%G-W%V-%u").date()
    return lunes, lunes + timedelta(days=6)


def semana_pasada(hoy=None):
    return semana_iso((hoy or date.today()) - timedelta(days=7))


def mes_anterior(dia):
    return (dia.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")


def nombre_mes(mes):
    a, m = mes.split("-")
    return f"{MESES[int(m) - 1]} de {a}"


def es_primer_lunes(dia):
    return dia.weekday() == 0 and dia.day <= 7


# ---------------------------------------------------------------- descargas (IAB v2.3)

def episodios(edicion=ediciones.ORIGINAL):
    """{clave en R2: publicación} de los episodios publicados de una edición (publicacion.json):
    los de Cátodo en episodes/FECHA/, los de una adaptación en episodes/FECHA/<edición>/."""
    resultado = {}
    patron = "*/publicacion.json" if edicion == ediciones.ORIGINAL else f"*/{edicion}/publicacion.json"
    for f in EPISODIOS.glob(patron):
        try:
            pub = json.loads(f.read_text(encoding="utf-8"))
            resultado[pub["url_audio"].split("/", 3)[3]] = pub
        except (ValueError, KeyError, IndexError):
            continue
    return resultado


def tamano_id3(cabecera):
    """Bytes de la etiqueta ID3v2 al principio del MP3 (0 si no tiene), de sus 10 primeros bytes."""
    if len(cabecera) < 10 or cabecera[:3] != b"ID3":
        return 0
    tam = 0
    for b in cabecera[6:10]:  # entero «synchsafe»: 7 bits por byte
        tam = (tam << 7) | (b & 0x7F)
    pie = 10 if cabecera[5] & 0x10 else 0
    return 10 + tam + pie


def minimo_bytes(pub, id3):
    """Lo que hay que bajar para que cuente (IAB v2.3): la etiqueta ID3 más un minuto de audio."""
    por_minuto = pub["bytes"] / max(pub.get("duracion_s") or 1, 1) * 60
    return min(int(id3 + por_minuto), pub["bytes"])


def leer_id3(env, claves):
    """{clave: bytes de ID3} leyendo los 10 primeros bytes de cada MP3 desde R2 (sin pasar por
    el contador, que lo apuntaría)."""
    import ops
    cliente = ops.cliente_r2(env)
    resultado = {}
    for clave in claves:
        try:
            cuerpo = cliente.get_object(Bucket=env.get("R2_BUCKET", "catodo-audio"), Key=clave,
                                        Range="bytes=0-9")["Body"].read()
            resultado[clave] = tamano_id3(cuerpo)
        except Exception as e:  # noqa: BLE001
            print(f"Aviso: sin la etiqueta ID3 de {clave} ({e}): uso 64 KB.", file=sys.stderr)
            resultado[clave] = 64 * 1024
    return resultado


def listas_opawg():
    """(robots, apps): las expresiones de OPAWG (user-agents-v2), las mismas que usa OP3.
    Los robots son bots.json más las bibliotecas de categoría «bot». Si no se pueden leer,
    (None, []) y se usa ROBOTS_BASICOS."""
    def compilar(entradas):
        salida = []
        for e in entradas:
            try:
                salida.append((e["name"], re.compile(e["pattern"])))
            except (re.error, KeyError):
                continue
        return salida
    try:
        bots = pedir("GET", OPAWG.format("bots"))["entries"]
        libs = [e for e in pedir("GET", OPAWG.format("libraries"))["entries"] if e.get("category") == "bot"]
        apps = pedir("GET", OPAWG.format("apps"))["entries"]
        # Los navegadores (el reproductor de catodo.es, enlaces abiertos a mano), después de las apps.
        apps += [{**e, "name": f"Navegador ({e['name']})"} for e in pedir("GET", OPAWG.format("browsers"))["entries"]]
    except (ErrorFuente, requests.RequestException, ValueError, KeyError) as e:
        print(f"Aviso: sin las listas de OPAWG ({e}): filtro de robots básico.", file=sys.stderr)
        return None, []
    return compilar(bots + libs), compilar(apps)


def es_robot(ua, robots):
    if not ua.strip():
        return True
    if robots is None:
        return bool(ROBOTS_BASICOS.search(ua))
    return any(p.search(ua) for _, p in robots)


def nombre_app(ua, apps):
    for nombre, p in apps:
        if p.search(ua):
            return nombre
    return "Otras"


def cubiertos(rangos):
    """Bytes distintos que cubren unos rangos [inicio, fin] (incluidos), aunque se solapen."""
    total, hasta = 0, -1
    for inicio, fin in sorted(rangos):
        if fin <= hasta:
            continue
        total += fin - max(inicio, hasta + 1) + 1
        hasta = fin
    return total


def contar(filas, minimos, robots=None, apps=(), asn_excluidos=()):
    """Las descargas (IAB v2.3) de las filas del contador: [{dia, clave, app, pais, peso}].

    filas: dicts con dia (AAAA-MM-DD, UTC), clave, ua, huella, pais, inicio, fin, asn y
    muestra (_sample_interval de Analytics Engine: con poco tráfico, 1). minimos: {clave:
    bytes que hay que bajar}; una clave sin mínimo (no es un episodio publicado) no cuenta."""
    excluidos = {int(a) for a in asn_excluidos}
    grupos = defaultdict(list)
    for f in filas:
        if f["clave"] not in minimos or f["inicio"] < 0 or int(f.get("asn") or 0) in excluidos:
            continue
        if es_robot(f["ua"], robots):
            continue
        grupos[(f["dia"], f["huella"], f["ua"], f["clave"])].append(f)
    descargas = []
    for (dia, _, ua, clave), grupo in grupos.items():
        if cubiertos([(int(f["inicio"]), int(f["fin"])) for f in grupo]) < minimos[clave]:
            continue
        descargas.append({"dia": dia, "clave": clave, "app": nombre_app(ua, apps), "pais": grupo[0]["pais"] or "?",
                          "peso": max(int(f.get("muestra") or 1) for f in grupo)})
    return descargas


def sql_cloudflare(env, consulta):
    token, cuenta = env.get("CLOUDFLARE_ANALYTICS_TOKEN"), env.get("R2_ACCOUNT_ID")
    if not token or not cuenta:
        raise ErrorFuente("faltan CLOUDFLARE_ANALYTICS_TOKEN o R2_ACCOUNT_ID")
    r = requests.post(f"{CF_API}/accounts/{cuenta}/analytics_engine/sql", data=consulta.encode(),
                      headers={"Authorization": f"Bearer {token}"}, timeout=60)
    if r.status_code >= 400:
        raise ErrorFuente(f"Analytics Engine: HTTP {r.status_code}: {r.text[:300]}")
    return r.json().get("data", [])


def filas_contador(env, desde, hasta):
    """Las peticiones GET apuntadas por el contador entre dos fechas (incluidas, UTC)."""
    consulta = f"""
        SELECT formatDateTime(timestamp, '%Y-%m-%d') AS dia, blob1 AS clave, blob3 AS ua, blob4 AS huella, blob5 AS pais,
               double1 AS inicio, double2 AS fin, double5 AS asn, _sample_interval AS muestra
        FROM {DATASET}
        WHERE blob2 = 'GET' AND (double4 = 200 OR double4 = 206)
          AND timestamp >= toDateTime('{desde.isoformat()} 00:00:00')
          AND timestamp < toDateTime('{(hasta + timedelta(days=1)).isoformat()} 00:00:00')
        FORMAT JSON"""
    filas = sql_cloudflare(env, consulta)
    for f in filas:
        f["dia"] = str(f["dia"])[:10]
        for campo in ("inicio", "fin", "asn", "muestra"):
            f[campo] = float(f.get(campo) or 0)
    return filas


def en_sus_primeros_dias(descargas, pubs, dias, desde, hasta, domingo):
    """Las descargas en sus `dias` primeros días de cada episodio publicado entre dos fechas
    (incluidas), el más antiguo primero. «completo»: esa ventana acaba dentro de la semana."""
    resultado = []
    for clave, pub in sorted(pubs.items(), key=lambda kv: kv[1]["fecha"]):
        fecha = date.fromisoformat(pub["fecha"])
        if not desde <= fecha <= hasta:
            continue
        cierre = fecha + timedelta(days=dias - 1)
        n = sum(d["peso"] for d in descargas if d["clave"] == clave and pub["fecha"] <= d["dia"] <= cierre.isoformat())
        resultado.append({"fecha": pub["fecha"], "numero": pub.get("numero"), f"a_{dias}_dias": n,
                          "completo": cierre <= domingo})
    return resultado


def resumen_descargas(descargas, pubs, lunes, domingo):
    """Lo que va al informe: total de la semana, por app y país, cada episodio de esta semana y
    la anterior a 7 días, y a 30 los que los cumplen esta semana: así cada episodio queda una
    vez en el histórico con su cifra a 30 días, antes de que el contador borre el detalle."""
    semana = [d for d in descargas if lunes.isoformat() <= d["dia"] <= domingo.isoformat()]
    por_app, por_pais = Counter(), Counter()
    for d in semana:
        por_app[d["app"]] += d["peso"]
        por_pais[d["pais"]] += d["peso"]
    return {"total": sum(d["peso"] for d in semana), "por_app": dict(por_app.most_common()),
            "por_pais": dict(por_pais.most_common()),
            "por_episodio": en_sus_primeros_dias(descargas, pubs, 7, lunes - timedelta(days=7), domingo, domingo),
            "por_episodio_30": en_sus_primeros_dias(descargas, pubs, 30, lunes - timedelta(days=29),
                                                    domingo - timedelta(days=29), domingo)}


def descargas(env, lunes, domingo):
    """Las de Cátodo y, en «ediciones», las de cada adaptación con episodios (Cathode: «en»), por
    separado: mismo contador y mismas reglas, pero cada una con sus episodios."""
    pubs = episodios()
    otras = {codigo: episodios(codigo) for codigo in ediciones.adaptaciones()}
    otras = {codigo: p for codigo, p in otras.items() if p}
    todas = {**pubs, **{c: pub for p in otras.values() for c, pub in p.items()}}
    desde = lunes - timedelta(days=29)  # para tener los 30 días de los episodios que los cumplen esta semana
    filas = filas_contador(env, desde, domingo)
    claves = {f["clave"] for f in filas} & set(todas)
    id3 = leer_id3(env, claves)
    minimos = {c: minimo_bytes(todas[c], id3[c]) for c in claves}
    robots, apps = listas_opawg()
    lista = contar(filas, minimos, robots, apps, AJUSTES.get("asn_centros_datos") or [])
    resumen = resumen_descargas([d for d in lista if d["clave"] in pubs], pubs, lunes, domingo)
    resumen["peticiones"] = len([f for f in filas if lunes.isoformat() <= f["dia"]])
    resumen["filtro_robots"] = "OPAWG" if robots is not None else "básico"
    resumen["contador_desde"] = medido_desde(desde)
    if otras:
        resumen["ediciones"] = {}
        for codigo, p in otras.items():
            r = resumen_descargas([d for d in lista if d["clave"] in p], p, lunes, domingo)
            r["titulo"] = ediciones.Edicion(codigo).podcast["titulo"]
            r["contador_desde"] = resumen["contador_desde"]
            resumen["ediciones"][codigo] = r
    return resumen


def medido_desde(desde, inicio=None):
    """AAAA-MM-DD en que empezó a medirse (`audiencia.medido_desde`: el contador y la analítica
    de la web, el 15 de diciembre de 2026) si es posterior a `desde`, o None. Lo de antes no es
    «nadie», es «sin medir». Va en la configuración y no se deduce de los datos: sin una sola
    petición no se sabe, y con tan pocos oyentes hay días sin ninguna."""
    inicio = str(inicio or AJUSTES.get("medido_desde") or "")
    return inicio if inicio > desde.isoformat() else None


# ---------------------------------------------------------------- YouTube

def youtube(env, lunes, domingo):
    import redes
    token = redes.token_google(env)
    cabeceras = {"Authorization": f"Bearer {token}"}
    base = {"ids": "channel==MINE", "startDate": lunes.isoformat(), "endDate": domingo.isoformat()}
    metricas = "views,engagedViews,estimatedMinutesWatched,subscribersGained,subscribersLost"
    por_tipo = pedir("GET", "https://youtubeanalytics.googleapis.com/v2/reports", headers=cabeceras,
                     params={**base, "metrics": metricas, "dimensions": "creatorContentType"})
    nombres = [c["name"] for c in por_tipo.get("columnHeaders", [])]
    tipos = {}
    for fila in por_tipo.get("rows") or []:
        datos = dict(zip(nombres, fila))
        tipos[str(datos.pop("creatorContentType")).lower()] = datos
    canal = pedir("GET", "https://www.googleapis.com/youtube/v3/channels", headers=cabeceras,
                  params={"part": "statistics", "mine": "true"})
    stats = (canal.get("items") or [{}])[0].get("statistics", {})
    return {"por_tipo": tipos, "suscriptores": int(stats.get("subscriberCount") or 0)}


# ---------------------------------------------------------------- Instagram (Buffer)

def instagram(env, lunes, domingo):
    import redes
    if not env.get("BUFFER_API_KEY"):
        raise ErrorFuente("falta BUFFER_API_KEY")
    organizacion, canal = redes.canal_buffer(env)
    datos = redes.buffer(env, """query($input: AggregatedPostMetricsInput!) {
        aggregatedPostMetrics(input: $input) { metrics { type name value unit } metricsUpdatedAt } }""",
                         {"input": {"organizationId": organizacion, "channelIds": [canal],
                                    "startDateTime": f"{lunes.isoformat()}T00:00:00Z",
                                    "endDateTime": f"{domingo.isoformat()}T23:59:59Z"}})["aggregatedPostMetrics"]
    return {"metricas": {m["type"]: m["value"] for m in datos["metrics"]},
            "actualizado": datos.get("metricsUpdatedAt")}


# ---------------------------------------------------------------- Bluesky

BLUESKY_PUBLICO = "https://public.api.bsky.app/xrpc"


def estados_difusion(env, lunes, domingo):
    """{fecha: lo publicado en redes ese día} (difusion/FECHA.json en R2)."""
    import redes
    cliente = redes.cliente_r2(env)
    bucket = env.get("R2_BUCKET", "catodo-audio")
    resultado = {}
    dia = lunes
    while dia <= domingo:
        estado = redes.leer_estado(cliente, bucket, dia.isoformat())
        if estado:
            resultado[dia.isoformat()] = estado
        dia += timedelta(days=1)
    return resultado


def bluesky(env, lunes, domingo, difusion=None):
    cuenta = cargar_yaml("settings.yaml").get("redes", {}).get("bluesky", "catodo.es")
    difusion = estados_difusion(env, lunes, domingo) if difusion is None else difusion
    publicados = [(e.get("redes") or {}).get("bluesky") or {} for e in difusion.values()]
    uris = [b["id"] for b in publicados if str(b.get("id", "")).startswith("at://")]
    totales = Counter()
    for i in range(0, len(uris), 25):
        for post in pedir("GET", f"{BLUESKY_PUBLICO}/app.bsky.feed.getPosts", params={"uris": uris[i:i + 25]})["posts"]:
            for campo in ("likeCount", "repostCount", "replyCount", "quoteCount"):
                totales[campo] += post.get(campo) or 0
    perfil = pedir("GET", f"{BLUESKY_PUBLICO}/app.bsky.actor.getProfile", params={"actor": cuenta})
    return {"posts": len(uris), "interacciones": dict(totales), "seguidores": perfil.get("followersCount", 0)}


# ---------------------------------------------------------------- web

def web(env, lunes, domingo):
    token, cuenta = env.get("CLOUDFLARE_ANALYTICS_TOKEN"), env.get("R2_ACCOUNT_ID")
    if not token or not cuenta:
        raise ErrorFuente("faltan CLOUDFLARE_ANALYTICS_TOKEN o R2_ACCOUNT_ID")
    cabeceras = {"Authorization": f"Bearer {token}"}
    sitio = AJUSTES.get("web_sitio")
    if not sitio:  # el «site tag» de Web Analytics (no es el token del fragmento)
        lista = pedir("GET", f"{CF_API}/accounts/{cuenta}/rum/site_info/list", headers=cabeceras).get("result") or []
        # (necesita además «Account Settings: Read» en el token; si no, poner el ajuste)
        sitio = next((s["site_tag"] for s in lista if (s.get("ruleset") or {}).get("zone_name") == "catodo.es"
                      or any(r.get("host") == "catodo.es" for r in s.get("rules") or [])), None) \
            or (lista[0]["site_tag"] if len(lista) == 1 else None)
        if not sitio:
            raise ErrorFuente("no encuentro el sitio de Web Analytics: pon su «site tag» en audiencia.web_sitio")
    consulta = """query($cuenta: String!, $filtro: AccountRumPageloadEventsAdaptiveGroupsFilter_InputObject) {
      viewer { accounts(filter: {accountTag: $cuenta}) {
        total: rumPageloadEventsAdaptiveGroups(filter: $filtro, limit: 1) { count sum { visits } }
        paginas: rumPageloadEventsAdaptiveGroups(filter: $filtro, limit: 8, orderBy: [count_DESC]) {
          count dimensions { requestPath } }
        referentes: rumPageloadEventsAdaptiveGroups(filter: $filtro, limit: 8, orderBy: [sum_visits_DESC]) {
          sum { visits } dimensions { refererHost } } } } }"""
    filtro = {"siteTag": sitio, "date_geq": lunes.isoformat(), "date_leq": domingo.isoformat(), "bot": 0}
    r = pedir("POST", f"{CF_API}/graphql", headers=cabeceras,
              json={"query": consulta, "variables": {"cuenta": cuenta, "filtro": filtro}})
    if r.get("errors"):
        raise ErrorFuente("; ".join(e.get("message", "?") for e in r["errors"]))
    datos = r["data"]["viewer"]["accounts"][0]
    total = (datos["total"] or [{}])[0]
    return {"medido_desde": medido_desde(lunes), "visitas": total.get("sum", {}).get("visits", 0), "paginas_vistas": total.get("count", 0),
            "paginas": [{"ruta": p["dimensions"]["requestPath"], "vistas": p["count"]} for p in datos["paginas"]],
            "referentes": [{"host": p["dimensions"]["refererHost"] or "(directo)", "visitas": p["sum"]["visits"]}
                           for p in datos["referentes"]]}


# ---------------------------------------------------------------- cifras de los paneles

def leer_cifras(texto):
    """{plataforma: número} de un texto libre como «Spotify 120, Apple 80 y Amazon 4»."""
    cifras = {}
    for clave in PLATAFORMAS:
        m = re.search(rf"{clave}\D{{0,30}}?(\d[\d.]*)", texto, re.I)
        if m:
            cifras[clave] = int(m.group(1).replace(".", ""))
    return cifras


def cliente_metricas(env):
    import ops
    return ops.cliente_r2(env), env.get("R2_BUCKET", "catodo-audio")


def leer_json_r2(env, clave):
    cliente, bucket = cliente_metricas(env)
    try:
        return json.loads(cliente.get_object(Bucket=bucket, Key=clave)["Body"].read())
    except cliente.exceptions.NoSuchKey:
        return None


def guardar_json_r2(env, clave, datos):
    cliente, bucket = cliente_metricas(env)
    cliente.put_object(Bucket=bucket, Key=clave, ContentType="application/json", CacheControl="no-store",
                       Body=json.dumps(datos, ensure_ascii=False, indent=2).encode())


def apuntar_cifras(env, texto, mes):
    """Guarda las cifras de los paneles de un mes (metricas/plataformas.json). Devuelve la nota."""
    cifras = leer_cifras(texto)
    if not cifras:
        return ("No he encontrado cifras en tu respuesta. Escribe, por ejemplo: "
                "«Spotify 120, Apple 80, Amazon 4». No he guardado nada.")
    clave = f"{CARPETA_R2}/plataformas.json"
    todas = leer_json_r2(env, clave) or {}
    todas[mes] = {**cifras, "texto": texto.strip(), "apuntado": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    guardar_json_r2(env, clave, todas)
    faltan = [PLATAFORMAS[p] for p in PLATAFORMAS if p not in cifras]
    lineas = ", ".join(f"{PLATAFORMAS[p]} {n}" for p, n in cifras.items())
    return f"Apuntadas las cifras de {nombre_mes(mes)}: {lineas}." + (
        f" Sin cifra de {', '.join(faltan)}." if faltan else "")


# ---------------------------------------------------------------- el informe

FUENTES = {"descargas": descargas, "youtube": youtube, "instagram": instagram, "bluesky": bluesky, "web": web}


def recoger(semana, env=None):
    """Todas las cifras de una semana; lo que falla queda en «errores»."""
    env = env or cargar_env()
    lunes, domingo = limites_semana(semana)
    datos = {"semana": semana, "desde": lunes.isoformat(), "hasta": domingo.isoformat(),
             "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "errores": {}}
    for nombre, fuente in FUENTES.items():
        try:
            datos[nombre] = fuente(env, lunes, domingo)
        except Exception as e:  # noqa: BLE001  una fuente rota no tumba las demás
            datos["errores"][nombre] = str(e)[:300]
    return datos


def numero(n):
    return f"{int(round(n or 0)):,}".replace(",", ".")


DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
NOMBRES_FUENTES = {"descargas": "Descargas", "youtube": "YouTube", "instagram": "Instagram", "bluesky": "Bluesky",
                   "web": "Web", "histórico": "Histórico (R2)", "semana anterior": "Semana anterior"}


def dia_mes(dia):
    return f"{dia.day:02d}/{dia.month:02d}"


def tabla(cabecera, filas):
    """Una tabla de markdown (GFM: el hilo de ops la pinta y en el móvil se desplaza)."""
    def celda(valor):
        return str(valor).replace("|", "\\|").replace("\n", " ")
    lineas = ["| " + " | ".join(cabecera) + " |", "|" + "|".join(" --- " for _ in cabecera) + "|"]
    lineas += ["| " + " | ".join(celda(v) for v in fila) + " |" for fila in filas]
    return lineas


def cuantos(n, singular, plural):
    return f"{numero(n)} {singular if int(round(n or 0)) == 1 else plural}"


def porcentaje(n, total):
    return f"{n / total * 100:.0f} %" if total else "–"


def filas_episodios(d, domingo, generado, dias=7):
    """El más reciente primero. La ventana de un episodio son sus `dias` primeros días: abierta si
    no ha acabado (o no ha acabado la semana del informe); sin contador si acabó antes de que
    el contador empezara, y a medias si empezó antes."""
    desde_contador = date.fromisoformat(d["contador_desde"]) if d.get("contador_desde") else None
    filas = []
    episodios_ventana = d["por_episodio"] if dias == 7 else d[f"por_episodio_{dias}"]
    for e in sorted(episodios_ventana, key=lambda e: e["fecha"], reverse=True):
        fecha = date.fromisoformat(e["fecha"])
        cierre = fecha + timedelta(days=dias - 1)
        if desde_contador and cierre < desde_contador:
            cifra, nota = "–", "sin medir"
        else:
            cifra = numero(e[f"a_{dias}_dias"])
            notas = []
            if desde_contador and fecha < desde_contador:
                notas.append(f"medido desde el {dia_mes(desde_contador)}")
            if not e["completo"] or cierre >= generado:
                notas.append(f"cuenta hasta el {dia_mes(cierre)}")
            nota = "; ".join(notas)
        filas.append([f"nº {e['numero']}" if e.get("numero") else "–", f"{DIAS[fecha.weekday()]} {dia_mes(fecha)}",
                      cifra, nota])
    return filas


def texto_informe(datos, anterior=None, en_curso=False):
    """«La semana en cifras» en markdown, para el aviso de ops, con tablas. `en_curso`: la semana
    de hoy, sin acabar (otro título y sin comparar con la anterior, que sí está entera)."""
    lunes, domingo = date.fromisoformat(datos["desde"]), date.fromisoformat(datos["hasta"])
    generado = date.fromisoformat(str(datos.get("generado") or datos["hasta"])[:10])
    if en_curso:
        titulo = f"## Esta semana, hasta hoy (desde el lunes {lunes.day} de {MESES[lunes.month - 1]})"
        anterior = None
    else:
        titulo = (f"## La semana en cifras ({lunes.day} de {MESES[lunes.month - 1]} al {domingo.day} de "
                  f"{MESES[domingo.month - 1]})")
    lineas = [titulo, ""]
    errores = datos.get("errores", {})

    def comparar(actual, previo):
        if not previo:
            return ""
        cambio = (actual - previo) / previo * 100
        return f" ({'+' if cambio >= 0 else ''}{cambio:.0f} % frente a la anterior)"

    def sin_medir(fuente):
        """(nada medido en la semana, "" o " (desde el DD/MM)") según cuándo empezó a medirse."""
        inicio = (fuente or {}).get("medido_desde") or (fuente or {}).get("contador_desde")
        if not inicio or inicio <= datos["desde"]:
            return False, ""
        return inicio > datos["hasta"], f" (desde el {dia_mes(date.fromisoformat(inicio))})"

    def bloque_descargas(d, previo, nombre="Descargas"):
        """El total, cada episodio en sus 7 primeros días y los que cumplen 30, apps y países, de
        una edición."""
        total = d["total"]
        salida = [f"### {nombre}: {numero(total)}{parcial}{comparar(total, previo)}", ""]
        if d["por_episodio"]:
            salida += tabla(["Episodio", "Publicado", "Descargas en sus 7 primeros días", "Nota"],
                            filas_episodios(d, domingo, generado)) + [""]
        if d.get("por_episodio_30"):
            salida += tabla(["Episodio", "Publicado", "Descargas en sus 30 primeros días", "Nota"],
                            filas_episodios(d, domingo, generado, 30)) + [""]
        if d["por_app"]:
            salida += tabla(["App", "Descargas", "Parte"], [[a, numero(n), porcentaje(n, total)]
                                                           for a, n in list(d["por_app"].items())[:6]]) + [""]
        if d["por_pais"]:
            salida += tabla(["País", "Descargas", "Parte"], [[p, numero(n), porcentaje(n, total)]
                                                            for p, n in list(d["por_pais"].items())[:5]]) + [""]
        return salida

    d = datos.get("descargas")
    nada, parcial = sin_medir(d)
    if d and nada:
        lineas += [f"### Descargas: sin medir. El contador empezó el {parcial[11:-1]}.", ""]
    elif d:
        previas = (anterior or {}).get("descargas") or {}
        lineas += bloque_descargas(d, previas.get("total"))
        # Las de cada adaptación, aparte (Cathode, en inglés): no se suman a las de Cátodo.
        for codigo, e in (d.get("ediciones") or {}).items():
            previo = ((previas.get("ediciones") or {}).get(codigo) or {}).get("total")
            lineas += bloque_descargas(e, previo, f"Descargas de {e.get('titulo', codigo)}")
        lineas += ["_Según IAB v2.3: sin robots ni centros de datos, una por oyente, episodio y día, y con al "
                   "menos un minuto bajado. No incluye Spotify, que sirve el audio desde sus servidores._", ""]

    redes = []
    y = datos.get("youtube")
    if y:
        tipos = y.get("por_tipo", {})
        video, shorts = tipos.get("video_on_demand", {}), tipos.get("shorts", {})
        ganados = sum(t.get("subscribersGained", 0) - t.get("subscribersLost", 0) for t in tipos.values())
        redes.append(["YouTube", "–",
                      f"{numero(video.get('views'))} episodios ({numero(video.get('engagedViews'))} comprometidas), "
                      f"{numero(shorts.get('views'))} Shorts",
                      "–", "–", f"{numero(video.get('estimatedMinutesWatched'))} min vistos de episodios",
                      f"{numero(y['suscriptores'])} ({'+' if ganados >= 0 else ''}{ganados})"])
    i = datos.get("instagram")
    if i:
        m = i["metricas"]
        otras = [cuantos(m[k], *n) for k, n in (("comments", ("comentario", "comentarios")),
                                                ("shares", ("compartido", "compartidos")),
                                                ("saves", ("guardado", "guardados"))) if m.get(k)]
        redes.append(["Instagram", cuantos(m.get("postCount"), "Reel", "Reels"), numero(m.get("views")),
                      numero(m.get("reach")), numero(m.get("reactions")), ", ".join(otras) or "–", "–"])
    b = datos.get("bluesky")
    if b:
        t = b["interacciones"]
        otras = [cuantos(t[k], *n) for k, n in (("repostCount", ("repost", "reposts")),
                                                ("replyCount", ("respuesta", "respuestas")),
                                                ("quoteCount", ("cita", "citas"))) if t.get(k)]
        redes.append(["Bluesky", cuantos(b["posts"], "post", "posts"), "–", "–", numero(t.get("likeCount")),
                      ", ".join(otras) or "–", numero(b["seguidores"])])
    if redes:
        lineas += ["### Redes", ""]
        lineas += tabla(["Red", "Publicado", "Vistas", "Alcance", "Me gusta", "Otras", "Seguidores"], redes) + [""]
        if y:
            lineas += ["_YouTube tarda 2 o 3 días: los últimos pueden faltar. Seguidores, entre paréntesis, "
                       "lo ganado en la semana._", ""]

    w = datos.get("web")
    nada, parcial = sin_medir(w)
    if w and nada:
        lineas += [f"### Web: sin medir. La analítica empezó el {parcial[11:-1]}.", ""]
    elif w:
        lineas += [f"### Web: {numero(w['visitas'])} visitas, {numero(w['paginas_vistas'])} páginas vistas{parcial}", ""]
        if w["paginas"]:
            lineas += tabla(["Página", "Vistas"], [[p["ruta"], numero(p["vistas"])] for p in w["paginas"][:5]]) + [""]
        referentes = [r for r in w["referentes"][:5] if r["visitas"]]
        if referentes:
            lineas += tabla(["Llegan desde", "Visitas"], [[r["host"], numero(r["visitas"])] for r in referentes]) + [""]

    if errores:
        lineas += ["### Sin datos", ""]
        lineas += [f"- **{NOMBRES_FUENTES.get(n, n)}:** {e}" for n, e in errores.items()]
        lineas.append("")
    return "\n".join(lineas).strip()


def texto_pedir_cifras(mes):
    return (f"**Cifras de {nombre_mes(mes)}:** contesta a este aviso con los oyentes del mes en cada panel, "
            "por ejemplo «Spotify 120, Apple 80, Amazon 4» (Spotify for Creators › Audiencia; Apple Podcasts "
            "Connect › Oyentes; Amazon Music for Podcasters › Oyentes). Se guardan en el histórico.")


def informe_semana(semana, env=None, guardar=True, en_curso=False):
    """Recoge la semana, la guarda en R2 (metricas/AAAA-Www.json) y devuelve el texto. Si no
    ha podido guardarla, lo deja en datos["errores"]["histórico"]."""
    env = env or cargar_env()
    datos = recoger(semana, env)
    anterior = None
    if guardar:
        try:
            guardar_json_r2(env, f"{CARPETA_R2}/{semana}.json", datos)
        except Exception as e:  # noqa: BLE001
            datos["errores"]["histórico"] = str(e)[:300]
    if not en_curso:
        try:
            previa = semana_iso(date.fromisoformat(datos["desde"]) - timedelta(days=7))
            anterior = leer_json_r2(env, f"{CARPETA_R2}/{previa}.json")
        except Exception as e:  # noqa: BLE001
            datos["errores"]["semana anterior"] = str(e)[:300]
    return texto_informe(datos, anterior, en_curso), datos


def seccion_aviso(fecha):
    """Lo que añade el aviso del episodio de `fecha`: (texto, admite respuesta de texto).
    El primer lunes de mes, la petición de las cifras de los paneles del mes anterior (el
    informe ya no va aquí: lo manda catodo.audiencia). Los demás días, ("", False)."""
    dia = date.fromisoformat(fecha)
    if es_primer_lunes(dia):
        return texto_pedir_cifras(mes_anterior(dia)), True
    return "", False


def trabajo_ops(env=None, hoy=None, avisado=None):
    """Lo que hace catodo.audiencia (scripts/ops/audiencia.sh), todos los días a las 8:00 y con
    «Ejecutar ahora». Guarda la semana pasada (cada día, más completa: YouTube tarda de 2 a 3
    días) y devuelve (texto de la salida, aviso o None, si ha podido guardarla).

    El aviso, el lunes, es la semana pasada entera; los demás días, cómo va la semana en curso.
    La salida lleva además la semana pasada. Avisa una vez al día (`avisado`: la fecha del
    último aviso): «Ejecutar ahora» se ve en la salida sin repetir el aviso, y si la de las
    8:00 falla, la que se lance a mano después avisa en su lugar. Desde el código de ops no se
    sabe si una ejecución es programada o a mano (la marca la consume el ejecutor)."""
    env = env or cargar_env()
    hoy = hoy or date.today()
    pasada = semana_pasada(hoy)
    texto_pasada, datos = informe_semana(pasada, env)
    guardada = "histórico" not in datos["errores"]
    if hoy.weekday() == 0:
        partes = [texto_pasada]
        titulo = f"Cátodo: la semana en cifras ({pasada})"
    else:
        texto_actual, _ = informe_semana(semana_iso(hoy), env, guardar=False, en_curso=True)
        partes = [texto_actual, texto_pasada]
        titulo = f"Cátodo: la semana, hasta el {hoy.day} de {MESES[hoy.month - 1]}"
    aviso = None
    if guardada and avisado != hoy.isoformat():
        aviso = {"message": partes[0],
                 "decision": {"title": titulo, "options": [{"key": "visto", "label": "Visto"}],
                              "defaultOption": "visto"}}
    return "\n\n".join(partes), aviso, guardada


def fichero_avisado():
    """Dónde apunta catodo.audiencia la fecha de su último aviso: en su HOME, fuera del clon."""
    return Path(os.environ.get("CATODO_AUDIENCIA_AVISADO") or Path.home() / "audiencia-avisado")


def main():
    parser = argparse.ArgumentParser(description="La audiencia de Cátodo: informe semanal y cifras de los paneles")
    parser.add_argument("--semana", help="AAAA-Www (por defecto, la pasada)")
    parser.add_argument("--json", action="store_true", help="las cifras en bruto, no el texto")
    parser.add_argument("--sin-guardar", action="store_true", help="no guarda el histórico en R2")
    parser.add_argument("--cifras", help="apunta las cifras de los paneles, p. ej. «Spotify 120, Apple 80, Amazon 4»")
    parser.add_argument("--mes", help="AAAA-MM de esas cifras (por defecto, el anterior)")
    parser.add_argument("--ops", action="store_true",
                        help="lo del trabajo catodo.audiencia: la semana en curso y la pasada, guardada, y el aviso del día")
    args = parser.parse_args()
    env = cargar_env()
    if args.ops:
        marca = fichero_avisado()
        avisado = marca.read_text().strip() if marca.exists() else None
        texto, aviso, guardada = trabajo_ops(env, avisado=avisado)
        print(texto)
        destino = os.environ.get("OPS_DECISION_FILE")
        if aviso and destino:
            Path(destino).write_text(json.dumps(aviso, ensure_ascii=False), encoding="utf-8")
            marca.write_text(date.today().isoformat())
        if not guardada:
            sys.exit("No se ha podido guardar la semana pasada en el histórico (ver «Sin datos»).")
        return
    if args.cifras:
        print(apuntar_cifras(env, args.cifras, args.mes or mes_anterior(date.today())))
        return
    texto, datos = informe_semana(args.semana or semana_pasada(), env, guardar=not args.sin_guardar)
    print(json.dumps(datos, ensure_ascii=False, indent=2) if args.json else texto)


if __name__ == "__main__":
    main()
