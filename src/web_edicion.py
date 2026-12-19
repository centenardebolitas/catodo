"""La web y el feed de una adaptación de Cátodo (de momento, Cathode en catodo.es/en/).

Lo llama feed.generar_todo, después de la web en español, para cada edición que ya tenga episodios
publicados (episodes/FECHA/<edición>/publicacion.json). Sin episodios no escribe nada: hasta el
primero, docs/<edición>/ no existe. Es la web básica (decidido el 19 de diciembre de 2026):

  - docs/<edición>/feed.xml: el feed del programa aparte (Apple Podcasts y Spotify);
  - docs/<edición>/index.html: el último episodio con su reproductor, dónde escucharlo y los anteriores;
  - docs/<edición>/<carpeta_web>/FECHA.html: cada episodio, con notas, capítulos y el guion, y su
    capitulos.json (lo que enlaza <podcast:chapters>);
  - docs/<edición>/about.html: qué es y cómo se hace (`sobre` de su podcast.yaml).

Usa las piezas de feed.py con los datos y los textos de config/<edición>/podcast.yaml, y enlaza cada
página con la misma en español (hreflang). Sin temas, archivo por meses ni resumen de la semana.
"""

import html
import json
import shutil

import feed

# Los iconos de la edición, si los tiene en config/<código>/ (assets/favicon/generar.py).
ICONOS_EDICION = ("favicon.ico", "favicon-32.png", "apple-touch-icon.png", "icon-512.png")


def pie(cfg):
    """El pie de la edición: sus enlaces, el aviso legal (en español) y el formulario de contacto."""
    t = cfg["textos"]
    ruta = feed.ruta_web(cfg)
    clave = (cfg.get("contacto") or {}).get("web3forms")
    if clave:
        contacto, dialogo = f'<a href="#contacto">{t["contacto"]}</a>', feed.formulario_contacto(cfg, clave)
    else:
        contacto, dialogo = f'<a href="mailto:{cfg["email"]}">{cfg["email"]}</a>', ""
    return (f'<footer><nav class="enlaces-pie" aria-label="{html.escape(t["enlaces_pie"])}">'
            f'<a href="{ruta}/">{html.escape(cfg["titulo"])}</a> · <a href="{ruta}/about.html">{html.escape(t["sobre"])}</a> · '
            f'<a href="/legal.html" hreflang="es">{html.escape(t["legal"])}</a> · {contacto} · '
            f'<a href="/" hreflang="es" lang="es">{html.escape(t["en_otro_idioma"])}</a></nav>\n  {feed.iconos_redes(cfg)}{dialogo}</footer>')


def portada(episodios, cfg, alternos):
    """index.html: qué es en una frase, el último episodio, dónde escucharlo y todos los anteriores."""
    t, ruta = cfg["textos"], feed.ruta_web(cfg)
    if episodios:
        filas = "\n".join(feed.fila_episodio(ep, feed.tx(cfg, "meses")[int(ep["fecha"][5:7]) - 1], cfg)
                          for ep in episodios[1:])
        anteriores = (f"""  <section aria-labelledby="anteriores">
    <h2 class="seccion" id="anteriores">{html.escape(t["anteriores"])}</h2>
    <ol class="lista">
{filas}
    </ol>
  </section>""" if filas else "")
        cuerpo_eps = f"{feed.destacado(episodios[0], cfg)}\n  {feed.escucha_y_sigue(cfg)}\n{anteriores}"
    else:
        cuerpo_eps = f"  <p>{html.escape(t['pronto'])}</p>\n  {feed.escucha_y_sigue(cfg)}"
    cuerpo = f"""  <h1 class="neon">{html.escape(cfg['titulo'])}.</h1>
  <p class="intro suave">{html.escape(cfg.get('descripcion_corta') or cfg['descripcion'])} <a href="{ruta}/about.html">{html.escape(t['como_se_hace'])}&nbsp;→</a></p>
{cuerpo_eps}"""
    web = cfg["web"].rstrip("/")
    datos = {**feed.serie_ld(cfg), "description": cfg["descripcion"], "image": cfg["imagen"],
             "inLanguage": cfg["idioma"][:2], "webFeed": f"{web}/feed.xml",
             "author": {"@type": "Organization", "name": cfg["autor"], "url": f"{web}/"},
             "sameAs": feed.enlaces_externos(cfg)}
    return feed.plantilla(cfg.get("titulo_web") or cfg["titulo"], cfg.get("descripcion_corta") or cfg["descripcion"],
                          cuerpo, cfg, datos=datos, alternos=alternos, pie_html=pie(cfg))


