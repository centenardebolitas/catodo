"""Pruebas de lo que la web dice a buscadores e IA (src/feed.py, src/indexnow.py):
python -m unittest discover -s tests"""

import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import feed  # noqa: E402
import indexnow  # noqa: E402
from comun import cargar_yaml  # noqa: E402

NOTAS = """## Huang pide perdón a Nvidia y se prepara para el Congreso
Jensen Huang pide perdón a la plantilla.
[TechCrunch](https://a.com/1) · [The Verge](https://b.com/2)

## Tidal dice adiós a la música generada por completo con IA
Tidal retira de su catálogo la música hecha solo con IA.
[Xataka](https://c.com/3)

## Dato curioso: «slopaganda», palabra del año
Oxford elige su palabra del año.
[BBC](https://d.com/4)

Guion y voz generados con inteligencia artificial (Claude y Gemini) y revisados por personas."""

EPISODIO = {"fecha": "2026-11-25", "numero": 2, "titulo": "Huang pide perdón y Tidal veta la música con IA",
            "url_audio": "https://audio.catodo.es/e.mp3", "duracion_s": 643.7, "bytes": 1,
            "publicado_en": "2026-11-25T05:29:54+01:00", "url_portada": "https://audio.catodo.es/p.jpg",
            "notas_md": NOTAS, "guion_md": "## Apertura\nHola.\n\n## Noticia 1: Huang\nTexto.",
            "capitulos": [{"startTime": 0, "title": "Apertura"},
                          {"startTime": 20, "title": "Huang pide perdón y le espera Washington"},
                          {"startTime": 160, "title": "Tidal echa la música hecha solo con IA"},
                          {"startTime": 600, "title": "Cierre"}]}


def json_ld(pagina):
    bloque = re.search(r'<script type="application/ld\+json">\n(.*?)\n</script>', pagina, re.S)
    return json.loads(bloque.group(1))


def meta(pagina, nombre):
    m = re.search(rf'<meta (?:name|property)="{re.escape(nombre)}" content="([^"]*)">', pagina)
    return m and m.group(1)


class Textos(unittest.TestCase):
    def test_recortar_en_palabra(self):
        self.assertEqual(feed.recortar("corto"), "corto")
        largo = "palabra " * 40
        recortado = feed.recortar(largo, 50)
        self.assertLessEqual(len(recortado), 51)
        self.assertTrue(recortado.endswith("palabra…"))
        self.assertEqual(feed.recortar("uno dos, tres", 9), "uno dos…")

    def test_duracion_iso(self):
        self.assertEqual(feed.duracion_iso(643.7), "PT10M44S")
        self.assertEqual(feed.duracion_iso(41), "PT41S")
        self.assertEqual(feed.duracion_iso(3725), "PT1H2M5S")

    def test_noticias_de_notas(self):
        noticias = feed.noticias_de_notas(NOTAS)
        self.assertEqual(len(noticias), 3)
        self.assertEqual(noticias[1], ("Tidal dice adiós a la música generada por completo con IA",
                                       "Tidal retira de su catálogo la música hecha solo con IA."))

    def test_resumen_con_los_titulares(self):
        resumen = feed.resumen_episodio(EPISODIO)
        self.assertTrue(resumen.startswith("Huang pide perdón a Nvidia y se prepara para el Congreso; Tidal"))
        self.assertLessEqual(len(resumen), 156)


