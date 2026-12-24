"""Fase 4: genera el feed RSS del podcast y las páginas de la web en docs/.

Uso:
    python src/feed.py

Recorre los episodios publicados (los que tienen episodes/AAAA-MM-DD/publicacion.json,
que escribe publish.py) y regenera:
  - docs/feed.xml: RSS de podcast válido para Apple Podcasts y Spotify;
  - docs/sitemap.xml: las páginas que debe indexar Google (sin legal.html);
  - docs/index.html: portada con el último episodio y los anteriores (EN_PORTADA);
  - docs/episodios/index.html: todos los episodios, por meses;
  - docs/episodios/AAAA-MM-DD.html: una página por episodio con notas y el guion completo;
  - docs/temas/: una página por tema recurrente (config/temas.yaml) y su índice;
  - docs/semana/AAAA-Www.html: el resumen de cada semana (semanas/AAAA-Www.json, src/semana.py);
  - docs/<edición>/: el feed y la web de cada adaptación que ya tenga episodios (src/web_edicion.py),
    y en las páginas de los dos idiomas, los enlaces hreflang de una a otra.
"""

import html
import json
import re
from datetime import datetime
from email.utils import format_datetime
from urllib.parse import urlparse
from xml.sax.saxutils import escape

import ediciones
import memoria
import semana
from comun import EPISODIOS, RAIZ, cargar_yaml

DOCS = RAIZ / "docs"

# Los textos de la web que cambian con la edición: estos son los de Cátodo, y una adaptación pone los
# suyos en `textos` de su config/<edición>/podcast.yaml (tx).
TEXTOS = {
    "escuchalo_en": "Escúchalo en", "siguelo_en": "Síguelo en", "escuchalo_en_marca": "Escúchalo en {nombre}",
    "ultimo_episodio": "Último episodio", "anteriores": "Episodios anteriores", "episodio": "Episodio",
    "min": "min", "notas_capitulos": "Notas, capítulos y fuentes", "y_mas": "Y {n} más: notas, capítulos y fuentes",
    "noticias_del_episodio": "Las noticias del episodio", "escuchar_episodio": "Escuchar el episodio: {titulo}",
    "capitulos": "Capítulos", "leer_guion": "Leer el guion completo", "anterior": "Anterior", "siguiente": "Siguiente",
    "otros_episodios": "Otros episodios", "portada_episodio": "Portada del episodio",
    "meses": ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"],
    "formulario": {
        "de": "Web de {titulo}", "titulo": "Escribe a {titulo}", "cerrar": "Cerrar", "sobre_que": "¿Sobre qué?",
        "mensaje": "Mensaje", "nombre": "Nombre (opcional)", "correo": "Tu correo, para responderte",
        "trampa": "No marques esta casilla",
        "aviso": 'Usaremos tu correo solo para responderte. Más en <a href="/legal.html#privacidad">privacidad</a>.',
        "enviar": "Enviar", "asunto": "Cátodo", "enviando": "Enviando…",
        "enviado": "Enviado. Gracias: te contestaremos a tu correo.",
        "error": "No se ha podido enviar. Inténtalo de nuevo en un rato."},
}


def tx(cfg, clave):
    """Un texto de la web en el idioma de la edición de `cfg` (sus `textos`) o, si no lo tiene, en español."""
    return ((cfg or {}).get("textos") or {}).get(clave, TEXTOS[clave])


def ruta_web(cfg):
    """La ruta de la web de la edición dentro de catodo.es: "" para Cátodo, "/en" para Cathode."""
    return urlparse((cfg or {}).get("web", "")).path.rstrip("/")


def url_episodio(ep, cfg=None):
    """La ruta de la página de un episodio: /episodios/FECHA.html, /en/episodes/FECHA.html."""
    return f"{ruta_web(cfg)}/{(cfg or {}).get('carpeta_web', 'episodios')}/{ep['fecha']}.html"


def es_correccion(titulo):
    return titulo.lower().startswith(("correcci", "correction"))

# ---------------------------------------------------------------- Markdown mínimo


def _en_linea(texto):
    """Escapa HTML y convierte enlaces, negritas y cursivas de Markdown."""
    t = html.escape(texto, quote=False)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
               lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\w)\*([^*]+)\*(?!\w)", r"<em>\1</em>", t)
    return t


def ancla_noticia(titulo, n):
    """El id de un título de segundo nivel de las notas: noticia-1, noticia-2…
    (correcciones, si un día las hay como sección propia)."""
    return "correcciones" if es_correccion(titulo) else f"noticia-{n}"


def md_a_html(texto, nivel_titulos=2, anclas=False):
    """Convierte el Markdown sencillo de notas y guiones a HTML.

    Con anclas, cada título de segundo nivel (## de las notas, una noticia) lleva su id
    (ancla_noticia), para enlazar y citar cada noticia: /episodios/FECHA.html#noticia-2."""
    bloques, parrafo, noticias = [], [], 0

    def cerrar():
        if parrafo:
            bloques.append("<p>" + "<br>".join(_en_linea(l) for l in parrafo) + "</p>")
            parrafo.clear()

    for linea in texto.splitlines():
        s = linea.strip()
        cabecera = re.match(r"^(#{1,6})\s+(.*)$", s)
        if not s:
            cerrar()
        elif cabecera:
            cerrar()
            n = min(6, len(cabecera.group(1)) + nivel_titulos - 1)
            atributo = ""
            if anclas and len(cabecera.group(1)) == 2:
                ancla = ancla_noticia(cabecera.group(2), noticias + 1)
                noticias += ancla != "correcciones"
                atributo = f' id="{ancla}"'
            bloques.append(f"<h{n}{atributo}>{_en_linea(cabecera.group(2))}</h{n}>")
        elif s in ("---", "***"):
            cerrar()
            bloques.append("<hr>")
        elif s.startswith(("- ", "* ")):
            cerrar()
            bloques.append(f"<p>• {_en_linea(s[2:])}</p>")
        else:
            parrafo.append(s)
    cerrar()
    return "\n".join(bloques)


# ---------------------------------------------------------------- episodios


def episodios_publicados(edicion=None):
    """Los episodios publicados de la edición (la española si no se dice), del más reciente al primero."""
    edicion = edicion or ediciones.Edicion()
    patron = "*/publicacion.json" if edicion.original else f"*/{edicion.codigo}/publicacion.json"
    nombre = edicion.podcast["titulo"]
    episodios = []
    for pub in sorted(EPISODIOS.glob(patron), reverse=True):
        datos = json.loads(pub.read_text(encoding="utf-8"))
        carpeta = pub.parent
        notas = (carpeta / "notas.md").read_text(encoding="utf-8")
        titulo = re.search(r"(?m)^#\s+(.+)$", notas)
        datos["titulo"] = datos.get("titulo") or (titulo.group(1).strip() if titulo else f"{nombre} · {datos['fecha']}")
        datos["notas_md"] = re.sub(r"(?m)^#\s+.+$\n?", "", notas, count=1).strip()
        datos["guion_md"] = (carpeta / "guion.md").read_text(encoding="utf-8")
        capitulos = carpeta / "capitulos.json"
        datos["capitulos"] = (json.loads(capitulos.read_text(encoding="utf-8"))["chapters"]
                              if capitulos.exists() else [])
        episodios.append(datos)
    return episodios


def duracion_hms(segundos):
    s = int(round(segundos))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def fecha_rfc(iso):
    return format_datetime(datetime.fromisoformat(iso))


def marca(segundos):
    """0:41 o 1:02:05, como se escriben los capítulos en las notas."""
    s = int(segundos)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def hms(segundos):
    """00:00:41.250, para Podlove Simple Chapters."""
    ms = round(segundos * 1000)
    return f"{ms // 3600000:02d}:{ms % 3600000 // 60000:02d}:{ms % 60000 // 1000:02d}.{ms % 1000:03d}"


def duracion_iso(segundos):
    """PT10M44S, la duración de schema.org (ISO 8601)."""
    s = int(round(segundos))
    h, m, s = s // 3600, s % 3600 // 60, s % 60
    return "PT" + (f"{h}H" if h else "") + (f"{m}M" if m or h else "") + f"{s}S"


def recortar(texto, limite=155):
    """El texto entero si cabe; si no, cortado en un límite de palabra y con «…»."""
    texto = " ".join(texto.split())
    if len(texto) <= limite:
        return texto
    corte = texto[:limite].rsplit(" ", 1)[0].rstrip(" ,;:·-–—")
    return corte + "…"


def noticias_de_notas(notas_md):
    """[(titular, resumen)] de cada noticia de las notas (## titular y su primer párrafo de texto)."""
    noticias = []
    for bloque in re.split(r"(?m)^##\s+", notas_md)[1:]:
        titular, _, resto = bloque.partition("\n")
        resumen = next((l.strip() for l in resto.splitlines()
                        if l.strip() and not l.strip().startswith(("[", "#", "---"))), "")
        noticias.append((titular.strip(), resumen))
    return noticias


def resumen_episodio(ep, limite=155):
    """La descripción de la página del episodio (buscadores y redes): sus titulares, uno tras otro."""
    titulares = [t for t, _ in noticias_de_notas(ep["notas_md"]) if not es_correccion(t)]
    return recortar("; ".join(titulares) or ep["titulo"], limite)


def capitulos_texto(ep, cfg=None):
    """Los capítulos en las notas del feed: Apple los hace pulsables y Spotify los usa si no hay otros."""
    if not ep.get("capitulos"):
        return ""
    lineas = "<br>".join(f"{marca(c['startTime'])} {html.escape(c['title'])}" for c in ep["capitulos"])
    return f"<p><strong>{tx(cfg, 'capitulos')}</strong><br>{lineas}</p>"


def descripcion_episodio(ep, cfg, capitulos=True, anclas=False):
    cuerpo = ((capitulos_texto(ep, cfg) + "\n" if capitulos and ep.get("capitulos") else "")
              + md_a_html(ep["notas_md"], nivel_titulos=3, anclas=anclas))
    if cfg.get("aviso_contiene", "inteligencia artificial") not in ep["notas_md"].lower():
        cuerpo += f"\n<p>{html.escape(cfg['aviso_ia'])}</p>"
    return cuerpo


