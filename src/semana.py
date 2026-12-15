"""Resumen de la semana de Cátodo: lo que pasó de lunes a viernes, por temas.

Uso:
    python src/semana.py [--semana AAAA-Www] [--simulacro]

Cada sábado a las 5:00 (el trabajo catodo.preparar de ops, src/ops.py semana) se escribe el resumen de la
semana que acaba de terminar a partir de la memoria de sus episodios publicados
(episodes/FECHA/memoria.json, «contadas»): una pasada de `claude -p` que agrupa las noticias
por tema y cuenta cómo evolucionó cada historia de un día a otro. Queda en
semanas/AAAA-Www.json y feed.py hace con él la página /semana/AAAA-Www.html.

Correcciones: la memoria ya lleva la versión corregida de lo contado cuando la corrección se
hizo antes de publicar (un comentario en ops reescribe «contadas»). Las de después
(`make corregir`, «correcciones» de la memoria) se le pasan aparte con la orden de que
manden sobre lo contado, y la página las enseña al final, sacadas de la memoria cada vez que
se regenera la web: si llega una corrección después del sábado, también sale.

Sin --semana, la semana ISO que termina el viernes más reciente (el sábado, la de esta).
Con --simulacro escribe el resultado en cache/semana/ en vez de semanas/, para verlo sin
tocar la web.
"""

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from comun import CONFIG, DIAS, EPISODIOS, RAIZ, cargar_yaml

SEMANAS = RAIZ / "semanas"
DIAS_CORTOS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]
SEMANA = re.compile(r"^(\d{4})-W(\d{2})$")


# ---------------------------------------------------------------- fechas

def semana_de(fecha):
    """«2026-W50» de una fecha ISO."""
    anio, numero, _ = date.fromisoformat(fecha).isocalendar()
    return f"{anio}-W{numero:02d}"


def semana_terminada(hoy=None):
    """La semana del viernes más reciente (hoy incluido): el sábado y el domingo, la de esa
    misma semana; de lunes a jueves, la anterior."""
    hoy = hoy or date.today()
    viernes = hoy - timedelta(days=(hoy.weekday() - 4) % 7)
    return semana_de(viernes.isoformat())


def dias(semana):
    """Las fechas ISO de lunes a viernes de una semana «AAAA-Www»."""
    m = SEMANA.match(semana)
    if not m:
        raise ValueError(f"Semana no válida: {semana} (se espera AAAA-Www, como 2026-W50)")
    lunes = date.fromisocalendar(int(m.group(1)), int(m.group(2)), 1)
    return [(lunes + timedelta(days=n)).isoformat() for n in range(5)]


def rango(semana):
    """«del 7 al 11 de diciembre de 2026» (o «del 28 de diciembre de 2026 al 1 de enero de 2027»)."""
    lunes, viernes = (date.fromisoformat(d) for d in (dias(semana)[0], dias(semana)[-1]))
    if lunes.year != viernes.year:
        return (f"del {lunes.day} de {MESES[lunes.month - 1]} de {lunes.year} "
                f"al {viernes.day} de {MESES[viernes.month - 1]} de {viernes.year}")
    if lunes.month != viernes.month:
        return f"del {lunes.day} de {MESES[lunes.month - 1]} al {viernes.day} de {MESES[viernes.month - 1]} de {viernes.year}"
    return f"del {lunes.day} al {viernes.day} de {MESES[viernes.month - 1]} de {viernes.year}"


def dia_corto(fecha):
    """«Lun 7»."""
    d = date.fromisoformat(fecha)
    return f"{DIAS_CORTOS[d.weekday()]} {d.day}"


# ---------------------------------------------------------------- noticias de la semana

def titulares_notas(fecha):
    """Los titulares de las noticias en las notas del episodio, en orden (son los de las anclas
    #noticia-N de su página): sin el dato curioso ni las correcciones."""
    ruta = EPISODIOS / fecha / "notas.md"
    if not ruta.exists():
        return []
    titulos = re.findall(r"(?m)^##\s+(.+?)\s*$", ruta.read_text(encoding="utf-8"))
    return [t for t in titulos if not t.lower().startswith(("correcci", "dato curioso"))]