class Portada(unittest.TestCase):
    def setUp(self):
        self.cfg = cargar_yaml("podcast.yaml")
        self.pagina = feed.generar_portada([EPISODIO], self.cfg)

    def test_titulo_y_descripcion_para_buscadores(self):
        self.assertIn(f"<title>{self.cfg['titulo_web']}</title>", self.pagina)
        self.assertLessEqual(len(self.cfg["descripcion_corta"]), 160)
        self.assertEqual(meta(self.pagina, "description"), self.cfg["descripcion_corta"])
        self.assertIn(self.cfg["descripcion_corta"], self.pagina)  # a la vista, bajo el logo
        self.assertEqual(json_ld(self.pagina)["description"], self.cfg["descripcion"])  # y el texto entero, en los datos
        self.assertIn('<link rel="canonical" href="https://catodo.es/">', self.pagina)

    def test_podcast_series(self):
        datos = json_ld(self.pagina)
        self.assertEqual(datos["@type"], "PodcastSeries")
        self.assertEqual(datos["webFeed"], "https://catodo.es/feed.xml")
        self.assertEqual(datos["inLanguage"], "es")
        self.assertIn("https://open.spotify.com/show/0yoPeeD7SrWdvm9FAcuWf4", datos["sameAs"])
        self.assertTrue(all(u.startswith("http") for u in datos["sameAs"]))  # ni /feed.xml ni huecos


class PaginaEpisodio(unittest.TestCase):
    def setUp(self):
        self.cfg = cargar_yaml("podcast.yaml")
        self.pagina = feed.generar_pagina_episodio(EPISODIO, self.cfg)

    def test_descripcion_y_articulo(self):
        self.assertEqual(meta(self.pagina, "description"), feed.resumen_episodio(EPISODIO))
        self.assertEqual(meta(self.pagina, "og:type"), "article")
        self.assertEqual(meta(self.pagina, "article:published_time"), "2026-11-25T05:29:54+01:00")
        self.assertIn('<title>Huang pide perdón y Tidal veta la música con IA · Cátodo</title>', self.pagina)

    def test_podcast_episode(self):
        datos = json_ld(self.pagina)
        self.assertEqual(datos["@type"], "PodcastEpisode")
        self.assertEqual(datos["episodeNumber"], 2)
        self.assertEqual(datos["url"], "https://catodo.es/episodios/2026-11-25.html")
        self.assertEqual(datos["datePublished"], "2026-11-25T05:29:54+01:00")
        self.assertEqual(datos["partOfSeries"]["@type"], "PodcastSeries")
        self.assertEqual(datos["associatedMedia"], {"@type": "AudioObject", "contentUrl": "https://audio.catodo.es/e.mp3",
                                                    "encodingFormat": "audio/mpeg", "duration": "PT10M44S"})
        self.assertEqual(datos["image"], "https://audio.catodo.es/p.jpg")

    def test_el_json_no_cierra_el_script(self):
        ep = {**EPISODIO, "titulo": "Un </script><b>titular</b>"}
        pagina = feed.generar_pagina_episodio(ep, self.cfg)
        self.assertEqual(json_ld(pagina)["name"], "Un </script><b>titular</b>")
        self.assertNotIn("</script><b>", pagina)

    def test_anclas_por_noticia_y_capitulos_enlazados(self):
        self.assertIn('<h4 id="noticia-1">Huang pide perdón', self.pagina)
        self.assertIn('<h4 id="noticia-3">Dato curioso', self.pagina)
        self.assertIn('<a href="#noticia-2">Tidal echa la música hecha solo con IA</a>', self.pagina)
        self.assertNotIn('href="#noticia-3"', self.pagina)  # el dato curioso no tiene capítulo
        self.assertNotIn('<a href="#noticia-1">Apertura', self.pagina)
        self.assertIn('<details id="guion">', self.pagina)

    def test_correcciones_no_cuentan_como_noticia(self):
        html = feed.md_a_html("## Una\nA.\n\n## Correcciones\nB.\n\n## Otra\nC.", nivel_titulos=3, anclas=True)
        self.assertIn('<h4 id="correcciones">', html)
        self.assertIn('<h4 id="noticia-2">Otra', html)

    def test_sin_anclas_en_el_feed(self):
        self.assertNotIn("id=", feed.descripcion_episodio(EPISODIO, self.cfg))