# ---------------------------------------------------------------- feed RSS


def capitulos_feed(ep, web, carpeta="episodios"):
    """Capítulos en el feed: JSON de Podcasting 2.0 (enlazado) y Podlove Simple Chapters (Spotify)."""
    if not ep.get("capitulos"):
        return ""
    psc = "\n".join(f'        <psc:chapter start="{hms(c["startTime"])}" title="{escape(c["title"], {chr(34): "&quot;"})}"/>'
                    for c in ep["capitulos"])
    return (f'      <podcast:chapters url="{web}/{carpeta}/{ep["fecha"]}-capitulos.json" type="application/json+chapters"/>\n'
            f'      <psc:chapters version="1.2">\n{psc}\n      </psc:chapters>')


def generar_feed(episodios, cfg):
    web = cfg["web"].rstrip("/")
    carpeta = cfg.get("carpeta_web", "episodios")
    items = []
    for ep in episodios:
        pagina = f"{web}/{carpeta}/{ep['fecha']}.html"
        items.append(f"""    <item>
      <title>{escape(ep['titulo'])}</title>
      <link>{pagina}</link>
      <guid isPermaLink="false">{cfg.get('archivo', 'catodo')}-{ep['fecha']}</guid>
      <pubDate>{fecha_rfc(ep['publicado_en'])}</pubDate>
      <description><![CDATA[{descripcion_episodio(ep, cfg)}]]></description>
      <enclosure url="{escape(ep['url_audio'])}" length="{ep['bytes']}" type="audio/mpeg"/>
      {f'<itunes:image href="{escape(ep["url_portada"])}"/>' if ep.get("url_portada") else ""}
{capitulos_feed(ep, web, carpeta)}
      <itunes:duration>{duracion_hms(ep['duracion_s'])}</itunes:duration>
      <itunes:episode>{ep['numero']}</itunes:episode>
      <itunes:episodeType>full</itunes:episodeType>
      <itunes:explicit>{'true' if cfg['explicito'] else 'false'}</itunes:explicit>
    </item>""")
    ultima = fecha_rfc(episodios[0]["publicado_en"]) if episodios else format_datetime(datetime.now().astimezone())
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"
     xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:podcast="https://podcastindex.org/namespace/1.0" xmlns:psc="http://podlove.org/simple-chapters">
  <channel>
    <title>{escape(cfg.get('titulo_feed') or cfg['titulo'])}</title>
    <link>{web}/</link>
    <atom:link href="{web}/feed.xml" rel="self" type="application/rss+xml"/>
    <language>{cfg['idioma']}</language>
    <copyright>{escape(cfg['copyright'])}</copyright>
    <description>{escape(cfg['descripcion'])}</description>
    <lastBuildDate>{ultima}</lastBuildDate>
    <itunes:subtitle>{escape(cfg['subtitulo'])}</itunes:subtitle>
    <itunes:summary>{escape(cfg['descripcion'])}</itunes:summary>
    <itunes:author>{escape(cfg['autor'])}</itunes:author>
    <itunes:owner>
      <itunes:name>{escape(cfg['autor'])}</itunes:name>
      <itunes:email>{escape(cfg['email'])}</itunes:email>
    </itunes:owner>
    <itunes:image href="{escape(cfg['imagen'])}"/>
    <image><url>{escape(cfg['imagen'])}</url><title>{escape(cfg.get('titulo_feed') or cfg['titulo'])}</title><link>{web}/</link></image>
    <itunes:category text="{escape(cfg['categoria'])}"><itunes:category text="{escape(cfg['subcategoria'])}"/></itunes:category>
    <itunes:explicit>{'true' if cfg['explicito'] else 'false'}</itunes:explicit>
    <itunes:type>episodic</itunes:type>
{chr(10).join(items)}
  </channel>
</rss>
"""


def generar_sitemap(episodios, cfg, resumenes=(), temas=(), otras=()):
    """docs/sitemap.xml para Search Console: portada, sobre.html, el archivo, cada episodio, cada resumen
    de la semana y los temas. legal.html se queda fuera a propósito (además lleva noindex)."""
    web = cfg["web"].rstrip("/")
    urls = [(f"{web}/", episodios[0]["publicado_en"][:10] if episodios else None),
            (f"{web}/sobre.html", None),
            (f"{web}/episodios/", episodios[0]["publicado_en"][:10] if episodios else None)]
    urls += [(f"{web}/episodios/{ep['fecha']}.html", ep["publicado_en"][:10]) for ep in episodios]
    urls += [(semana.url(cfg, r["semana"]), r.get("escrito")) for r in resumenes]
    if temas:
        urls.append((f"{web}/temas/", max(t["noticias"][0]["fecha"] for t in temas)))
        urls += [(f"{web}/temas/{t['slug']}.html", t["noticias"][0]["fecha"]) for t in temas]
    urls += list(otras)  # las páginas de las otras ediciones (catodo.es/en/…)
    entradas = "\n".join(
        f"  <url><loc>{escape(loc)}</loc>{f'<lastmod>{fecha}</lastmod>' if fecha else ''}</url>"
        for loc, fecha in urls)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{entradas}
</urlset>
"""


# ---------------------------------------------------------------- web

# El pie, también en docs/sobre.html y docs/legal.html (actualizar_pie).
ESTILO_PIE = """  footer { margin-top:48px; font-size:0.85rem; color:var(--suave); display:flex; flex-wrap:wrap;
           justify-content:space-between; align-items:center; gap:12px 24px;
           padding-top:20px; border-top:1px solid var(--borde); }
  footer a { color:var(--suave); }
  footer nav { margin:0; }
  footer nav a { white-space:nowrap; }
  footer .redes { display:flex; gap:16px; }
  footer .redes a { display:block; line-height:0; }
  footer .redes a:hover { color:var(--texto); }
  .contacto { width:min(480px, calc(100vw - 32px)); max-height:calc(100dvh - 32px); padding:0; font-size:1rem;
              border:1px solid var(--borde); border-radius:14px; background:var(--caja); color:var(--texto); }
  .contacto::backdrop { background:rgba(5,5,10,.75); }
  .contacto form { position:relative; display:grid; gap:14px; padding:22px 22px 20px; }
  .contacto h2 { margin:0; font-size:1.25rem; }
  .contacto p { margin:0; }
  .contacto .cerrar { position:absolute; top:10px; right:10px; width:36px; height:36px; font:inherit; font-size:1.5rem;
                      line-height:1; color:var(--suave); background:none; border:0; border-radius:8px; cursor:pointer; }
  .contacto .cerrar:hover { color:var(--texto); }
  .contacto fieldset { border:0; padding:0; margin:0; display:flex; flex-wrap:wrap; gap:8px; }
  .contacto legend { padding:0; margin-bottom:8px; font-size:0.9rem; color:var(--suave); }
  .contacto .asunto { position:relative; }
  .contacto .asunto input { position:absolute; opacity:0; inset:0; margin:0; }
  .contacto .asunto span { display:block; padding:5px 12px; font-size:0.9rem; border:1px solid var(--borde);
                           border-radius:999px; cursor:pointer; }
  .contacto .asunto input:checked + span { color:var(--acento); border-color:var(--acento); }
  .contacto .asunto input:focus-visible + span { outline:2px solid var(--acento); outline-offset:2px; }
  .contacto .campo { display:grid; gap:4px; font-size:0.9rem; color:var(--suave); }
  .contacto .fila { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
  .contacto input[type=text], .contacto input[type=email], .contacto textarea {
    font:inherit; font-size:1rem; color:var(--texto); background:var(--fondo); border:1px solid var(--borde);
    border-radius:8px; padding:8px 10px; }
  .contacto input:focus, .contacto textarea:focus { outline:none; border-color:var(--acento); }
  .contacto textarea { min-height:120px; resize:vertical; }
  .contacto .aviso { font-size:0.8rem; color:var(--suave); }
  .contacto .aviso a { color:var(--suave); }
  .contacto .acciones { display:flex; flex-wrap:wrap; align-items:center; gap:10px 16px; }
  .contacto .enviar { font:inherit; font-weight:600; color:var(--fondo); background:var(--acento); border:0;
                      border-radius:8px; padding:8px 20px; cursor:pointer; }
  .contacto .enviar:disabled { opacity:.6; cursor:wait; }
  .contacto .estado { font-size:0.9rem; }
  .contacto .estado.error { color:#fca5a5; }
  .contacto .trampa { position:absolute; left:-9999px; width:1px; height:1px; overflow:hidden; }
  @media (max-width:520px) { .contacto .fila { grid-template-columns:1fr; } }
"""


# «Escúchalo en» y «Síguelo en» (escucha_y_sigue): botones del ancho de su nombre, todos iguales en
# reposo (icono blanco: Apple y Spotify no admiten otro color que el suyo, el blanco o el negro) y,
# al pasar el ratón o con el foco, el icono en el color de su marca y el borde teñido de él. El fondo
# no se tiñe: Spotify pide su verde solo sobre negro o blanco.
ESTILO_ESCUCHA = """
  .seccion { font-size:0.8rem; font-weight:600; text-transform:uppercase; letter-spacing:0.1em; color:var(--suave);
             margin:32px 0 12px; display:flex; align-items:center; gap:12px; }
  .seccion::after { content:""; flex:1; height:1px; background:var(--borde); }
  .escucha-y-sigue { margin:28px 0 8px; }
  .escucha-y-sigue .seccion { margin-top:0; }
  .donde + .donde { margin-top:24px; }
  .degradados { position:absolute; width:0; height:0; overflow:hidden; }
  .botones { list-style:none; margin:0; padding:0; display:flex; flex-wrap:wrap; gap:8px; }
  .marca { display:flex; align-items:center; gap:9px; height:42px; padding:0 14px 0 12px; box-sizing:border-box;
           border:1px solid var(--borde); border-radius:10px; background:var(--caja); color:var(--texto);
           text-decoration:none; font-size:0.9rem; white-space:nowrap;
           transition:border-color .2s ease, box-shadow .2s ease; }
  .marca svg { flex:none; color:#fff; transition:color .2s ease; }
  .marca:hover, .marca:focus-visible { border-color:color-mix(in srgb, var(--marca) 65%, var(--borde));
                                       box-shadow:0 0 14px color-mix(in srgb, var(--marca) 18%, transparent); }
  .marca:hover svg, .marca:focus-visible svg { color:var(--marca); }
  .marca:focus-visible { outline:2px solid var(--marca); outline-offset:2px; }
  .m-applepodcasts:hover svg, .m-applepodcasts:focus-visible svg { fill:url(#g-applepodcasts) var(--marca); }
  .m-instagram:hover svg, .m-instagram:focus-visible svg { fill:url(#g-instagram) var(--marca); }
  @media (prefers-reduced-motion:reduce) { .marca, .marca svg { transition:none; } }
"""

