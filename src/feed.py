"""Fase 4: genera el feed RSS del podcast y las páginas de la web en docs/.

Uso:
    python src/feed.py

Recorre los episodios publicados (los que tienen episodes/AAAA-MM-DD/publicacion.json,
que escribe publish.py) y regenera:
  - docs/feed.xml: RSS de podcast válido para Apple Podcasts y Spotify;
  - docs/sitemap.xml: las páginas que debe indexar Google (sin legal.html);
  - docs/index.html: portada con la lista de episodios;
  - docs/episodios/AAAA-MM-DD.html: una página por episodio con notas y el guion completo;
  - docs/temas/: una página por tema recurrente (config/temas.yaml) y su índice;
  - docs/semana/AAAA-Www.html: el resumen de cada semana (semanas/AAAA-Www.json, src/semana.py).
"""

import hashlib
import html
import json
import re
from datetime import datetime
from email.utils import format_datetime
from xml.sax.saxutils import escape

import memoria
import semana
from comun import EPISODIOS, RAIZ, cargar_yaml

DOCS = RAIZ / "docs"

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
    return "correcciones" if titulo.lower().startswith("correcci") else f"noticia-{n}"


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


def episodios_publicados():
    episodios = []
    for pub in sorted(EPISODIOS.glob("*/publicacion.json"), reverse=True):
        datos = json.loads(pub.read_text(encoding="utf-8"))
        carpeta = pub.parent
        notas = (carpeta / "notas.md").read_text(encoding="utf-8")
        titulo = re.search(r"(?m)^#\s+(.+)$", notas)
        datos["titulo"] = datos.get("titulo") or (titulo.group(1).strip() if titulo else f"Cátodo · {datos['fecha']}")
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
    titulares = [t for t, _ in noticias_de_notas(ep["notas_md"]) if not t.lower().startswith("correcci")]
    return recortar("; ".join(titulares) or ep["titulo"], limite)


def capitulos_texto(ep):
    """Los capítulos en las notas del feed: Apple los hace pulsables y Spotify los usa si no hay otros."""
    if not ep.get("capitulos"):
        return ""
    lineas = "<br>".join(f"{marca(c['startTime'])} {html.escape(c['title'])}" for c in ep["capitulos"])
    return f"<p><strong>Capítulos</strong><br>{lineas}</p>"


def descripcion_episodio(ep, cfg, capitulos=True, anclas=False):
    cuerpo = ((capitulos_texto(ep) + "\n" if capitulos and ep.get("capitulos") else "")
              + md_a_html(ep["notas_md"], nivel_titulos=3, anclas=anclas))
    if "inteligencia artificial" not in ep["notas_md"].lower():
        cuerpo += f"\n<p>{html.escape(cfg['aviso_ia'])}</p>"
    return cuerpo


# ---------------------------------------------------------------- feed RSS


def capitulos_feed(ep, web):
    """Capítulos en el feed: JSON de Podcasting 2.0 (enlazado) y Podlove Simple Chapters (Spotify)."""
    if not ep.get("capitulos"):
        return ""
    psc = "\n".join(f'        <psc:chapter start="{hms(c["startTime"])}" title="{escape(c["title"], {chr(34): "&quot;"})}"/>'
                    for c in ep["capitulos"])
    return (f'      <podcast:chapters url="{web}/episodios/{ep["fecha"]}-capitulos.json" type="application/json+chapters"/>\n'
            f'      <psc:chapters version="1.2">\n{psc}\n      </psc:chapters>')