class EscuchaYSigue(unittest.TestCase):
    CFG = {"escuchar": [{"nombre": "Spotify", "url": "https://open.spotify.com/show/x", "icono": "spotify", "color": "#1ED760"},
                        {"nombre": "iVoox", "url": None, "icono": "ivoox"},
                        {"nombre": "YouTube", "url": "https://www.youtube.com/playlist?list=x", "icono": "youtube"},
                        {"nombre": "RSS", "url": "/feed.xml", "icono": "rss", "texto": "Suscríbete por RSS"}],
           "redes": [{"nombre": "Telegram", "url": "https://t.me/x", "icono": "telegram", "color": "#26A5E4"},
                     {"nombre": "YouTube", "url": "https://www.youtube.com/@x", "icono": "youtube"}]}

    def test_un_directorio_sin_url_no_sale(self):
        bloque = feed.escucha_y_sigue(self.CFG)
        self.assertNotIn("iVoox", bloque)
        self.assertEqual(feed.enlaces_externos(self.CFG), ["https://open.spotify.com/show/x",
                                                          "https://www.youtube.com/playlist?list=x",
                                                          "https://t.me/x", "https://www.youtube.com/@x"])

    def test_los_directorios_se_abren_aparte_y_el_feed_no(self):
        bloque = feed.escucha_y_sigue(self.CFG)
        self.assertIn('style="--marca:#1ED760" href="https://open.spotify.com/show/x" target="_blank" rel="noopener" '
                      'aria-label="Escúchalo en Spotify">', bloque)
        self.assertIn('href="/feed.xml" aria-label="Suscríbete por RSS">', bloque)

    def test_siguelo_en_sin_repetir_lo_que_ya_esta_en_escuchalo(self):
        bloque = feed.escucha_y_sigue(self.CFG)
        sigue = bloque[bloque.index('id="donde-sigue"'):]
        self.assertIn('aria-label="Cátodo en Telegram"', sigue)
        self.assertNotIn("YouTube", sigue)  # ya está para escuchar; su canal sigue en el pie
        self.assertIn('aria-label="Cátodo en YouTube"', feed.iconos_redes(self.CFG))

    def test_en_un_episodio_apple_y_spotify_llevan_a_ese_episodio(self):
        bloque = feed.escucha_y_sigue(self.CFG, {"url_spotify": "https://open.spotify.com/episode/y"})
        self.assertIn('href="https://open.spotify.com/episode/y"', bloque)
        self.assertNotIn('href="https://open.spotify.com/show/x"', bloque)

    def test_los_iconos_de_la_configuracion_existen_y_tienen_color(self):
        cfg = feed.cargar_yaml("podcast.yaml")
        for p in cfg["escuchar"] + cfg["redes"]:
            self.assertTrue((feed.ICONOS_REDES / f"{p['icono']}.svg").exists(), p["icono"])
            self.assertRegex(p.get("color", ""), r"^#[0-9A-F]{6}$", p["nombre"])


class Archivo(unittest.TestCase):
    def test_todos_por_meses_con_el_dia_de_la_semana(self):
        otro = {**EPISODIO, "fecha": "2026-12-01", "numero": 5, "titulo": "Otro de diciembre",
                "publicado_en": "2026-12-01T05:00:00+01:00"}
        pagina = feed.generar_archivo([otro, EPISODIO], cargar_yaml("podcast.yaml"))
        self.assertLess(pagina.index('<h2 id="2026-12">Diciembre de 2026'), pagina.index('<h2 id="2026-11">Noviembre de 2026'))
        self.assertIn('<time class="fecha" datetime="2026-11-25"><b>25</b><small>miércoles</small></time>', pagina)
        self.assertIn('<li><span class="anio">2026</span><a href="#2026-11" aria-label="noviembre de 2026">nov</a>'
                      '<a href="#2026-12" aria-label="diciembre de 2026">dic</a></li>', pagina)
        self.assertIn('<link rel="canonical" href="https://catodo.es/episodios/">', pagina)
        self.assertIn('id="donde-escucha"', pagina)

    def test_la_portada_se_queda_en_en_portada_y_enlaza_el_archivo(self):
        eps = [{**EPISODIO, "fecha": f"2026-12-{d:02d}", "numero": d} for d in range(20, 0, -1)]
        portada = feed.generar_portada(eps, cargar_yaml("podcast.yaml"))
        self.assertEqual(portada.count('<time class="fecha"'), feed.EN_PORTADA - 1)  # el último va destacado
        self.assertIn('href="/episodios/"', portada[:portada.index("<footer>")])
        self.assertIn("<small>(20)</small>", portada)
        self.assertIn("<loc>https://catodo.es/episodios/</loc>", feed.generar_sitemap(eps, cargar_yaml("podcast.yaml")))