# La portada (generar_portada) y el archivo (generar_archivo): el último episodio destacado, las
# filas de episodio (día, titular, número y duración) y los botones a todos los episodios y a los temas.
ESTILO_PORTADA = """
  a:focus-visible, button:focus-visible { outline:2px solid var(--acento); outline-offset:3px; border-radius:6px; }
  .intro { margin:4px 0 0; }
  .intro a { white-space:nowrap; }
  .destacado { display:grid; grid-template-columns:148px 1fr; gap:0 20px; align-items:center; }
  .destacado.sin-portada { grid-template-columns:1fr; }
  .destacado .portada-ep { display:block; line-height:0; }
  .destacado .portada-ep img { width:148px; height:148px; border-radius:14px; display:block;
                               box-shadow:0 0 32px rgba(34,211,238,.18); }
  .destacado h3 { font-size:1.45rem; line-height:1.25; margin:0; letter-spacing:-0.01em; }
  .destacado h3 a { color:var(--texto); text-decoration:none; }
  .destacado h3 a:hover { color:var(--acento); text-decoration:underline; }
  .destacado audio, .destacado .noticias, .destacado .notas { grid-column:1 / -1; }
  .destacado audio { margin:16px 0 6px; }
  .noticias { list-style:none; padding:0; margin:6px 0 4px; font-size:0.95rem; }
  .noticias li { display:grid; grid-template-columns:3em 1fr; gap:0 8px; padding:3px 0; }
  .noticias .t { color:var(--suave); font-size:0.8rem; font-variant-numeric:tabular-nums; padding-top:2px; }
  .destacado .notas { font-size:0.9rem; margin-top:6px; }
  .lista { list-style:none; padding:0; margin:0; border-top:1px solid var(--borde); }
  .lista li { display:grid; grid-template-columns:4.6em 1fr auto; gap:0 14px; align-items:baseline;
              padding:10px 0; border-bottom:1px solid var(--borde); }
  .fecha { display:flex; flex-direction:column; line-height:1.1; font-variant-numeric:tabular-nums; }
  .fecha b { font-size:1.15rem; font-weight:600; }
  .fecha small { font-size:0.72rem; color:var(--suave); }
  .lista a { color:var(--texto); text-decoration:none; line-height:1.4; }
  .lista a:hover { color:var(--acento); text-decoration:underline; }
  .lista .meta { font-size:0.8rem; color:var(--suave); font-variant-numeric:tabular-nums; white-space:nowrap; }
  .mas-episodios { list-style:none; margin:20px 0 0; padding:0; display:grid; grid-template-columns:1fr 1fr; gap:8px; }
  .mas-episodios .marca { justify-content:center; height:48px; font-weight:600; font-size:0.95rem; }
  .mas-episodios .marca svg { color:var(--suave); }
  .mas-episodios .marca:hover svg, .mas-episodios .marca:focus-visible svg { color:var(--marca); }
  .mas-episodios .marca small { font-weight:400; color:var(--suave); font-size:0.85rem; }
  .logo { display:inline-block; font-size:1.6rem; line-height:1; text-decoration:none; margin:0 0 20px; }
  .meses { list-style:none; font-size:0.9rem; margin:24px 0 0; padding:10px 0; border-top:1px solid var(--borde);
           border-bottom:1px solid var(--borde); }
  .meses li { display:flex; flex-wrap:wrap; gap:2px 14px; align-items:baseline; padding:2px 0; }
  .meses .anio { font-weight:600; min-width:3em; font-variant-numeric:tabular-nums; }
  .meses a { color:var(--suave); }
  .meses a:hover { color:var(--acento); }
  .mes { margin-top:28px; }
  .mes h2 { position:sticky; top:0; z-index:1; margin:0; padding:10px 0 8px; background:var(--fondo);
            font-size:1.05rem; display:flex; justify-content:space-between; align-items:baseline; gap:12px;
            scroll-margin-top:12px; }
  .mes h2 .suave { font-size:0.85rem; font-weight:400; }
  @media (max-width:520px) {
    .destacado { grid-template-columns:88px 1fr; gap:0 14px; }
    .destacado .portada-ep img { width:88px; height:88px; border-radius:10px; }
    .destacado h3 { font-size:1.1rem; }
    .destacado audio { margin-top:12px; }
    .lista li { grid-template-columns:3.8em 1fr; gap:0 12px; }
    .lista .meta { grid-column:2; }
    .mas-episodios .marca { flex-direction:column; gap:2px; height:auto; padding:10px 8px; white-space:normal;
                            text-align:center; line-height:1.25; }
  }
"""

ESTILO = """
  :root { color-scheme:dark; --fondo:#0e0d13; --texto:#ecece8; --suave:#9a9aa8; --acento:#22d3ee; --borde:#25242e; --caja:#16151d; }
  html { background:var(--fondo); }
  body { margin:0; background:var(--fondo); color:var(--texto); font-family:system-ui,-apple-system,sans-serif;
         line-height:1.6; padding:0 16px; }
  main { max-width:680px; margin:48px auto 64px; }
  a { color:var(--acento); }
  h1 { font-size:clamp(2.2rem,7vw,3.4rem); margin:0; letter-spacing:-0.02em; }
  h1 span { color:var(--acento); }
  @font-face { font-family:'Tilt Neon'; font-style:normal; font-weight:400; font-display:swap;
               src:url(/fuentes/tilt-neon-latin.woff2) format('woff2'); }
  .neon { font-family:'Tilt Neon',system-ui,sans-serif; font-weight:400; letter-spacing:0; color:#e8feff; text-shadow:0 0 4px #22d3ee,0 0 12px #22d3ee,0 0 30px rgba(34,211,238,.6),0 0 70px rgba(34,211,238,.35); }
  .suave { color:var(--suave); }
  .episodio { padding:20px 0; border-top:1px solid var(--borde); }
  .episodio h2 { font-size:1.15rem; margin:0 0 4px; }
  audio { width:100%; margin:10px 0; }
  details summary { cursor:pointer; color:var(--suave); margin-top:24px; }
  .con-portada { display:grid; grid-template-columns:112px 1fr; gap:0 18px; align-items:center; }
  .cabecera { margin:20px 0 16px; }
  .cabecera.con-portada { grid-template-columns:168px 1fr; gap:20px; align-items:center; }
  .cabecera .portada-ep { display:block; line-height:0; }
  .cabecera .portada-ep img { width:168px; height:168px; border-radius:14px; display:block;
                              box-shadow:0 0 32px rgba(34,211,238,.18); }
  .dato { font-size:0.85rem; color:var(--suave); text-transform:uppercase; letter-spacing:0.06em; margin-bottom:6px; }
  .cabecera h1 { font-size:1.6rem; line-height:1.2; letter-spacing:-0.01em; }
  @media (max-width:520px) {
    .cabecera.con-portada { grid-template-columns:96px 1fr; gap:14px; }
    .cabecera .portada-ep img { width:96px; height:96px; border-radius:10px; }
    .dato { font-size:0.75rem; letter-spacing:0.04em; }
    .cabecera h1 { font-size:1.2rem; }
  }

  .capitulos { list-style:none; padding:0; margin:18px 0; }
  .capitulos li { margin:4px 0; display:grid; grid-template-columns:auto 1fr; align-items:baseline; }
  .capitulos button { font:inherit; font-variant-numeric:tabular-nums; color:var(--acento); background:none;
                      border:1px solid var(--borde); border-radius:6px; padding:1px 8px; margin-right:10px; cursor:pointer; }
  .capitulos button:hover { border-color:var(--acento); }
  .capitulos span a { color:inherit; text-decoration:none; }
  .capitulos span a:hover { color:var(--acento); text-decoration:underline; }
  .vecinos { display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-top:32px; padding-top:20px; border-top:1px solid var(--borde); }
  .vecinos a { display:block; text-decoration:none; line-height:1.35; }
  .vecinos a .suave { display:block; font-size:0.85rem; margin-bottom:2px; }
  .vecinos .siguiente { text-align:right; }
  .temas-episodio { margin-top:28px; line-height:1.9; }
  .temas-episodio a { white-space:nowrap; }
  .entradilla { font-size:1.1rem; margin:0 0 12px; }
  .entrada { padding:18px 0; border-top:1px solid var(--borde); }
  .entrada h2 { font-size:1.15rem; line-height:1.35; margin:0 0 6px; }
  .entrada h2 a { color:var(--texto); text-decoration:none; }
  .entrada h2 a:hover { color:var(--acento); text-decoration:underline; }
  .entrada p { margin:0; }
  .temas { list-style:none; padding:0; margin:24px 0; }
  .temas li { padding:10px 0; border-top:1px solid var(--borde); }
  .temas li a { font-weight:600; }
  .temas li .suave { display:block; font-size:0.85rem; }
""" + ESTILO_ESCUCHA + ESTILO_PORTADA + semana.ESTILO + ESTILO_PIE


# Favicon e iconos (assets/favicon/generar.py). Copiados tal cual en docs/sobre.html y docs/legal.html.
ICONOS = """<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" type="image/png" href="/favicon-32.png" sizes="32x32">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#0e0d13">"""