def noticias(semana):
    """Las noticias contadas en los episodios publicados de la semana, en orden de emisión.

    Cada una con su id («2026-12-07#2»: fecha y número de la noticia en su episodio, el de su
    ancla #noticia-2), el titular de las notas y lo de la memoria. Devuelve también las
    correcciones registradas con `make corregir` de esos episodios."""
    lista, correcciones = [], []
    for fecha in dias(semana):
        ruta = EPISODIOS / fecha / "memoria.json"
        if not ruta.exists() or not (EPISODIOS / fecha / "publicacion.json").exists():
            continue
        memoria = json.loads(ruta.read_text(encoding="utf-8"))
        if not memoria.get("publicado"):
            continue
        titulares = titulares_notas(fecha)
        for n, c in enumerate(memoria.get("contadas", []), start=1):
            lista.append({"id": f"{fecha}#{n}", "fecha": fecha, "n": n,
                          "titular": titulares[n - 1] if n <= len(titulares) else c["titulo"],
                          "titulo": c["titulo"], "resumen": c.get("resumen", ""),
                          "asuntos_abiertos": c.get("asuntos_abiertos", []), "temas": c.get("temas", [])})
        for c in memoria.get("correcciones", []):
            correcciones.append({"episodio": fecha, "fecha": c.get("fecha"), "texto": c["texto"]})
    return lista, correcciones


# ---------------------------------------------------------------- la pasada de Claude

ESQUEMA = {
    "type": "object",
    "properties": {
        "titulo": {"type": "string", "description": "Titular del resumen, como el de un episodio: lo más gordo "
                                                    "de la semana en pocas palabras (máximo 90 caracteres)."},
        "entradilla": {"type": "string", "description": "Dos o tres frases con lo que deja la semana (máximo 300 "
                                                        "caracteres): sirve también de descripción para buscadores."},
        "temas": {"type": "array", "minItems": 2, "maxItems": 5, "items": {
            "type": "object",
            "properties": {
                "nombre": {"type": "string", "description": "Nombre corto del tema (máximo 60 caracteres)."},
                "texto": {"type": "string", "description": "Cómo evolucionó la historia de lunes a viernes, en "
                                                           "uno o dos párrafos (entre 80 y 180 palabras). Párrafos "
                                                           "separados por una línea en blanco."},
                "abierto": {"type": "string", "description": "Lo que queda por ver la semana que viene, en una "
                                                             "frase. Vacío si no queda nada."},
                "noticias": {"type": "array", "minItems": 1, "items": {"type": "string"},
                             "description": "Los id de las noticias de este tema, en orden de emisión."}},
            "required": ["nombre", "texto", "abierto", "noticias"]}},
        "breves": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "noticia": {"type": "string", "description": "El id de la noticia."},
                "texto": {"type": "string", "description": "Una o dos frases (máximo 45 palabras)."}},
            "required": ["noticia", "texto"]}},
    },
    "required": ["titulo", "entradilla", "temas", "breves"],
}