def sobre(cfg):
    """about.html: qué es y cómo se hace, del Markdown de `sobre` en su podcast.yaml."""
    t, ruta, web = cfg["textos"], feed.ruta_web(cfg), cfg["web"].rstrip("/")
    cuerpo = f"""  <a class="logo neon" href="{ruta}/" aria-label="{html.escape(t['a_la_portada'])}">{html.escape(cfg['titulo'])}.</a>
  <header class="cabecera">
    <h1>{html.escape(t['sobre'])}</h1>
  </header>
  {feed.md_a_html(cfg.get('sobre', ''))}
  {feed.escucha_y_sigue(cfg)}"""
    return feed.plantilla(f"{t['sobre']} · {cfg['titulo']}", cfg.get("descripcion_corta") or cfg["descripcion"],
                          cuerpo, cfg, url=f"{web}/about.html", pie_html=pie(cfg))


def generar(edicion, destino, web_es, titulos_es):
    """Escribe la web y el feed de la edición en destino/<edición>/ (destino: docs/ o la carpeta de un
    simulacro). web_es: la web en español (https://catodo.es); titulos_es: {fecha: título} de sus
    episodios, para enlazar cada página con la suya en español (hreflang y el enlace bajo el guion).
    Devuelve sus episodios y las URL para el sitemap [(url, fecha)]; ([], []) si no tiene ninguno."""
    episodios = feed.episodios_publicados(edicion)
    if not episodios:
        return [], []
    cfg = {**edicion.podcast, "textos": {**feed.TEXTOS, **(edicion.podcast.get("textos") or {})}}
    raiz = destino / edicion.codigo
    carpeta = raiz / cfg.get("carpeta_web", "episodios")
    carpeta.mkdir(parents=True, exist_ok=True)
    web = cfg["web"].rstrip("/")
    idioma = cfg["idioma"][:2]
    (raiz / "feed.xml").write_text(feed.generar_feed(episodios, cfg), encoding="utf-8")
    (raiz / "index.html").write_text(portada(episodios, cfg, [(idioma, f"{web}/"), ("es", f"{web_es}/")]),
                                     encoding="utf-8")
    (raiz / "about.html").write_text(sobre(cfg), encoding="utf-8")
    if (edicion.config / "portada.jpg").exists():  # la suya (assets/portada/generar.py cathode)
        shutil.copyfile(edicion.config / "portada.jpg", raiz / "portada.jpg")
    for icono in ICONOS_EDICION:  # sus iconos, en su color (assets/favicon/generar.py f1-c-punto cathode)
        if (edicion.config / icono).exists():
            shutil.copyfile(edicion.config / icono, raiz / icono)
    for i, ep in enumerate(episodios):  # de más reciente a más antiguo
        if ep["fecha"] in titulos_es:
            ep["otros_idiomas"] = [("es", f"{web_es}/episodios/{ep['fecha']}.html", cfg["textos"]["en_otro_idioma"],
                                    titulos_es[ep["fecha"]])]
        anterior = episodios[i + 1] if i + 1 < len(episodios) else None
        siguiente = episodios[i - 1] if i > 0 else None
        (carpeta / f"{ep['fecha']}.html").write_text(
            feed.generar_pagina_episodio(ep, cfg, anterior, siguiente, pie_html=pie(cfg)), encoding="utf-8")
        if ep.get("capitulos"):
            (carpeta / f"{ep['fecha']}-capitulos.json").write_text(
                json.dumps({"version": "1.2.0", "chapters": ep["capitulos"]}, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8")
    urls = [(f"{web}/", episodios[0]["publicado_en"][:10]), (f"{web}/about.html", None)]
    urls += [(f"{web}/{cfg.get('carpeta_web', 'episodios')}/{ep['fecha']}.html", ep["publicado_en"][:10])
             for ep in episodios]
    return episodios, urls