def iconos(cfg):
    """Los iconos de la web de la edición: los de Cátodo en la raíz; los de una adaptación con los
    suyos en config/<código>/ (Cathode, en naranja), en su carpeta: /en/favicon.ico (web_edicion
    los copia)."""
    ruta = ruta_web(cfg)
    if ruta and (RAIZ / "config" / ruta.strip("/") / "favicon.ico").exists():
        return ICONOS.replace('href="/', f'href="{ruta}/')
    return ICONOS


ICONOS_REDES = RAIZ / "assets" / "redes" / "iconos"


def icono_svg(nombre, tam=20):
    """El icono assets/redes/iconos/<nombre>.svg en línea, del color del texto (currentColor) y sin
    título: quien no ve oye el aria-label del enlace."""
    svg = (ICONOS_REDES / f"{nombre}.svg").read_text(encoding="utf-8").strip()
    svg = re.sub(r"<title>.*?</title>", "", svg)
    return svg.replace('<svg role="img"', f'<svg aria-hidden="true" focusable="false" fill="currentColor" '
                                          f'width="{tam}" height="{tam}"', 1)


# Los degradados de los iconos a color de Apple Podcasts e Instagram, que llevan al pasar el ratón.
# Van una vez por página, en un SVG que no ocupa sitio (con display:none no se pintarían).
DEGRADADOS = ('<svg class="degradados" aria-hidden="true" focusable="false" width="0" height="0"><defs>'
              '<linearGradient id="g-applepodcasts" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#F452FF"/>'
              '<stop offset="1" stop-color="#832BC1"/></linearGradient>'
              '<radialGradient id="g-instagram" cx="0.3" cy="1.07" r="1.2"><stop offset="0" stop-color="#FFDD55"/>'
              '<stop offset=".1" stop-color="#FFDD55"/><stop offset=".5" stop-color="#FF543E"/>'
              '<stop offset="1" stop-color="#C837AB"/></radialGradient></defs></svg>')


def boton_marca(nombre, url, icono, color, etiqueta):
    """Un botón de «Escúchalo en» o «Síguelo en»: icono y nombre, en reposo todos iguales y, al pasar
    el ratón o con el foco, en el color de su marca. Los sitios de fuera se abren en otra pestaña."""
    fuera = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
    return (f'<li><a class="marca m-{html.escape(icono)}" style="--marca:{html.escape(color or "#22d3ee")}" '
            f'href="{html.escape(url)}"{fuera} aria-label="{html.escape(etiqueta)}">'
            f'{icono_svg(icono, 20)}<span>{html.escape(nombre)}</span></a></li>')


def escucha_y_sigue(cfg, ep=None):
    """«Escúchalo en» y «Síguelo en»: el mismo bloque en la portada, el archivo, cada episodio y cada
    resumen de la semana. Los sitios de config/podcast.yaml (escuchar y redes) que ya tienen enlace;
    en «Síguelo en» no se repite una red que ya está en «Escúchalo en» (YouTube).

    Con un episodio, Apple y Spotify llevan a ese episodio si ya sabemos su enlace (url_apple, url_spotify)."""
    escuchar = []
    for p in cfg.get("escuchar") or []:
        url = p.get("url")
        if not url:  # un directorio aún sin dar de alta: hueco preparado, sin enlace
            continue
        if ep and p["nombre"] == "Apple Podcasts" and ep.get("url_apple"):
            url = ep["url_apple"]
        if ep and p["nombre"] == "Spotify" and ep.get("url_spotify"):
            url = ep["url_spotify"]
        escuchar.append(boton_marca(p["nombre"], url, p["icono"], p.get("color"),
                                    p.get("texto") or tx(cfg, "escuchalo_en_marca").format(nombre=p["nombre"])))
    ya = {p["nombre"] for p in cfg.get("escuchar") or [] if p.get("url")}
    seguir = [boton_marca(r["nombre"], r["url"], r["icono"], r.get("color"), f"{cfg.get('titulo', 'Cátodo')} en {r['nombre']}")
              for r in cfg.get("redes") or [] if r.get("url") and r["nombre"] not in ya]
    partes = []
    for clave, titulo, botones in (("escucha", tx(cfg, "escuchalo_en"), escuchar), ("sigue", tx(cfg, "siguelo_en"), seguir)):
        if botones:
            partes.append(f'<nav class="donde" aria-labelledby="donde-{clave}"><h2 class="seccion" id="donde-{clave}">'
                          f'{titulo}</h2><ul class="botones">{"".join(botones)}</ul></nav>')
    if not partes:
        return ""
    return f'<div class="escucha-y-sigue">{DEGRADADOS}\n  ' + "\n  ".join(partes) + "\n  </div>"


def iconos_redes(cfg):
    """Los perfiles de config/podcast.yaml (redes) en el pie, cada uno con su icono en el color del texto."""
    enlaces = []
    for r in cfg.get("redes") or []:
        svg = icono_svg(r["icono"], 20)
        enlaces.append(f'<a href="{html.escape(r["url"])}" target="_blank" rel="noopener" title="Cátodo en {html.escape(r["nombre"])}" '
                       f'aria-label="Cátodo en {html.escape(r["nombre"])}">{svg}</a>')
    return f'<nav class="redes" aria-label="Cátodo en redes">{"".join(enlaces)}</nav>' if enlaces else ""


def pie_otras_ediciones():
    """Al final de los enlaces del pie de Cátodo, la web de cada adaptación en su idioma
    (« · In English»), si ya tiene algún episodio publicado: sin él, su web no existe. La de
    Cathode lleva al revés «En español» (web_edicion.pie). Es el único enlace entre las portadas
    de las dos webs (decidido por Ulises el 19 de diciembre de 2026)."""
    enlaces = []
    for codigo in ediciones.adaptaciones():
        cfg = ediciones.Edicion(codigo).podcast
        if cfg.get("enlace_desde_original") and next(EPISODIOS.glob(f"*/{codigo}/publicacion.json"), None):
            idioma = html.escape(cfg.get("idioma", codigo))
            enlaces.append(f' · <a href="{ruta_web(cfg)}/" hreflang="{idioma}" lang="{idioma}">'
                           f'{html.escape(cfg["enlace_desde_original"])}</a>')
    return "".join(enlaces)


def pie(cfg):
    """El pie de todas las páginas: enlaces a un lado y redes al otro, en una línea.

    El aviso de IA no va aquí: ya está en la descripción de la portada y en las notas de
    cada episodio. Tampoco Apple, Spotify ni el RSS: están en «Escúchalo en» (escucha_y_sigue).

    Con clave de Web3Forms, «Contacto» abre un formulario y el correo no sale en la web."""
    clave = (cfg.get("contacto") or {}).get("web3forms")
    if clave:
        contacto, dialogo = '<a href="#contacto">Contacto</a>', formulario_contacto(cfg, clave)
    else:
        contacto, dialogo = f'<a href="mailto:{cfg["email"]}">{cfg["email"]}</a>', ""
    return f"""<footer><nav class="enlaces-pie" aria-label="Más sobre Cátodo"><a href="/episodios/">Episodios</a> · <a href="/temas/">Temas</a> · <a href="/sobre.html">De dónde sale Cátodo</a> · <a href="/legal.html">Aviso legal y privacidad</a> · {contacto}{pie_otras_ediciones()}</nav>
  {iconos_redes(cfg)}{dialogo}</footer>"""


# Abre el formulario desde cualquier enlace a #contacto (también al entrar en catodo.es/#contacto)
# y lo envía a Web3Forms sin salir de la página.
SCRIPT_CONTACTO = """<script>
  (() => {
    const d = document.getElementById('contacto'), f = d.querySelector('form'), estado = d.querySelector('.estado');
    const boton = f.querySelector('.enviar'), mensaje = f.elements.message;
    const abrir = e => { if (e) e.preventDefault(); estado.textContent = ''; d.showModal(); };
    document.querySelectorAll('a[href="#contacto"]').forEach(a => a.addEventListener('click', abrir));
    if (location.hash === '#contacto') abrir();
    d.addEventListener('close', () => { if (location.hash === '#contacto') history.replaceState(null, '', location.pathname + location.search); });
    d.addEventListener('click', e => { if (e.target === d) d.close(); });  // fuera del cuadro
    d.querySelector('.cerrar').addEventListener('click', () => d.close());
    const pista = () => { mensaje.placeholder = f.querySelector('[name=asunto]:checked').dataset.pista; };
    f.querySelectorAll('[name=asunto]').forEach(r => r.addEventListener('change', pista));
    pista();
    f.addEventListener('submit', async e => {
      e.preventDefault();
      const datos = Object.fromEntries(new FormData(f));
      datos.subject = '{asunto} · ' + datos.asunto;
      datos.pagina = location.origin + location.pathname;
      boton.disabled = true; estado.className = 'estado'; estado.textContent = '{enviando}';
      try {
        const r = await fetch(f.action, { method: 'POST', body: JSON.stringify(datos),
                                          headers: { 'Content-Type': 'application/json', Accept: 'application/json' } });
        if (!(await r.json()).success) throw new Error();
        f.reset(); pista();
        estado.textContent = '{enviado}';
      } catch {
        estado.className = 'estado error';
        estado.textContent = '{error}';
      } finally { boton.disabled = false; }
    });
  })();
  </script>"""


def script_contacto(textos):
    """SCRIPT_CONTACTO con los textos del formulario (los de la edición): rellena sus {huecos} sin
    tocar las llaves del JavaScript."""
    script = SCRIPT_CONTACTO
    for clave in ("asunto", "enviando", "enviado", "error"):
        script = script.replace("{" + clave + "}", textos[clave].replace("'", "\\'"))
    return script