PROMPT = """Eres el editor de Cátodo. Hoy, sábado, preparas el resumen escrito de la semana para la web: lo que pasó de lunes a viernes, agrupado por temas, y sobre todo cómo evolucionó cada historia de un día a otro.

{persona}

# Lo que Cátodo contó esta semana ({rango})
Cada noticia lleva su id entre corchetes: [fecha#número]. Es lo que contó el episodio de ese día, ya revisado.

{noticias}

{correcciones}

# Tu tarea
1. Agrupa las noticias en temas: entre dos y cinco, de los que más dieron que hablar. Un tema es una historia que avanzó varios días (Nvidia y el contrabando de chips) o un asunto que se repitió desde ángulos distintos (la edad mínima en las redes). Un tema de una sola noticia solo si es de lo más importante de la semana.
2. En cada tema, cuenta cómo evolucionó: qué se supo primero, qué cambió después y en qué punto queda el viernes. Que se note el hilo («el lunes…», «dos días después…», «y el viernes…»), sin repetir cada noticia entera. En «abierto», lo que queda por ver la semana que viene, sacado de los asuntos abiertos.
3. Las noticias que no encajan en ningún tema van a «breves», cada una con una o dos frases.
4. Cada noticia de la lista va exactamente una vez: en un tema o en breves. Usa los id tal cual.
5. El titular («titulo») y la entradilla resumen la semana entera, no solo el primer tema.

# Reglas
- Solo puedes usar lo que está en la lista de arriba. No busques en internet ni añadas datos, cifras o declaraciones que no estén ahí. Si algo no estaba confirmado, sigue sin estarlo.
- Si algo de un día se corrigió o se matizó después (otro día de la semana o en las correcciones), cuenta la versión buena y no repitas la equivocada.
- Es un texto para leer, no para oír: frases claras, sin listas dentro del texto, sin enlaces ni Markdown, sin emojis. El tono es el de Cátodo (cercano, de tú, con escepticismo sano y opinión separada de los hechos), pero más sobrio que en voz: nada de saludos, firma ni despedida, y como mucho un guiño de humor en todo el resumen.
- Las acusaciones, siempre atribuidas y con «presuntamente», como en el episodio. Nunca en el titular ni en la entradilla.
- Si sale Anthropic, cuéntalo como cualquier otra empresa; el aviso de que Cátodo lo escribe un modelo de Anthropic ya está en la página.
"""


def persona_escrita():
    """De config/persona.md, lo que vale para un texto escrito: quién es Cátodo y las reglas de
    contenido (sin la estructura del episodio, el cierre ni el formato del guion, que son de voz)."""
    texto = (CONFIG / "persona.md").read_text(encoding="utf-8")
    partes = re.split(r"(?m)^(?=## )", texto)
    return "\n".join(p.strip() for p in partes
                     if p.startswith(("## Quién es Cátodo", "## Reglas de contenido"))).strip()


def texto_noticias(lista):
    lineas, dia = [], None
    for n in lista:
        if n["fecha"] != dia:
            dia = n["fecha"]
            lineas.append(f"\n## Episodio del {DIAS[date.fromisoformat(dia).weekday()]} ({dia})")
        linea = f"- [{n['id']}] **{n['titulo']}**: {n['resumen']}"
        if n["asuntos_abiertos"]:
            linea += " Asuntos abiertos: " + "; ".join(n["asuntos_abiertos"]) + "."
        lineas.append(linea)
    return "\n".join(lineas).strip()


def texto_correcciones(correcciones):
    if not correcciones:
        return "# Correcciones\nNo hay correcciones registradas de esta semana."
    lineas = ["# Correcciones (mandan sobre lo que se contó)"]
    lineas += [f"- Sobre el episodio del {c['episodio']}: {c['texto']}" for c in correcciones]
    return "\n".join(lineas)


def prompt(semana, lista, correcciones):
    return PROMPT.format(persona=persona_escrita(), rango=rango(semana), noticias=texto_noticias(lista),
                         correcciones=texto_correcciones(correcciones))


def problemas(resumen, lista):
    """Lo que no cuadra en el resumen: ids que no existen, repetidos o noticias que faltan."""
    validos = {n["id"] for n in lista}
    usados = [i for t in resumen["temas"] for i in t["noticias"]] + [b["noticia"] for b in resumen["breves"]]
    fallos = [f"la noticia {i} no existe" for i in usados if i not in validos]
    fallos += [f"la noticia {i} sale {usados.count(i)} veces" for i in sorted(set(usados)) if usados.count(i) > 1]
    fallos += [f"falta la noticia {i}" for i in sorted(validos - set(usados))]
    if len(resumen["titulo"]) > 110:
        fallos.append(f"el titular es demasiado largo ({len(resumen['titulo'])} caracteres)")
    return fallos