def generar_feed(episodios, cfg):
    web = cfg["web"].rstrip("/")
    items = []
    for ep in episodios:
        pagina = f"{web}/episodios/{ep['fecha']}.html"
        items.append(f"""    <item>
      <title>{escape(ep['titulo'])}</title>
      <link>{pagina}</link>
      <guid isPermaLink="false">catodo-{ep['fecha']}</guid>
      <pubDate>{fecha_rfc(ep['publicado_en'])}</pubDate>
      <description><![CDATA[{descripcion_episodio(ep, cfg)}]]></description>
      <enclosure url="{escape(ep['url_audio'])}" length="{ep['bytes']}" type="audio/mpeg"/>
      {f'<itunes:image href="{escape(ep["url_portada"])}"/>' if ep.get("url_portada") else ""}
{capitulos_feed(ep, web)}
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
    <title>{escape(cfg['titulo'])}</title>
    <link>{web}</link>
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
    <image><url>{escape(cfg['imagen'])}</url><title>{escape(cfg['titulo'])}</title><link>{web}</link></image>
    <itunes:category text="{escape(cfg['categoria'])}"><itunes:category text="{escape(cfg['subcategoria'])}"/></itunes:category>
    <itunes:explicit>{'true' if cfg['explicito'] else 'false'}</itunes:explicit>
    <itunes:type>episodic</itunes:type>
{chr(10).join(items)}
  </channel>
</rss>
"""


def generar_sitemap(episodios, cfg, resumenes=(), temas=()):
    """docs/sitemap.xml para Search Console: portada, sobre.html, cada episodio, cada resumen
    de la semana y los temas. legal.html se queda fuera a propósito (además lleva noindex)."""
    web = cfg["web"].rstrip("/")
    urls = [(f"{web}/", episodios[0]["publicado_en"][:10] if episodios else None),
            (f"{web}/sobre.html", None)]
    urls += [(f"{web}/episodios/{ep['fecha']}.html", ep["publicado_en"][:10]) for ep in episodios]
    urls += [(semana.url(cfg, r["semana"]), r.get("escrito")) for r in resumenes]
    if temas:
        urls.append((f"{web}/temas/", max(t["noticias"][0]["fecha"] for t in temas)))
        urls += [(f"{web}/temas/{t['slug']}.html", t["noticias"][0]["fecha"]) for t in temas]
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
  .con-portada .mini { display:block; }
  .con-portada .mini img { width:112px; height:112px; border-radius:12px; display:block; }
  .con-portada audio { grid-column:1 / -1; }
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
    .con-portada { grid-template-columns:96px 1fr; gap:0 14px; }
    .con-portada .mini img { width:96px; height:96px; border-radius:10px; }
    .cabecera h1 { font-size:1.2rem; }
  }

  .insignias { display:flex; flex-wrap:wrap; align-items:center; gap:10px; margin:18px 0 20px; }  /* abajo, lo mismo que hay bajo la raya (.episodio) */
  .insignias a { display:block; line-height:0; }
  .insignias img { height:34px; width:auto; }  /* el mismo tamaño en la portada y en cada episodio */
  .insignias .texto { line-height:1.2; color:var(--acento); text-decoration:none; border:1px solid var(--acento);
                      border-radius:8px; padding:9px 14px; font-size:0.95rem; }
  .episodio-insignias { margin:6px 0 4px; }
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
""" + semana.ESTILO + ESTILO_PIE


# Favicon e iconos (assets/favicon/generar.py). Copiados tal cual en docs/sobre.html y docs/legal.html.
ICONOS = """<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" type="image/png" href="/favicon-32.png" sizes="32x32">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#0e0d13">"""


def con_version(ruta):
    """/insignias/x.svg?v=huella: si cambia el fichero, cambia la URL y nadie ve la vieja en caché."""
    fichero = DOCS / ruta.lstrip("/")
    if not ruta.startswith("/") or not fichero.exists():
        return ruta
    return f"{ruta}?v={hashlib.sha256(fichero.read_bytes()).hexdigest()[:8]}"


def insignias(cfg, ep=None, clase="insignias"):
    """Las insignias oficiales de config/podcast.yaml (escuchar), en el orden que piden (Apple primero).

    Con un episodio, Apple enlaza al episodio si ya sabemos su enlace (url_apple)."""
    enlaces = []
    for p in cfg.get("escuchar") or []:
        url = p.get("url")
        if not url:  # un directorio aún sin dar de alta: hueco preparado, sin enlace
            continue
        if ep and p["nombre"] == "Apple Podcasts" and ep.get("url_apple"):
            url = ep["url_apple"]
        if ep and p["nombre"] == "Spotify" and ep.get("url_spotify"):
            url = ep["url_spotify"]
        texto = p.get("texto") or f"Escúchalo en {p['nombre']}"
        # Los directorios se abren en otra pestaña, para no sacar a nadie de la web; el feed, en la misma.
        fuera = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
        if p.get("insignia"):
            enlaces.append(f'<a href="{html.escape(url)}"{fuera}><img src="{html.escape(con_version(p["insignia"]))}" '
                           f'alt="{html.escape(texto)}"></a>')
        else:
            enlaces.append(f'<a class="texto" href="{html.escape(url)}"{fuera}>{html.escape(texto)}</a>')
    return f'<nav class="{clase}" aria-label="Dónde escucharlo">{"".join(enlaces)}</nav>'


ICONOS_REDES = RAIZ / "assets" / "redes" / "iconos"


def iconos_redes(cfg):
    """Los perfiles de config/podcast.yaml (redes), cada uno con su icono en el color del texto."""
    enlaces = []
    for r in cfg.get("redes") or []:
        svg = (ICONOS_REDES / f"{r['icono']}.svg").read_text(encoding="utf-8").strip()
        svg = re.sub(r"<title>.*?</title>", "", svg)
        svg = svg.replace('<svg role="img"', '<svg aria-hidden="true" focusable="false" fill="currentColor" width="20" height="20"', 1)
        enlaces.append(f'<a href="{html.escape(r["url"])}" target="_blank" rel="noopener" title="Cátodo en {html.escape(r["nombre"])}" '
                       f'aria-label="Cátodo en {html.escape(r["nombre"])}">{svg}</a>')
    return f'<nav class="redes" aria-label="Cátodo en redes">{"".join(enlaces)}</nav>' if enlaces else ""


def pie(cfg):
    """El pie de todas las páginas: enlaces a un lado y redes al otro, en una línea.

    El aviso de IA no va aquí: ya está en la descripción de la portada y en las notas de
    cada episodio. Tampoco Apple, Spotify ni el RSS: están en las insignias de arriba.

    Con clave de Web3Forms, «Contacto» abre un formulario y el correo no sale en la web."""
    clave = (cfg.get("contacto") or {}).get("web3forms")
    if clave:
        contacto, dialogo = '<a href="#contacto">Contacto</a>', formulario_contacto(cfg, clave)
    else:
        contacto, dialogo = f'<a href="mailto:{cfg["email"]}">{cfg["email"]}</a>', ""
    return f"""<footer><nav class="enlaces-pie" aria-label="Más sobre Cátodo"><a href="/sobre.html">De dónde sale Cátodo</a> · <a href="/temas/">Temas</a> · <a href="/legal.html">Aviso legal y privacidad</a> · {contacto}</nav>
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
      datos.subject = 'Cátodo · ' + datos.asunto;
      datos.pagina = location.origin + location.pathname;
      boton.disabled = true; estado.className = 'estado'; estado.textContent = 'Enviando…';
      try {
        const r = await fetch(f.action, { method: 'POST', body: JSON.stringify(datos),
                                          headers: { 'Content-Type': 'application/json', Accept: 'application/json' } });
        if (!(await r.json()).success) throw new Error();
        f.reset(); pista();
        estado.textContent = 'Enviado. Gracias: te contestaremos a tu correo.';
      } catch {
        estado.className = 'estado error';
        estado.textContent = 'No se ha podido enviar. Inténtalo de nuevo en un rato.';
      } finally { boton.disabled = false; }
    });
  })();
  </script>"""


def formulario_contacto(cfg, clave):
    """El diálogo de contacto: asunto, mensaje, nombre y correo para responder.

    Contra el spam: Web3Forms filtra en su lado y descarta lo que marque la casilla trampa
    (botcheck), que una persona no ve."""
    asuntos = "\n      ".join(
        f'<label class="asunto"><input type="radio" name="asunto" value="{html.escape(a["texto"])}" '
        f'data-pista="{html.escape(a.get("pista", ""))}"{" checked" if i == 0 else ""}><span>{html.escape(a["texto"])}</span></label>'
        for i, a in enumerate(cfg["contacto"]["asuntos"]))
    return f"""
  <dialog id="contacto" class="contacto" aria-labelledby="contacto-titulo">
    <form action="https://api.web3forms.com/submit" method="post">
    <input type="hidden" name="access_key" value="{html.escape(clave)}">
    <input type="hidden" name="from_name" value="Web de {html.escape(cfg['titulo'])}">
    <h2 id="contacto-titulo">Escribe a {html.escape(cfg['titulo'])}</h2>
    <button type="button" class="cerrar" aria-label="Cerrar">×</button>
    <fieldset>
      <legend>¿Sobre qué?</legend>
      {asuntos}
    </fieldset>
    <label class="campo">Mensaje<textarea name="message" required maxlength="4000" rows="5"></textarea></label>
    <div class="fila">
      <label class="campo">Nombre (opcional)<input type="text" name="name" maxlength="100" autocomplete="name"></label>
      <label class="campo">Tu correo, para responderte<input type="email" name="email" required maxlength="200" autocomplete="email"></label>
    </div>
    <label class="trampa" aria-hidden="true">No marques esta casilla<input type="checkbox" name="botcheck" tabindex="-1" autocomplete="off"></label>
    <p class="aviso">Usaremos tu correo solo para responderte. Más en <a href="/legal.html#privacidad">privacidad</a>.</p>
    <div class="acciones"><button type="submit" class="enviar">Enviar</button><p class="estado" role="status"></p></div>
    </form>
  </dialog>
  {SCRIPT_CONTACTO}"""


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


def plantilla(titulo, descripcion, cuerpo, cfg, raiz="", imagen=None, url=None, tipo="website",
              publicado=None, datos=None):
    web = cfg["web"].rstrip("/")
    articulo = (f'<meta property="article:published_time" content="{html.escape(publicado)}">\n'
                if publicado else "")
    return f"""<!doctype html>