def formulario_contacto(cfg, clave):
    """El diálogo de contacto: asunto, mensaje, nombre y correo para responder.

    Contra el spam: Web3Forms filtra en su lado y descarta lo que marque la casilla trampa
    (botcheck), que una persona no ve."""
    f = {**TEXTOS["formulario"], **tx(cfg, "formulario")}
    asuntos = "\n      ".join(
        f'<label class="asunto"><input type="radio" name="asunto" value="{html.escape(a["texto"])}" '
        f'data-pista="{html.escape(a.get("pista", ""))}"{" checked" if i == 0 else ""}><span>{html.escape(a["texto"])}</span></label>'
        for i, a in enumerate(cfg["contacto"]["asuntos"]))
    return f"""
  <dialog id="contacto" class="contacto" aria-labelledby="contacto-titulo">
    <form action="https://api.web3forms.com/submit" method="post">
    <input type="hidden" name="access_key" value="{html.escape(clave)}">
    <input type="hidden" name="from_name" value="{html.escape(f['de'].format(titulo=cfg['titulo']))}">
    <h2 id="contacto-titulo">{html.escape(f['titulo'].format(titulo=cfg['titulo']))}</h2>
    <button type="button" class="cerrar" aria-label="{f['cerrar']}">×</button>
    <fieldset>
      <legend>{f['sobre_que']}</legend>
      {asuntos}
    </fieldset>
    <label class="campo">{f['mensaje']}<textarea name="message" required maxlength="4000" rows="5"></textarea></label>
    <div class="fila">
      <label class="campo">{f['nombre']}<input type="text" name="name" maxlength="100" autocomplete="name"></label>
      <label class="campo">{f['correo']}<input type="email" name="email" required maxlength="200" autocomplete="email"></label>
    </div>
    <label class="trampa" aria-hidden="true">{f['trampa']}<input type="checkbox" name="botcheck" tabindex="-1" autocomplete="off"></label>
    <p class="aviso">{f['aviso']}</p>
    <div class="acciones"><button type="submit" class="enviar">{f['enviar']}</button><p class="estado" role="status"></p></div>
    </form>
  </dialog>
  {script_contacto(f)}"""


def analitica(cfg):
    """El fragmento de Cloudflare Web Analytics (sin cookies), si hay token en config/podcast.yaml."""
    token = cfg.get("analitica_cloudflare")
    if not token:
        return ""
    return ("<!-- Cloudflare Web Analytics --><script defer src='https://static.cloudflareinsights.com/beacon.min.js' "
            f"data-cf-beacon='{{\"token\": \"{html.escape(token)}\"}}'></script><!-- End Cloudflare Web Analytics -->")


def actualizar_pie(fichero, cfg):
    """docs/sobre.html y docs/legal.html están escritas a mano: se les pone el mismo pie."""
    if not fichero.exists():
        return
    texto = fichero.read_text(encoding="utf-8")
    nuevo = re.sub(r"<footer>.*?</footer>", lambda _: pie(cfg), texto, count=1, flags=re.S)
    if "<footer>" not in nuevo:
        nuevo = nuevo.replace("\n</main>", f"\n\n  {pie(cfg)}\n</main>", 1)
    # Los estilos del pie, los mismos que en las páginas generadas y siempre al final del <style>.
    if "  footer {" in nuevo:
        nuevo = re.sub(r"  footer \{.*?(?=</style>)", lambda _: ESTILO_PIE, nuevo, count=1, flags=re.S)
    else:
        nuevo = nuevo.replace("</style>", ESTILO_PIE + "</style>", 1)
    # La analítica, como en las generadas: se quita la que hubiera y se pone la de ahora.
    nuevo = re.sub(r"<!-- Cloudflare Web Analytics -->.*?<!-- End Cloudflare Web Analytics -->\n?", "", nuevo, flags=re.S)
    if analitica(cfg):
        nuevo = nuevo.replace("</body>", f"{analitica(cfg)}\n</body>", 1)
    if nuevo != texto:
        fichero.write_text(nuevo, encoding="utf-8")


def json_ld(datos):
    """<script type="application/ld+json"> con los datos estructurados de schema.org."""
    texto = json.dumps({"@context": "https://schema.org", **datos}, ensure_ascii=False, indent=1)
    texto = texto.replace("</", "<\\/")  # que ningún texto cierre el <script>
    return f'<script type="application/ld+json">\n{texto}\n</script>\n'


def enlaces_externos(cfg):
    """Dónde más está Cátodo (directorios y redes): el sameAs de los datos estructurados."""
    return [e["url"] for e in (cfg.get("escuchar") or []) + (cfg.get("redes") or [])
            if (e.get("url") or "").startswith("http")]


def serie_ld(cfg):
    web = cfg["web"].rstrip("/")
    return {"@type": "PodcastSeries", "name": cfg["titulo"], "url": f"{web}/"}


def alternos_html(alternos):
    """<link rel="alternate" hreflang> a la misma página en los otros idiomas, y a ella misma."""
    return "".join(f'<link rel="alternate" hreflang="{html.escape(idioma)}" href="{html.escape(url)}">\n'
                   for idioma, url in alternos)


def estilo_edicion(cfg):
    """El color de una adaptación (`neon` de su podcast.yaml, el de su portada) en vez del cian de
    Cátodo: el logo de neón, los enlaces y botones (--acento) y el brillo de las portadas. Cátodo no
    lo lleva, y su web no cambia."""
    neon = (cfg or {}).get("neon")
    if not neon:
        return ""
    color, nucleo = neon["color"], neon["nucleo"]
    rgb = ",".join(str(int(color[i:i + 2], 16)) for i in (1, 3, 5))
    return f"""
  :root {{ --acento:{color}; }}
  .neon {{ color:{nucleo}; text-shadow:0 0 4px {color},0 0 12px {color},0 0 30px rgba({rgb},.6),0 0 70px rgba({rgb},.35); }}
  .destacado .portada-ep img, .cabecera .portada-ep img {{ box-shadow:0 0 32px rgba({rgb},.18); }}
"""


def plantilla(titulo, descripcion, cuerpo, cfg, raiz="", imagen=None, url=None, tipo="website",
              publicado=None, datos=None, alternos=(), pie_html=None):
    """La página entera. alternos: [(idioma, url)] de la misma página en cada idioma, ella incluida
    (hreflang). pie_html: el pie de una edición que no es la española (web_edicion.pie)."""
    web = cfg["web"].rstrip("/")
    idioma = cfg.get("idioma", "es")[:2]
    articulo = (f'<meta property="article:published_time" content="{html.escape(publicado)}">\n'
                if publicado else "")
    return f"""<!doctype html>
<html lang="{idioma}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(titulo)}</title>
<meta name="description" content="{html.escape(descripcion)}">
<meta property="og:type" content="{tipo}">
<meta property="og:site_name" content="{html.escape(cfg['titulo'])}">
<meta property="og:title" content="{html.escape(titulo)}">
<meta property="og:description" content="{html.escape(descripcion)}">
<meta property="og:image" content="{html.escape(imagen or cfg['imagen'])}">
<meta property="og:url" content="{html.escape(url or web + '/')}">
{articulo}<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{html.escape(url or web + '/')}">
{alternos_html(alternos)}<link rel="alternate" type="application/rss+xml" title="{html.escape(cfg['titulo'])}" href="{ruta_web(cfg)}/feed.xml">
{iconos(cfg)}
{json_ld(datos) if datos else ""}<style>{ESTILO}{estilo_edicion(cfg)}</style>
</head>
<body>
<main>
{cuerpo}
  {pie_html or pie(cfg)}
</main>
{analitica(cfg)}
</body>
</html>
"""


EN_PORTADA = 10       # episodios en la portada: el último destacado y los anteriores; el resto, en /episodios/
NOTICIAS_DESTACADO = 4  # titulares del último episodio bajo su reproductor
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES_LARGOS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                "octubre", "noviembre", "diciembre"]

# Iconos de trazo para los botones a todos los episodios y a los temas (del color del texto).
_TRAZO = ('<svg aria-hidden="true" focusable="false" width="20" height="20" viewBox="0 0 24 24" fill="none" '
          'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{}</svg>')
ICONO_ARCHIVO = _TRAZO.format('<rect x="3" y="5" width="18" height="16" rx="2.5"/><path d="M3 10h18M8 3v4M16 3v4M7.5 14h3M7.5 17.5h6"/>')
ICONO_TEMAS = _TRAZO.format('<path d="M3 11.5V4.2A1.2 1.2 0 0 1 4.2 3h7.3l9.2 9.2a1.2 1.2 0 0 1 0 1.7l-6.8 6.8a1.2 1.2 0 0 1-1.7 0z"/>'
                            '<circle cx="7.8" cy="7.8" r="1.4"/>')


def fila_episodio(ep, debajo, cfg=None):
    """Una fila de la lista de episodios: el día en grande y `debajo` (el mes en la portada, el día de
    la semana en el archivo), el titular y «Ep. N · M min»."""
    d = datetime.fromisoformat(ep["fecha"])
    meta = " · ".join(x for x in (f"Ep.\u00a0{ep['numero']}" if ep.get("numero") else "",
                                  f"{int(ep['duracion_s'] // 60)}\u00a0{tx(cfg, 'min')}" if ep.get("duracion_s") else "") if x)
    return (f'      <li><time class="fecha" datetime="{ep["fecha"]}"><b>{d.day}</b><small>{debajo}</small></time>'
            f'<a href="{url_episodio(ep, cfg)}">{html.escape(ep["titulo"])}</a>'
            f'<span class="meta">{meta}</span></li>')