def ordenar(resumen, lista):
    """Las noticias de cada tema en orden de emisión, y las breves también."""
    orden = {n["id"]: i for i, n in enumerate(lista)}
    for t in resumen["temas"]:
        t["noticias"] = sorted(t["noticias"], key=lambda i: orden.get(i, 1e9))
    resumen["breves"] = sorted(resumen["breves"], key=lambda b: orden.get(b["noticia"], 1e9))
    return resumen


def escribir(semana, simulacro=False, intentos=2):
    """Escribe el resumen de la semana con Claude y lo guarda. Devuelve la ruta."""
    import claude_cli

    lista, correcciones = noticias(semana)
    if len(lista) < 3:
        raise SystemExit(f"La semana {semana} tiene {len(lista)} noticias publicadas: no hay resumen.")
    cl = cargar_yaml("settings.yaml")["claude"]
    carpeta = (RAIZ / "cache" / "semana") if simulacro else SEMANAS
    texto = prompt(semana, lista, correcciones)
    fallos = []
    for intento in range(1, intentos + 1):
        if fallos:
            texto += ("\n\n# Atención\nEn el intento anterior: " + "; ".join(fallos)
                      + ". Cada noticia de la lista tiene que ir exactamente una vez.")
        resumen = claude_cli.llamar(
            texto, modelo=cl.get("modelo_semana") or cl["modelo_guion"],
            esfuerzo=cl.get("esfuerzo_semana") or cl.get("esfuerzo_guion"), esquema=ESQUEMA,
            registro=RAIZ / "cache" / "semana" / f"{semana}-pasada-{intento}.json",
            tiempo_max=cl["tiempo_max_pasada_s"])
        fallos = problemas(resumen, lista)
        if not fallos:
            break
        print(f"  El resumen no cuadra ({'; '.join(fallos)}): lo pido otra vez.", flush=True)
    if fallos:
        raise SystemExit(f"El resumen de {semana} no cuadra: {'; '.join(fallos)}.")
    datos = {"semana": semana, "dias": dias(semana), "escrito": date.today().isoformat(),
             **ordenar(resumen, lista)}
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{semana}.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return ruta


# ---------------------------------------------------------------- la web

def publicadas(carpeta=None):
    """Los resúmenes escritos, de más reciente a más antiguo."""
    carpeta = carpeta or SEMANAS
    return [json.loads(r.read_text(encoding="utf-8"))
            for r in sorted(carpeta.glob("*.json"), reverse=True) if SEMANA.match(r.stem)]


def url(cfg, semana):
    return f"{cfg['web'].rstrip('/')}/semana/{semana}.html"


def numero_semana(semana):
    return int(SEMANA.match(semana).group(2))


def descripcion(resumen):
    from feed import recortar
    return recortar(resumen["entradilla"], 155)


def _parrafos(texto):
    import html
    return "\n".join(f"    <p>{html.escape(' '.join(p.split()))}</p>" for p in re.split(r"\n\s*\n", texto) if p.strip())


def _enlace_noticia(id_, por_id):
    """<li> de una noticia en la línea del tiempo de un tema: el día y su titular, que lleva a
    la noticia en la página de su episodio (#noticia-N)."""
    import html
    fecha, n = id_.split("#")
    titular = por_id[id_]["titular"] if id_ in por_id else id_
    return (f'<li><span class="dia">{dia_corto(fecha)}</span>'
            f'<a href="/episodios/{fecha}.html#noticia-{n}">{html.escape(titular)}</a></li>')