class Analitica(unittest.TestCase):
    def test_en_las_paginas_generadas_si_hay_token(self):
        cfg = cargar_yaml("podcast.yaml")
        pagina = feed.generar_pagina_episodio(EPISODIO, cfg)
        self.assertIn(f'"token": "{cfg["analitica_cloudflare"]}"', pagina)
        self.assertIn("static.cloudflareinsights.com/beacon.min.js", feed.generar_portada([EPISODIO], cfg))
        sin = {**cfg, "analitica_cloudflare": None}
        self.assertNotIn("cloudflareinsights", feed.generar_pagina_episodio(EPISODIO, sin))

    def test_en_las_estaticas_una_sola_vez(self):
        import tempfile
        cfg = cargar_yaml("podcast.yaml")
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "sobre.html"
            f.write_text("<html><head><style>x{}</style></head><body>\n<main>\n<p>Hola</p>\n</main>\n</body></html>")
            feed.actualizar_pie(f, cfg)
            feed.actualizar_pie(f, cfg)
            self.assertEqual(f.read_text().count("cloudflareinsights"), 1)
            feed.actualizar_pie(f, {**cfg, "analitica_cloudflare": None})
            self.assertNotIn("cloudflareinsights", f.read_text())


class IndexNow(unittest.TestCase):
    CFG = {"web": "https://catodo.es", "indexnow": "abc123"}

    def test_urls_de_docs(self):
        self.assertEqual(indexnow.url_de("docs/index.html", "https://catodo.es"), "https://catodo.es/")
        self.assertEqual(indexnow.url_de("docs/episodios/2026-12-14.html", "https://catodo.es"),
                         "https://catodo.es/episodios/2026-12-14.html")
        for fuera in ("docs/legal.html", "docs/feed.xml", "docs/episodios/2026-12-14-capitulos.json", "src/feed.py"):
            self.assertIsNone(indexnow.url_de(fuera, "https://catodo.es"))

    def test_cambiadas_con_la_portada_primero(self):
        salida = "docs/episodios/2026-12-14.html\ndocs/feed.xml\ndocs/index.html\ndocs/legal.html\n"
        with mock.patch.object(indexnow.subprocess, "run", return_value=mock.Mock(stdout=salida)):
            self.assertEqual(indexnow.cambiadas("a", "b", "https://catodo.es"),
                             ["https://catodo.es/", "https://catodo.es/episodios/2026-12-14.html"])

    def test_peticion(self):
        self.assertEqual(indexnow.peticion(["https://catodo.es/"], self.CFG),
                         {"host": "catodo.es", "key": "abc123", "keyLocation": "https://catodo.es/abc123.txt",
                          "urlList": ["https://catodo.es/"]})

    def test_si_falla_no_lanza_nada(self):
        with mock.patch.object(indexnow.requests, "post", side_effect=indexnow.requests.ConnectionError("caído")):
            self.assertIn("no responde", indexnow.avisar(["https://catodo.es/"], self.CFG))
        with mock.patch.object(indexnow.requests, "post", return_value=mock.Mock(status_code=422, text="mal")):
            self.assertIn("HTTP 422", indexnow.avisar(["https://catodo.es/"], self.CFG))
        with mock.patch.object(indexnow.requests, "post", return_value=mock.Mock(status_code=202, text="")):
            self.assertIsNone(indexnow.avisar(["https://catodo.es/"], self.CFG))

    def test_el_fichero_de_la_clave_esta_en_docs(self):
        clave = cargar_yaml("podcast.yaml")["indexnow"]
        fichero = Path(__file__).resolve().parent.parent / "docs" / f"{clave}.txt"
        self.assertEqual(fichero.read_text(), clave)


if __name__ == "__main__":
    unittest.main()