def destacado(ep, cfg=None):
    """El último episodio en la portada: portada, título, reproductor y sus primeros titulares (de los
    capítulos), con el enlace a las notas. El reproductor se ve sin bajar, en el móvil también."""
    pagina = url_episodio(ep, cfg)
    imagen = ep.get("url_portada_web") or ep.get("url_portada")
    bloques = {**ediciones.BLOQUES_ES, **((cfg or {}).get("bloques") or {})}
    portada = (f'<a class="portada-ep" href="{pagina}" tabindex="-1" aria-hidden="true"><img src="{html.escape(imagen)}" '
               f'alt="" width="148" height="148"></a>\n      ' if imagen else "")
    noticias = [c for c in ep.get("capitulos") or [] if c["title"] not in (bloques["apertura"], bloques["cierre"])]
    lista = "\n".join(f'        <li><span class="t">{marca(c["startTime"])}</span><span>{html.escape(c["title"])}</span></li>'
                      for c in noticias[:NOTICIAS_DESTACADO])
    lista = (f'      <ul class="noticias" aria-label="{tx(cfg, "noticias_del_episodio")}">\n{lista}\n      </ul>\n'
             if lista else "")
    resto = len(noticias) - NOTICIAS_DESTACADO
    notas = tx(cfg, "y_mas").format(n=resto) if resto > 0 else tx(cfg, "notas_capitulos")
    return f"""  <section aria-labelledby="ultimo">
    <h2 class="seccion" id="ultimo">{tx(cfg, "ultimo_episodio")}</h2>
    <article class="destacado{'' if imagen else ' sin-portada'}">
      {portada}<div><div class="dato">{dato_episodio(ep, cfg)}</div>
      <h3><a href="{pagina}">{html.escape(ep['titulo'])}</a></h3></div>
      <audio controls preload="none" src="{html.escape(ep['url_audio'])}" aria-label="{html.escape(tx(cfg, 'escuchar_episodio').format(titulo=ep['titulo']))}"></audio>
{lista}      <a class="notas" href="{pagina}">{notas}&nbsp;→</a>
    </article>
  </section>"""


def mas_episodios(episodios, temas):
    """Los dos botones bajo los episodios anteriores: el archivo entero y los temas."""
    botones = [f'<li><a class="marca" style="--marca:#22d3ee" href="/episodios/">{ICONO_ARCHIVO}<span>Todos los episodios</span>'
               f'<small>({len(episodios)})</small></a></li>']
    if temas:
        botones.append(f'<li><a class="marca" style="--marca:#22d3ee" href="/temas/">{ICONO_TEMAS}<span>Por temas</span>'
                       f'<small>({len(temas)})</small></a></li>')
    return f'    <nav aria-label="Más episodios"><ul class="mas-episodios">{"".join(botones)}</ul></nav>'


def generar_portada(episodios, cfg, resumenes=(), temas=(), alternos=()):
    """La portada: qué es Cátodo en una frase, el último episodio con su reproductor, dónde escucharlo
    y seguirlo, el resumen de la semana y los anteriores hasta EN_PORTADA. Mide lo mismo con 16
    episodios que con 500: los demás están en /episodios/ (generar_archivo)."""
    if episodios:
        anteriores = "\n".join(fila_episodio(ep, MESES[int(ep["fecha"][5:7]) - 1]) for ep in episodios[1:EN_PORTADA])
        anteriores = (f"""  <section aria-labelledby="anteriores">
    <h2 class="seccion" id="anteriores">Episodios anteriores</h2>
    <ol class="lista">
{anteriores}
    </ol>
{mas_episodios(episodios, temas)}
  </section>""" if anteriores else "")
        episodios_html = f"{destacado(episodios[0])}\n  {escucha_y_sigue(cfg)}\n{semana.bloque_portada(resumenes)}{anteriores}"
    else:
        episodios_html = f"  <p>Muy pronto, el primer episodio.</p>\n  {escucha_y_sigue(cfg)}\n{semana.bloque_portada(resumenes)}"
    cuerpo = f"""  <h1 class="neon">Cátodo.</h1>
  <p class="intro suave">{html.escape(cfg.get('descripcion_corta') or cfg['descripcion'])} <a href="/sobre.html">Cómo se hace&nbsp;→</a></p>
{episodios_html}"""
    web = cfg["web"].rstrip("/")
    datos = {**serie_ld(cfg), "description": cfg["descripcion"], "image": cfg["imagen"],
             "inLanguage": "es", "webFeed": f"{web}/feed.xml",
             "author": {"@type": "Organization", "name": cfg["autor"], "url": f"{web}/"},
             "sameAs": enlaces_externos(cfg)}
    return plantilla(cfg.get("titulo_web") or cfg["titulo"], cfg.get("descripcion_corta") or cfg["descripcion"],
                     cuerpo, cfg, datos=datos, alternos=alternos)


def generar_archivo(episodios, cfg):
    """docs/episodios/index.html: todos los episodios, por meses, del más reciente al primero. Sin
    imágenes ni reproductores, para que aguante cientos; arriba, un índice con una fila por año."""
    web = cfg["web"].rstrip("/")
    meses = {}
    for ep in episodios:
        meses.setdefault(ep["fecha"][:7], []).append(ep)
    anios = {}
    for clave in meses:
        anios.setdefault(clave[:4], []).append(clave)
    indice = "\n".join(
        f'    <li><span class="anio">{a}</span>'
        + "".join(f'<a href="#{c}" aria-label="{MESES_LARGOS[int(c[5:]) - 1]} de {a}">{MESES[int(c[5:]) - 1]}</a>'
                  for c in sorted(claves))
        + "</li>" for a, claves in anios.items())
    secciones = []
    for clave, eps in meses.items():
        filas = "\n".join(fila_episodio(ep, DIAS[datetime.fromisoformat(ep["fecha"]).weekday()]) for ep in eps)
        secciones.append(f"""  <section class="mes" aria-labelledby="{clave}">
    <h2 id="{clave}">{MESES_LARGOS[int(clave[5:]) - 1].capitalize()} de {clave[:4]} <span class="suave">{_cuantas(len(eps), 'episodio', 'episodios')}</span></h2>
    <ol class="lista">
{filas}
    </ol>
  </section>""")
    if episodios:
        primero = datetime.fromisoformat(episodios[-1]["fecha"])
        entradilla = (f"{_cuantas(len(episodios), 'episodio', 'episodios').capitalize()} de Cátodo, del más reciente al primero: "
                      f"uno cada mañana, de lunes a viernes, desde el {primero.day} de {MESES_LARGOS[primero.month - 1]} "
                      f"de {primero.year}. Cada uno con sus notas, capítulos y fuentes.")
    else:
        entradilla = "Muy pronto, el primer episodio."
    cuerpo = f"""  <a class="logo neon" href="/" aria-label="Cátodo, a la portada">Cátodo.</a>
  <header class="cabecera">
    <h1>Todos los episodios</h1>
  </header>
  <p class="entradilla suave">{entradilla}</p>
  {escucha_y_sigue(cfg)}
  <nav aria-label="Ir a un mes"><ul class="meses">
{indice}
  </ul></nav>
{chr(10).join(secciones)}"""
    descripcion = recortar("Todos los episodios de Cátodo, el podcast diario de noticias de tecnología en español, "
                           "por meses: cada uno con sus notas, capítulos y fuentes.")
    datos = {"@type": "CollectionPage", "name": "Todos los episodios de Cátodo", "url": f"{web}/episodios/",
             "description": descripcion, "inLanguage": "es", "isPartOf": serie_ld(cfg),
             "mainEntity": {"@type": "ItemList", "itemListOrder": "https://schema.org/ItemListOrderDescending",
                            "numberOfItems": len(episodios),
                            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": ep["titulo"],
                                                 "url": f"{web}/episodios/{ep['fecha']}.html"}
                                                for i, ep in enumerate(episodios)]}}
    return plantilla("Todos los episodios · Cátodo", descripcion, cuerpo, cfg, url=f"{web}/episodios/", datos=datos)


def navegacion_episodios(anterior, siguiente, cfg=None):
    """Enlaces al episodio anterior (más antiguo) y al siguiente (más reciente), si los hay."""
    if not anterior and not siguiente:
        return ""
    def enlace(ep, rel, flecha_antes, flecha_despues, texto):
        return (f'<a class="{rel}" rel="{"prev" if rel == "anterior" else "next"}" href="{url_episodio(ep, cfg)}">'
                f'<span class="suave">{flecha_antes}{texto}{flecha_despues}</span>{html.escape(ep["titulo"])}</a>')
    partes = [enlace(anterior, "anterior", "← ", "", tx(cfg, "anterior")) if anterior else "<span></span>",
              enlace(siguiente, "siguiente", "", " →", tx(cfg, "siguiente")) if siguiente else "<span></span>"]
    return f'<nav class="vecinos" aria-label="{tx(cfg, "otros_episodios")}">{"".join(partes)}</nav>'


def otro_idioma(ep):
    """Debajo del guion, el mismo episodio en el otro idioma con su título en ese idioma («In English:
    Brussels fines TikTok…»), si lo hay. Abajo y no arriba: arriba distrae del episodio (decidido por
    Ulises el 19 de diciembre de 2026)."""
    return "".join(f'<p class="otro-idioma suave" lang="{html.escape(i)}">{html.escape(etiqueta)}: '
                   f'<a href="{html.escape(url)}" hreflang="{html.escape(i)}">{html.escape(titulo)}</a></p>\n  '
                   for i, url, etiqueta, titulo in ep.get("otros_idiomas") or [])


def generar_pagina_episodio(ep, cfg, anterior=None, siguiente=None, temas=(), pie_html=None):
    """La página de un episodio. ep["otros_idiomas"]: [(idioma, url, etiqueta, título)] de la misma
    página en las otras ediciones, para los hreflang y el enlace visible (generar_todo)."""
    transcripcion = md_a_html(ep["guion_md"], nivel_titulos=3)
    cuerpo = f"""  <p><a href="{ruta_web(cfg)}/">← {html.escape(cfg['titulo'])}</a></p>
  {cabecera_episodio(ep, cfg)}
  <audio id="audio" controls preload="metadata" src="{html.escape(ep['url_audio'])}"></audio>
  {escucha_y_sigue(cfg, ep)}
  {capitulos_html(ep, cfg)}{descripcion_episodio(ep, cfg, capitulos=False, anclas=True)}
  <details id="guion"><summary>{tx(cfg, "leer_guion")}</summary>
  {transcripcion}
  </details>
  {otro_idioma(ep)}{enlaces_temas(temas)}
  {navegacion_episodios(anterior, siguiente, cfg)}"""
    url = f"{cfg['web'].rstrip('/')}/{cfg.get('carpeta_web', 'episodios')}/{ep['fecha']}.html"
    alternos = ([(cfg.get("idioma", "es")[:2], url)] + [(i, u) for i, u, _, _ in ep["otros_idiomas"]]
                if ep.get("otros_idiomas") else ())
    return plantilla(f"{ep['titulo']} · {cfg['titulo']}", resumen_episodio(ep), cuerpo, cfg, imagen=ep.get("url_portada"),
                     url=url, tipo="article", publicado=ep.get("publicado_en"), datos=episodio_ld(ep, cfg, url),
                     alternos=alternos, pie_html=pie_html)