def pagina(resumen, cfg, anterior=None, siguiente=None):
    """La página /semana/AAAA-Www.html."""
    import html

    import feed

    semana = resumen["semana"]
    lista, correcciones = noticias(semana)
    por_id = {n["id"]: n for n in lista}
    partes = []
    for i, t in enumerate(resumen["temas"], start=1):
        linea = "\n      ".join(_enlace_noticia(n, por_id) for n in t["noticias"])
        abierto = (f'\n    <p class="abierto"><strong>Lo que queda abierto:</strong> {html.escape(t["abierto"])}</p>'
                   if t.get("abierto", "").strip() else "")
        partes.append(f"""  <section class="tema" id="tema-{i}">
    <h2>{html.escape(t['nombre'])}</h2>
{_parrafos(t['texto'])}
    <ol class="linea" aria-label="Día a día">
      {linea}
    </ol>{abierto}
  </section>""")
    if resumen["breves"]:
        breves = "\n".join(
            f'    <li><span class="dia">{dia_corto(b["noticia"].split("#")[0])}</span>'
            f'<span>{html.escape(b["texto"])} <a href="/episodios/{b["noticia"].split("#")[0]}.html#noticia-'
            f'{b["noticia"].split("#")[1]}">{html.escape(por_id.get(b["noticia"], {}).get("titular", "La noticia"))} →</a>'
            f'</span></li>' for b in resumen["breves"])
        partes.append(f'  <section class="tema" id="breves">\n    <h2>Y además</h2>\n    <ul class="breves">\n{breves}\n    </ul>\n  </section>')
    if correcciones:
        filas = "\n".join(f'    <p>• Sobre el <a href="/episodios/{c["episodio"]}.html#correcciones">episodio del '
                          f'{feed.fecha_corta(c["episodio"])}</a>: {html.escape(c["texto"])}</p>' for c in correcciones)
        partes.append(f'  <section class="tema" id="correcciones">\n    <h2>Correcciones</h2>\n{filas}\n  </section>')
    episodios = sorted({n["fecha"] for n in lista})
    escuchar = " · ".join(f'<a href="/episodios/{f}.html">{dia_corto(f)}</a>' for f in episodios)
    vecinos = ""
    if anterior or siguiente:
        def enlace(r, clase, texto):
            rel = "prev" if clase == "anterior" else "next"
            return (f'<a class="{clase}" rel="{rel}" href="/semana/{r["semana"]}.html"><span class="suave">{texto}</span>'
                    f'{html.escape(r["titulo"])}</a>')
        vecinos = ('<nav class="vecinos" aria-label="Otras semanas">'
                   + (enlace(anterior, "anterior", "← Semana anterior") if anterior else "<span></span>")
                   + (enlace(siguiente, "siguiente", "Semana siguiente →") if siguiente else "<span></span>")
                   + "</nav>")
    cuerpo = f"""  <p><a href="/">← Cátodo</a></p>
  <header class="cabecera">
    <div class="dato">Resumen de la semana · {rango(semana).replace(' ', chr(160))}</div>
    <h1>{html.escape(resumen['titulo'])}</h1>
  </header>
  <p class="entradilla">{html.escape(resumen['entradilla'])}</p>
  <nav class="indice" aria-label="Temas">{" · ".join(f'<a href="#tema-{i}">{html.escape(t["nombre"])}</a>' for i, t in enumerate(resumen["temas"], start=1))}</nav>
{chr(10).join(partes)}
  <p class="suave aviso-semana">Escrito con inteligencia artificial (Claude) a partir de lo que contó Cátodo en los episodios de la semana, que revisan personas. Los episodios, con las fuentes de cada noticia: {escuchar}. Si ves un error, escríbenos desde <a href="/#contacto">el formulario de contacto</a>.</p>
  {feed.escucha_y_sigue(cfg)}
  {vecinos}"""
    direccion = url(cfg, semana)
    web = cfg["web"].rstrip("/")
    sabado = date.fromisoformat(resumen["dias"][-1]) + timedelta(days=1)
    publicado = datetime(sabado.year, sabado.month, sabado.day, 5, tzinfo=ZoneInfo("Europe/Madrid")).isoformat()
    datos = {"@type": "Article", "headline": resumen["titulo"], "description": resumen["entradilla"],
             "url": direccion, "inLanguage": "es", "datePublished": publicado,
             "image": cfg["imagen"],
             "author": {"@type": "Organization", "name": cfg["autor"], "url": f"{web}/"},
             "publisher": {"@type": "Organization", "name": cfg["autor"], "url": f"{web}/"},
             "isPartOf": feed.serie_ld(cfg),
             "about": [t["nombre"] for t in resumen["temas"]],
             "mentions": [{"@type": "PodcastEpisode", "url": f"{web}/episodios/{f}.html"} for f in episodios]}
    return feed.plantilla(f"{resumen['titulo']} · Resumen de la semana · Cátodo", descripcion(resumen), cuerpo,
                          cfg, url=direccion, tipo="article", publicado=publicado, datos=datos)