<html lang="es">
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
<link rel="alternate" type="application/rss+xml" title="{html.escape(cfg['titulo'])}" href="/feed.xml">
{ICONOS}
{json_ld(datos) if datos else ""}<style>{ESTILO}</style>
</head>
<body>
<main>
{cuerpo}
  {pie(cfg)}
</main>
{analitica(cfg)}
</body>
</html>
"""


def generar_portada(episodios, cfg, resumenes=()):
    lista = []
    for ep in episodios:
        pagina = f"/episodios/{ep['fecha']}.html"
        mini = (f'<a class="mini" href="{pagina}"><img src="{html.escape(ep.get("url_portada_web") or ep["url_portada"])}" '
                f'alt="" width="112" height="112"></a>\n    ' if ep.get("url_portada") else "")
        lista.append(f"""  <article class="episodio{' con-portada' if mini else ''}">
    {mini}<div><div class="dato">{dato_episodio(ep)}</div>
    <h2><a href="{pagina}">{html.escape(ep['titulo'])}</a></h2></div>
    <audio controls preload="none" src="{html.escape(ep['url_audio'])}"></audio>
  </article>""")
    cuerpo = f"""  <h1 class="neon">Cátodo.</h1>
  <p class="suave">{html.escape(cfg['subtitulo'])}. {html.escape(cfg['descripcion'])}</p>
  {insignias(cfg)}
{semana.bloque_portada(resumenes)}{chr(10).join(lista) if lista else '  <p>Muy pronto, el primer episodio.</p>'}"""
    web = cfg["web"].rstrip("/")
    datos = {**serie_ld(cfg), "description": cfg["descripcion"], "image": cfg["imagen"],
             "inLanguage": "es", "webFeed": f"{web}/feed.xml",
             "author": {"@type": "Organization", "name": cfg["autor"], "url": f"{web}/"},
             "sameAs": enlaces_externos(cfg)}
    return plantilla(cfg.get("titulo_web") or cfg["titulo"], cfg.get("descripcion_corta") or cfg["descripcion"],
                     cuerpo, cfg, datos=datos)


def navegacion_episodios(anterior, siguiente):
    """Enlaces al episodio anterior (más antiguo) y al siguiente (más reciente), si los hay."""
    if not anterior and not siguiente:
        return ""
    def enlace(ep, rel, flecha_antes, flecha_despues, texto):
        return (f'<a class="{rel}" rel="{"prev" if rel == "anterior" else "next"}" href="/episodios/{ep["fecha"]}.html">'
                f'<span class="suave">{flecha_antes}{texto}{flecha_despues}</span>{html.escape(ep["titulo"])}</a>')
    partes = [enlace(anterior, "anterior", "← ", "", "Anterior") if anterior else "<span></span>",
              enlace(siguiente, "siguiente", "", " →", "Siguiente") if siguiente else "<span></span>"]
    return f'<nav class="vecinos" aria-label="Otros episodios">{"".join(partes)}</nav>'


def generar_pagina_episodio(ep, cfg, anterior=None, siguiente=None, temas=()):
    transcripcion = md_a_html(ep["guion_md"], nivel_titulos=3)
    cuerpo = f"""  <p><a href="/">← Cátodo</a></p>
  {cabecera_episodio(ep)}
  <audio id="audio" controls preload="metadata" src="{html.escape(ep['url_audio'])}"></audio>
  {insignias(cfg, ep, "insignias episodio-insignias")}
  {capitulos_html(ep)}{descripcion_episodio(ep, cfg, capitulos=False, anclas=True)}
  <details id="guion"><summary>Leer el guion completo</summary>
  {transcripcion}
  </details>
  {enlaces_temas(temas)}
  {navegacion_episodios(anterior, siguiente)}"""
    url = f"{cfg['web'].rstrip('/')}/episodios/{ep['fecha']}.html"
    return plantilla(f"{ep['titulo']} · Cátodo", resumen_episodio(ep), cuerpo, cfg, imagen=ep.get("url_portada"),
                     url=url, tipo="article", publicado=ep.get("publicado_en"), datos=episodio_ld(ep, cfg, url))


def episodio_ld(ep, cfg, url):
    """PodcastEpisode de schema.org: el episodio, su audio y la serie a la que pertenece."""
    datos = {"@type": "PodcastEpisode", "name": ep["titulo"], "url": url,
             "datePublished": ep.get("publicado_en") or ep["fecha"],
             "description": resumen_episodio(ep, limite=500), "inLanguage": "es",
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


def capitulos_html(ep):
    """Los capítulos en la web: cada marca salta a ese punto del audio."""
    if not ep.get("capitulos"):
        return ""
    noticias = len([t for t, _ in noticias_de_notas(ep.get("notas_md", "")) if not t.lower().startswith("correcci")])
    filas, n = [], 0
    for c in ep["capitulos"]:
        titulo = html.escape(c["title"])
        # Los capítulos de noticias van en el mismo orden que las noticias de las notas.
        if c["title"] not in ("Apertura", "Cierre") and n < noticias:
            n += 1
            titulo = f'<a href="#noticia-{n}">{titulo}</a>'
        filas.append(f'    <li><button type="button" data-t="{c["startTime"]}">{marca(c["startTime"])}</button>'
                     f'<span>{titulo}</span></li>')
    filas = "\n".join(filas)
    return f"""<ol class="capitulos" aria-label="Capítulos">
{filas}
  </ol>
  <script>
  document.querySelectorAll('.capitulos [data-t]').forEach(b => b.addEventListener('click', () => {{
    const a = document.getElementById('audio'); a.currentTime = parseFloat(b.dataset.t); a.play();
  }}));
  </script>
  """


MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"]


def fecha_corta(iso):
    """26 nov 2026."""
    d = datetime.fromisoformat(iso)
    return f"{d.day} {MESES[d.month - 1]} {d.year}"


def dato_episodio(ep):
    """Episodio 3 · 26 nov 2026 · 11 min (en mayúsculas por CSS), encima del título."""
    partes = (f"Episodio {ep['numero']}" if ep.get("numero") else "", fecha_corta(ep["fecha"]),
              f"{int(ep['duracion_s'] // 60)} min")
    return " · ".join(x.replace(" ", "\u00a0") for x in partes if x)  # solo se corta entre los puntos


def cabecera_episodio(ep):
    """Ficha del episodio: la portada en pequeño y, a su lado, número, fecha, duración y título.

    La portada (el guion en emojis) abre en grande al pulsarla. Sin explicación a propósito:
    que sea un huevo de pascua para quien se fije."""
    texto = f'<div><div class="dato">{dato_episodio(ep)}</div>\n    <h1>{html.escape(ep["titulo"])}</h1></div>'
    if not ep.get("url_portada"):
        return f'<header class="cabecera">\n    {texto}\n  </header>'
    mini = ep.get("url_portada_web") or ep["url_portada"]
    return (f'<header class="cabecera con-portada">\n'
            f'    <a class="portada-ep" href="{html.escape(ep["url_portada"])}"><img src="{html.escape(mini)}" '
            f'width="168" height="168" alt="Portada del episodio"></a>\n'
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


def generar_todo(destino=DOCS):
    cfg = cargar_yaml("podcast.yaml")
    episodios = episodios_publicados()
    temas = temas_con_pagina(episodios, cargar_temas())
    resumenes = semana.generar_paginas(destino, cfg)
    (destino / "episodios").mkdir(parents=True, exist_ok=True)
    (destino / "feed.xml").write_text(generar_feed(episodios, cfg), encoding="utf-8")
    (destino / "sitemap.xml").write_text(generar_sitemap(episodios, cfg, resumenes, temas), encoding="utf-8")
    escribir_temas(temas, cfg, destino)
    (destino / "index.html").write_text(generar_portada(episodios, cfg, resumenes), encoding="utf-8")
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