def episodio_ld(ep, cfg, url):
    """PodcastEpisode de schema.org: el episodio, su audio y la serie a la que pertenece."""
    datos = {"@type": "PodcastEpisode", "name": ep["titulo"], "url": url,
             "datePublished": ep.get("publicado_en") or ep["fecha"],
             "description": resumen_episodio(ep, limite=500), "inLanguage": cfg.get("idioma", "es")[:2],
             "partOfSeries": serie_ld(cfg),
             "associatedMedia": {"@type": "AudioObject", "contentUrl": ep["url_audio"],
                                 "encodingFormat": "audio/mpeg"}}
    if ep.get("numero"):
        datos["episodeNumber"] = ep["numero"]
    if ep.get("duracion_s"):
        datos["duration"] = datos["associatedMedia"]["duration"] = duracion_iso(ep["duracion_s"])
    if ep.get("url_portada"):
        datos["image"] = ep["url_portada"]
    return datos


def capitulos_html(ep, cfg=None):
    """Los capítulos en la web: cada marca salta a ese punto del audio."""
    if not ep.get("capitulos"):
        return ""
    bloques = {**ediciones.BLOQUES_ES, **((cfg or {}).get("bloques") or {})}
    noticias = len([t for t, _ in noticias_de_notas(ep.get("notas_md", "")) if not es_correccion(t)])
    filas, n = [], 0
    for c in ep["capitulos"]:
        titulo = html.escape(c["title"])
        # Los capítulos de noticias van en el mismo orden que las noticias de las notas.
        if c["title"] not in (bloques["apertura"], bloques["cierre"]) and n < noticias:
            n += 1
            titulo = f'<a href="#noticia-{n}">{titulo}</a>'
        filas.append(f'    <li><button type="button" data-t="{c["startTime"]}">{marca(c["startTime"])}</button>'
                     f'<span>{titulo}</span></li>')
    filas = "\n".join(filas)
    return f"""<ol class="capitulos" aria-label="{tx(cfg, 'capitulos')}">
{filas}
  </ol>
  <script>
  document.querySelectorAll('.capitulos [data-t]').forEach(b => b.addEventListener('click', () => {{
    const a = document.getElementById('audio'); a.currentTime = parseFloat(b.dataset.t); a.play();
  }}));
  </script>
  """


MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"]


def fecha_corta(iso, cfg=None):
    """26 nov 2026."""
    d = datetime.fromisoformat(iso)
    return f"{d.day} {tx(cfg, 'meses')[d.month - 1]} {d.year}"


def dato_episodio(ep, cfg=None):
    """Episodio 3 · 26 nov 2026 · 11 min (en mayúsculas por CSS), encima del título."""
    partes = (f"{tx(cfg, 'episodio')} {ep['numero']}" if ep.get("numero") else "", fecha_corta(ep["fecha"], cfg),
              f"{int(ep['duracion_s'] // 60)} {tx(cfg, 'min')}")
    return " · ".join(x.replace(" ", "\u00a0") for x in partes if x)  # solo se corta entre los puntos


def cabecera_episodio(ep, cfg=None):
    """Ficha del episodio: la portada en pequeño y, a su lado, número, fecha, duración y título.

    La portada (el guion en emojis) abre en grande al pulsarla. Sin explicación a propósito:
    que sea un huevo de pascua para quien se fije."""
    texto = f'<div><div class="dato">{dato_episodio(ep, cfg)}</div>\n    <h1>{html.escape(ep["titulo"])}</h1></div>'
    if not ep.get("url_portada"):
        return f'<header class="cabecera">\n    {texto}\n  </header>'
    mini = ep.get("url_portada_web") or ep["url_portada"]
    return (f'<header class="cabecera con-portada">\n'
            f'    <a class="portada-ep" href="{html.escape(ep["url_portada"])}"><img src="{html.escape(mini)}" '
            f'width="168" height="168" alt="{tx(cfg, "portada_episodio")}"></a>\n'
            f'    {texto}\n  </header>')


# ---------------------------------------------------------------- temas

# Palabras que no sirven para casar una noticia de la memoria con la de las notas.
_VACIAS = {"para", "como", "pero", "tras", "sobre", "entre", "desde", "hasta", "este", "esta", "estos",
           "estas", "otra", "otro", "antes", "contra", "segun", "porque", "cuando", "donde", "mas",
           "todo", "todos", "hace", "tiene", "dice", "quiere", "tambien", "llega", "nuevo", "nueva"}


def _palabras(texto):
    return {w for w in re.findall(r"\w+", memoria._normal(texto)) if len(w) >= 4 and w not in _VACIAS}


def casar_noticias(contadas, noticias):
    """Para cada noticia de la memoria (contadas), el índice de su noticia en las notas, o None.

    Los titulares de la memoria no son los de las notas (se reescriben), pero el orden es el mismo
    y las notas pueden traer de más el dato curioso. Se casa cada una con la noticia de las notas
    que más palabras comparte (titular y temas frente a titular y resumen), solo si gana con
    claridad (al menos dos palabras y más que ninguna otra) y sin romper el orden. Si no, None:
    mejor enlazar al episodio que a la noticia equivocada."""
    claves = [_palabras(f"{t} {r}") for t, r in noticias]
    indices, ultimo = [], -1
    for c in contadas:
        mias = _palabras(" ".join([c.get("titulo", "")] + list(c.get("temas") or [])))
        puntos = sorted(((len(mias & k), j) for j, k in enumerate(claves)), reverse=True)
        if not puntos:
            indices.append(None)
            continue
        mejor, j = puntos[0]
        segundo = puntos[1][0] if len(puntos) > 1 else 0
        if mejor >= 2 and mejor > segundo and j > ultimo:
            indices.append(j)
            ultimo = j
        else:
            indices.append(None)
    return indices


def slug(texto):
    """criptografía poscuántica → criptografia-poscuantica."""
    return re.sub(r"[^a-z0-9]+", "-", memoria._normal(texto)).strip("-")


def cargar_temas():
    """config/temas.yaml, o lo mínimo si no existe."""
    ruta = RAIZ / "config" / "temas.yaml"
    return cargar_yaml("temas.yaml") if ruta.exists() else {}


def noticias_por_tema(episodios, cfg_temas):
    """{slug: {"nombre", "noticias": [...]}} de todos los temas, con o sin página.

    Cada noticia: fecha, número de episodio, titular, resumen, url (con su ancla si se ha podido
    casar con las notas) y orden dentro del episodio. Titular y resumen son los de las notas (lo
    que se publica); si no se casa, los de la memoria."""
    fijos, alias, entradillas = {}, {}, {}
    for clave, t in (cfg_temas.get("temas") or {}).items():
        t = t or {}
        fijos[clave] = t.get("nombre") or clave
        if t.get("entradilla"):
            entradillas[clave] = " ".join(t["entradilla"].split())
        for nombre in [t.get("nombre") or clave] + list(t.get("alias") or []):
            alias[memoria._normal(nombre)] = clave
    excluidos = {memoria._normal(t) for t in cfg_temas.get("excluir") or []}

    temas, grafias = {}, {}
    for ep in episodios:
        m = memoria.leer(ep["fecha"])
        if not m:
            continue
        noticias = [(t, r) for t, r in noticias_de_notas(ep.get("notas_md", ""))
                    if not t.lower().startswith("correcci")]
        contadas = m.get("contadas", [])
        for orden, (c, j) in enumerate(zip(contadas, casar_noticias(contadas, noticias))):
            pagina = f"/episodios/{ep['fecha']}.html"
            if j is not None:
                titular, resumen = noticias[j]
                url = f"{pagina}#noticia-{j + 1}"
            else:
                titular, resumen, url = c["titulo"], recortar(c.get("resumen", ""), 300), pagina
            entrada = {"fecha": ep["fecha"], "numero": ep.get("numero"), "titular": titular,
                       "resumen": resumen, "url": url, "orden": orden}
            vistos = set()
            for nombre in memoria.temas(c):
                normal = memoria._normal(nombre)
                if normal in excluidos:
                    continue
                clave = alias.get(normal) or slug(nombre)
                if not clave or clave in vistos:
                    continue
                vistos.add(clave)
                grafias.setdefault(clave, {}).setdefault(nombre, 0)
                grafias[clave][nombre] += 1
                temas.setdefault(clave, []).append(entrada)
    resultado = {}
    for clave, entradas in temas.items():
        entradas.sort(key=lambda e: (e["fecha"], -e["orden"]), reverse=True)
        nombre = fijos.get(clave) or max(grafias[clave].items(), key=lambda x: (x[1], x[0]))[0]
        resultado[clave] = {"slug": clave, "nombre": nombre, "noticias": entradas,
                            "entradilla": entradillas.get(clave),
                            "episodios": len({e["fecha"] for e in entradas})}
    return resultado


def temas_con_pagina(episodios, cfg_temas):
    """Los temas que salen en al menos minimo_episodios episodios, de más a menos episodios."""
    minimo = cfg_temas.get("minimo_episodios", 3)
    todos = noticias_por_tema(episodios, cfg_temas)
    con = [t for t in todos.values() if t["episodios"] >= minimo]
    return sorted(con, key=lambda t: (-t["episodios"], memoria._normal(t["nombre"])))


def _cuantas(n, singular, plural):
    return f"{n} {singular if n == 1 else plural}"


def en_frase(nombre):
    """El nombre de un tema a mitad de frase: «criptografía poscuántica», pero «Nvidia»,
    «Comisión Europea» o «Dots de ChatGPT» (si alguna palabra tras la primera va en
    mayúscula, es un nombre propio)."""
    palabras = nombre.split()
    if len(palabras) > 1 and all(p == p.lower() for p in palabras[1:]):
        return nombre[0].lower() + nombre[1:]
    return nombre