ESTILO = """
  .entradilla { font-size:1.15rem; line-height:1.5; margin:0 0 12px; }
  .indice { font-size:0.9rem; color:var(--suave); margin:0 0 8px; }
  .indice a { color:var(--suave); }
  .tema { padding:20px 0 4px; border-top:1px solid var(--borde); margin-top:20px; }
  .tema h2 { font-size:1.3rem; margin:0 0 10px; }
  .linea, .breves { list-style:none; padding:0; margin:14px 0; }
  .linea li, .breves li { display:grid; grid-template-columns:3.4em 1fr; gap:0 10px; margin:6px 0; align-items:baseline; }
  .linea { border-left:2px solid var(--acento); padding-left:12px; }
  .dia { font-size:0.8rem; text-transform:uppercase; letter-spacing:0.05em; color:var(--suave);
         font-variant-numeric:tabular-nums; white-space:nowrap; }
  .abierto { color:var(--suave); }
  .abierto strong { color:var(--texto); font-weight:600; }
  .aviso-semana { font-size:0.9rem; margin-top:32px; }
  .portada-semana { display:flex; align-items:center; gap:12px; margin:32px 0 0; padding:12px 16px;
                    border:1px solid var(--borde); border-radius:12px; background:var(--caja);
                    text-decoration:none; color:var(--texto); transition:border-color .2s, box-shadow .2s; }
  .portada-semana:hover { border-color:var(--acento); box-shadow:0 0 18px rgba(34,211,238,.15); }
  .portada-semana .dato { font-size:0.75rem; margin-bottom:2px; }
  .portada-semana strong { display:block; font-weight:600; line-height:1.35; }
  .portada-semana .flecha { margin-left:auto; padding-left:8px; color:var(--acento); font-size:1.15rem; }
"""


def bloque_portada(resumenes):
    """El enlace al último resumen en la portada, bajo «Escúchalo en» y «Síguelo en». "" si no hay."""
    import html
    if not resumenes:
        return ""
    r = resumenes[0]
    return (f'  <a class="portada-semana" href="/semana/{r["semana"]}.html"><span>'
            f'<span class="dato">Resumen de la semana · {rango(r["semana"]).replace(" ", chr(160))}</span>'
            f'<strong>{html.escape(r["titulo"])}</strong></span><span class="flecha" aria-hidden="true">→</span></a>\n')


def generar_paginas(destino, cfg, resumenes=None):
    """docs/semana/AAAA-Www.html de cada resumen. Devuelve la lista de resúmenes."""
    resumenes = publicadas() if resumenes is None else resumenes
    if not resumenes:
        return []
    (destino / "semana").mkdir(parents=True, exist_ok=True)
    for i, r in enumerate(resumenes):
        anterior = resumenes[i + 1] if i + 1 < len(resumenes) else None
        siguiente = resumenes[i - 1] if i > 0 else None
        (destino / "semana" / f"{r['semana']}.html").write_text(pagina(r, cfg, anterior, siguiente), encoding="utf-8")
    return resumenes


def main():
    parser = argparse.ArgumentParser(description="Resumen de la semana de Cátodo")
    parser.add_argument("--semana", default=None, help="AAAA-Www (por defecto, la que termina el viernes más reciente)")
    parser.add_argument("--simulacro", action="store_true", help="lo deja en cache/semana/, sin tocar la web")
    parser.add_argument("--prompt", action="store_true", help="solo enseña el prompt")
    args = parser.parse_args()
    semana = args.semana or semana_terminada()
    if args.prompt:
        print(prompt(semana, *noticias(semana)))
        return
    ruta = escribir(semana, args.simulacro)
    print(f"Resumen de la semana {semana}: {ruta.relative_to(RAIZ)}")


if __name__ == "__main__":
    sys.exit(main())