def descripcion_tema(tema):
    """La meta description: la entradilla, si la hay; si no, una frase con las cifras y lo último."""
    if tema.get("entradilla"):
        # Frases enteras mientras quepan; si se queda corta (o ni la primera cabe), recortada
        # en una palabra.
        texto = ""
        for frase in re.split(r"(?<=[.!?])\s+", tema["entradilla"]):
            if len(f"{texto} {frase}".strip()) > 155:
                break
            texto = f"{texto} {frase}".strip()
        return texto if len(texto) >= 100 else recortar(tema["entradilla"])
    n = len(tema["noticias"])
    return recortar(f"Lo que ha contado Cátodo sobre {en_frase(tema['nombre'])}, de lo más reciente a lo más antiguo: "
                    f"{_cuantas(n, 'noticia', 'noticias')} desde el {fecha_corta(tema['noticias'][-1]['fecha'])}. "
                    f"Lo último: {tema['noticias'][0]['titular']}.")


def generar_pagina_tema(tema, cfg):
    web = cfg["web"].rstrip("/")
    url = f"{web}/temas/{tema['slug']}.html"
    entradas = []
    for e in tema["noticias"]:
        dato = " · ".join(x.replace(" ", " ") for x in
                          (fecha_corta(e["fecha"]), f"Episodio {e['numero']}" if e.get("numero") else "") if x)
        entradas.append(f"""  <article class="entrada">
    <div class="dato"><time datetime="{e['fecha']}">{dato}</time></div>
    <h2><a href="{html.escape(e['url'])}">{_en_linea(e['titular'])}</a></h2>
    <p>{_en_linea(e['resumen'])}</p>
  </article>""")
    n, eps = len(tema["noticias"]), tema["episodios"]
    entradilla = f'<p class="entradilla">{_en_linea(tema["entradilla"])}</p>\n  ' if tema.get("entradilla") else ""
    nota_ia = " La entradilla está escrita con IA (Claude) a partir de esas noticias." if entradilla else ""
    cuerpo = f"""  <p><a href="/">← Cátodo</a> · <a href="/temas/">Temas</a></p>
  <header class="cabecera">
    <div class="dato">Tema</div>
    <h1>{html.escape(tema['nombre'])}</h1>
  </header>
  {entradilla}<p class="suave">Lo que ha contado Cátodo sobre {html.escape(en_frase(tema['nombre']))}, de lo más reciente a lo más antiguo:
  {_cuantas(n, 'noticia', 'noticias')} en {_cuantas(eps, 'episodio', 'episodios')}. Cada titular lleva a la noticia en su episodio, con las fuentes.{nota_ia}</p>
{chr(10).join(entradas)}"""
    datos = {"@type": "CollectionPage", "name": f"{tema['nombre']} en Cátodo", "url": url,
             "description": descripcion_tema(tema), "inLanguage": "es",
             "dateModified": tema["noticias"][0]["fecha"],
             "about": {"@type": "Thing", "name": tema["nombre"]},
             "isPartOf": {"@type": "WebSite", "name": cfg["titulo"], "url": f"{web}/"},
             "mainEntity": {"@type": "ItemList", "itemListOrder": "https://schema.org/ItemListOrderDescending",
                            "numberOfItems": n,
                            "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": web + e["url"],
                                                 "name": e["titular"]}
                                                for i, e in enumerate(tema["noticias"])]}}
    return plantilla(f"{tema['nombre']}: noticias y cronología · Cátodo", descripcion_tema(tema), cuerpo, cfg,
                     url=url, datos=datos)


def generar_indice_temas(temas, cfg):
    web = cfg["web"].rstrip("/")
    filas = "\n".join(
        f'    <li><a href="/temas/{t["slug"]}.html">{html.escape(t["nombre"])}</a> '
        f'<span class="suave">{_cuantas(len(t["noticias"]), "noticia", "noticias")}, '
        f'la última el {fecha_corta(t["noticias"][0]["fecha"]).replace(" ", chr(160))}</span></li>'
        for t in temas)
    cuerpo = f"""  <p><a href="/">← Cátodo</a></p>
  <header class="cabecera">
    <h1>Temas</h1>
  </header>
  <p class="suave">Los asuntos a los que Cátodo vuelve una y otra vez. En cada uno, todo lo que hemos contado, de lo más reciente a lo más antiguo.</p>
  <ul class="temas">
{filas}
  </ul>"""
    descripcion = recortar("Los temas a los que vuelve Cátodo, el podcast diario de noticias de tecnología: "
                           + ", ".join(t["nombre"] for t in temas) + ".")
    datos = {"@type": "CollectionPage", "name": "Temas de Cátodo", "url": f"{web}/temas/",
             "description": descripcion, "inLanguage": "es",
             "isPartOf": {"@type": "WebSite", "name": cfg["titulo"], "url": f"{web}/"},
             "mainEntity": {"@type": "ItemList", "numberOfItems": len(temas),
                            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": t["nombre"],
                                                 "url": f"{web}/temas/{t['slug']}.html"}
                                                for i, t in enumerate(temas)]}}
    return plantilla("Temas · Cátodo", descripcion, cuerpo, cfg, url=f"{web}/temas/", datos=datos)


def temas_de_episodio(temas, fecha):
    """Los temas con página en los que sale un episodio, en el orden del índice."""
    return [t for t in temas if any(e["fecha"] == fecha for e in t["noticias"])]


def enlaces_temas(temas):
    if not temas:
        return ""
    enlaces = " · ".join(f'<a href="/temas/{t["slug"]}.html">{html.escape(t["nombre"])}</a>' for t in temas)
    return f'<nav class="temas-episodio" aria-label="Temas de este episodio"><span class="suave">Temas:</span> {enlaces}</nav>'


def escribir_temas(temas, cfg, destino):
    """docs/temas/: una página por tema y el índice. Se borran las de temas que ya no tienen página."""
    carpeta = destino / "temas"
    carpeta.mkdir(parents=True, exist_ok=True)
    nuevas = {f"{t['slug']}.html" for t in temas} | {"index.html"}
    for vieja in carpeta.glob("*.html"):
        if vieja.name not in nuevas:
            vieja.unlink()
    for t in temas:
        (carpeta / f"{t['slug']}.html").write_text(generar_pagina_tema(t, cfg), encoding="utf-8")
    (carpeta / "index.html").write_text(generar_indice_temas(temas, cfg), encoding="utf-8")


def otras_ediciones(destino, episodios, web):
    """La web de cada adaptación con episodios (web_edicion.generar), y lo que la española necesita de
    ellas: {fecha: [(idioma, url, etiqueta, título)]} para enlazar cada episodio con el suyo, los hreflang de la
    portada [(idioma, url)] y las URL para el sitemap."""
    import web_edicion  # aquí: web_edicion importa feed
    por_fecha, portada, urls = {}, [], []
    titulos = {ep["fecha"]: ep["titulo"] for ep in episodios}
    for codigo in ediciones.adaptaciones():
        edicion = ediciones.Edicion(codigo)
        suyos, suyas = web_edicion.generar(edicion, destino, web, titulos)
        if not suyos:
            continue
        cfg = edicion.podcast
        idioma, base = cfg["idioma"][:2], cfg["web"].rstrip("/")
        portada.append((idioma, f"{base}/"))
        urls += suyas
        for ep in suyos:
            por_fecha.setdefault(ep["fecha"], []).append(
                (idioma, f"{base}/{cfg.get('carpeta_web', 'episodios')}/{ep['fecha']}.html", cfg["enlace_desde_original"],
                 ep["titulo"]))
    return por_fecha, portada, urls


def generar_todo(destino=DOCS):
    cfg = cargar_yaml("podcast.yaml")
    episodios = episodios_publicados()
    web = cfg["web"].rstrip("/")
    por_fecha, portada_otras, urls_otras = otras_ediciones(destino, episodios, web)
    for ep in episodios:
        if ep["fecha"] in por_fecha:
            ep["otros_idiomas"] = por_fecha[ep["fecha"]]
    alternos = [("es", f"{web}/")] + portada_otras if portada_otras else ()
    temas = temas_con_pagina(episodios, cargar_temas())
    resumenes = semana.generar_paginas(destino, cfg)
    (destino / "episodios").mkdir(parents=True, exist_ok=True)
    (destino / "feed.xml").write_text(generar_feed(episodios, cfg), encoding="utf-8")
    (destino / "sitemap.xml").write_text(generar_sitemap(episodios, cfg, resumenes, temas, urls_otras), encoding="utf-8")
    escribir_temas(temas, cfg, destino)
    (destino / "index.html").write_text(generar_portada(episodios, cfg, resumenes, temas, alternos), encoding="utf-8")
    (destino / "episodios" / "index.html").write_text(generar_archivo(episodios, cfg), encoding="utf-8")
    for estatica in ("sobre.html", "legal.html"):
        actualizar_pie(destino / estatica, cfg)
    for i, ep in enumerate(episodios):  # de más reciente a más antiguo
        anterior = episodios[i + 1] if i + 1 < len(episodios) else None
        siguiente = episodios[i - 1] if i > 0 else None
        (destino / "episodios" / f"{ep['fecha']}.html").write_text(
            generar_pagina_episodio(ep, cfg, anterior, siguiente, temas_de_episodio(temas, ep["fecha"])),
            encoding="utf-8")
        if ep.get("capitulos"):  # lo que enlaza <podcast:chapters>
            (destino / "episodios" / f"{ep['fecha']}-capitulos.json").write_text(
                json.dumps({"version": "1.2.0", "chapters": ep["capitulos"]}, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8")
    return episodios


def main():
    episodios = generar_todo()
    sin = [t["slug"] for t in temas_con_pagina(episodios, cargar_temas()) if not t.get("entradilla")]
    if sin:
        print(f"Temas con página y sin entradilla: {', '.join(sin)}. Se redactan con `make entradillas`.")
    print(f"Feed y web regenerados con {len(episodios)} episodios: docs/feed.xml, docs/sitemap.xml, docs/index.html, "
          "docs/episodios/, docs/temas/")


if __name__ == "__main__":
    main()
