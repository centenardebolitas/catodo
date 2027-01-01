"""Pruebas de las ediciones (src/ediciones.py) y de Cathode, la edición en inglés: rutas, voz,
estructura del guion, capítulos, feed y web en /en/ con sus hreflang, y el trabajo de ops.
python -m unittest discover -s tests"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import adaptar  # noqa: E402
import capitulos  # noqa: E402
import ediciones  # noqa: E402
import feed  # noqa: E402
import ops  # noqa: E402
from comun import EPISODIOS, cargar_yaml  # noqa: E402

GUION_EN = """## Opening
Good morning, I'm Cathode, an AI that follows technology very closely.

## Story 1: Brussels fines TikTok
Text.

## Story 2: Spain's tax agency
Text.

## Closing
The script and the voice are made by an artificial intelligence, and reviewed by people.
"""

NOTAS_EN = """# Brussels fines TikTok and Spain's tax agency scare

## TikTok fined for designing an app that hooks you
The European Commission fines TikTok.
[Xataka](https://a.com/1) · [BBC](https://b.com/2)

## Spain's tax agency shuts the form that gave away names
Someone pulled names in bulk.
[El Confidencial](https://c.com/3)

---
Script and voice generated with artificial intelligence (Claude and Gemini) and reviewed by people."""


class Rutas(unittest.TestCase):
    def test_la_espanola_no_cambia(self):
        es = ediciones.Edicion()
        self.assertTrue(es.original)
        self.assertEqual(es.carpeta("2026-12-18"), EPISODIOS / "2026-12-18")
        self.assertEqual(es.mp3("2026-12-18").name, "catodo-2026-12-18.mp3")
        self.assertEqual(es.carpeta_r2, "episodios")
        self.assertEqual(es.docs, ediciones.DOCS)
        self.assertEqual(es.tts(), cargar_yaml("settings.yaml")["tts"])
        self.assertEqual(es.bloques, {"apertura": "Apertura", "noticia": "Noticia", "cierre": "Cierre"})

    def test_cathode(self):
        en = ediciones.Edicion("en")
        self.assertEqual(en.carpeta("2026-12-18"), EPISODIOS / "2026-12-18" / "en")
        self.assertEqual(en.mp3("2026-12-18").name, "cathode-2026-12-18.mp3")
        self.assertEqual(en.carpeta_r2, "en/episodios")
        self.assertEqual(en.docs, ediciones.DOCS / "en")
        self.assertEqual(en.podcast["titulo"], "Cathode")
        self.assertEqual(en.podcast["idioma"], "en")
        self.assertIn("en", ediciones.adaptaciones())

    def test_la_voz_es_la_remezcla_de_catodo_en_google_cloud(self):
        """Decidido el 21 de diciembre de 2026: la voz de Cátodo remezclada al inglés.
        Desde el 22, la creada en la Agent Platform: las voces propias solo están en global."""
        es, en = ediciones.Edicion().tts(), ediciones.Edicion("en").tts()
        self.assertEqual(en["voz"], "voice_a0d2f6e9-044b-4212-95cf-fd4831bb3839")
        self.assertEqual((en["via"], en["region"]), ("agent_platform", "global"))
        self.assertEqual((es["via"], es["region"]), ("agent_platform", "eu"))
        self.assertEqual(en["modelo"], es["modelo"])
        self.assertIn("smile in the voice", en["estilo"])
        self.assertNotEqual(en["estilo"], es["estilo"])

    def test_una_edicion_que_no_existe(self):
        with self.assertRaises(ValueError):
            ediciones.Edicion("xx")


class Estructura(unittest.TestCase):
    def test_bloques_del_guion_en_ingles(self):
        en = ediciones.Edicion("en")
        self.assertEqual(en.estructura(GUION_EN), (True, 2, True))
        self.assertTrue(en.es_noticia("Story 2: Spain's tax agency"))
        self.assertFalse(en.es_noticia("Closing"))
        self.assertEqual(en.estructura("## Story 1: x\nText.\n"), (False, 1, False))

    def test_el_titulo_del_capitulo(self):
        en = ediciones.Edicion("en")
        self.assertEqual(capitulos.titulo_capitulo("Story 2: Spain's tax agency", en), "Spain's tax agency")
        self.assertEqual(capitulos.titulo_capitulo("Noticia 2: Hacienda"), "Hacienda")
        self.assertEqual(capitulos.titulo_capitulo("Closing", en), "Closing")


class Adaptacion(unittest.TestCase):
    def test_la_despedida_del_dia(self):
        en = ediciones.Edicion("en")
        self.assertIn('"See you tomorrow."', adaptar.persona_del_dia(en, "2026-12-17"))  # jueves
        viernes = adaptar.persona_del_dia(en, "2026-12-18")
        self.assertIn('"Have a good weekend."', viernes)
        self.assertIn("on Monday", viernes)

    def test_cada_edicion_felicita_sus_fechas(self):
        en = ediciones.Edicion("en")
        self.assertIn("Today is New Year's Day: greet", adaptar.persona_del_dia(en, "2027-01-01"))
        self.assertIn("This past weekend was New Year's Day", adaptar.persona_del_dia(en, "2028-01-03"))
        self.assertIn("No holiday greeting today", adaptar.persona_del_dia(en, "2027-01-06"))  # Reyes, solo en español

    def test_la_persona_trae_la_firma_y_el_cierre(self):
        texto = (ediciones.Edicion("en").config / "persona.md").read_text(encoding="utf-8")
        self.assertIn("Good morning, I'm Cathode, an AI that follows technology very closely.", texto)
        self.assertIn("The script and the voice are made by an artificial intelligence, and reviewed by people.", texto)

    def test_sin_el_episodio_en_espanol_publicado_no_adapta(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(ediciones, "EPISODIOS", Path(tmp)), \
                mock.patch.object(sys, "argv", ["adaptar.py", "--fecha", "2026-12-18"]):
            with self.assertRaises(SystemExit) as fin:
                adaptar.main()
        self.assertIn("no está publicado", str(fin.exception))


def episodio(raiz, fecha, numero, carpeta="", guion="## Apertura\nHola.\n", notas="# Título\n\n## Noticia\nResumen.\n"):
    d = Path(raiz) / fecha / carpeta
    d.mkdir(parents=True, exist_ok=True)
    (d / "guion.md").write_text(guion, encoding="utf-8")
    (d / "notas.md").write_text(notas, encoding="utf-8")
    (d / "publicacion.json").write_text(json.dumps({
        "fecha": fecha, "numero": numero, "url_audio": f"https://audio.catodo.es/{carpeta or 'episodios'}/{fecha}.mp3",
        "bytes": 1, "duracion_s": 724.0, "publicado_en": f"{fecha}T06:00:00+01:00"}), encoding="utf-8")
    (d / "capitulos.json").write_text(json.dumps({"version": "1.2.0", "chapters": [
        {"startTime": 0, "title": "Opening" if carpeta else "Apertura"},
        {"startTime": 25.7, "title": "Brussels fines TikTok"},
        {"startTime": 650, "title": "Closing" if carpeta else "Cierre"}]}), encoding="utf-8")


class Web(unittest.TestCase):
    def setUp(self):
        dir_ = tempfile.TemporaryDirectory()
        self.addCleanup(dir_.cleanup)
        self.raiz = Path(dir_.name)
        self.episodios = self.raiz / "episodes"
        self.docs = self.raiz / "docs"
        self.docs.mkdir()
        for objeto in (feed, ediciones):
            parche = mock.patch.object(objeto, "EPISODIOS", self.episodios)
            parche.start()
            self.addCleanup(parche.stop)
        episodio(self.episodios, "2026-12-17", 18)
        episodio(self.episodios, "2026-12-18", 19)

    def test_sin_episodios_en_ingles_no_hay_web_en_ingles(self):
        por_fecha, portada, urls = feed.otras_ediciones(self.docs, feed.episodios_publicados(), "https://catodo.es")
        self.assertEqual((por_fecha, portada, urls), ({}, [], []))
        self.assertFalse((self.docs / "en").exists())
        self.assertNotIn("In English", feed.pie(ediciones.Edicion().podcast))  # sin episodios, sin web a la que enlazar

    def test_cathode_en_en_con_hreflang(self):
        episodio(self.episodios, "2026-12-18", 19, "en", GUION_EN, NOTAS_EN)
        espanoles = feed.episodios_publicados()
        por_fecha, portada, urls = feed.otras_ediciones(self.docs, espanoles, "https://catodo.es")
        en = self.docs / "en"
        self.assertEqual(sorted(p.name for p in en.iterdir()),
                         ["about.html", "apple-touch-icon.png", "episodes", "favicon-32.png", "favicon.ico", "feed.xml",
                          "icon-512.png", "index.html", "portada.jpg"])
        pagina = (en / "episodes" / "2026-12-18.html").read_text(encoding="utf-8")
        self.assertIn('<html lang="en">', pagina)
        self.assertIn('hreflang="es" href="https://catodo.es/episodios/2026-12-18.html"', pagina)
        self.assertIn('hreflang="en" href="https://catodo.es/en/episodes/2026-12-18.html"', pagina)
        self.assertIn("Episode 19", pagina)
        self.assertIn("Read the full script", pagina)
        self.assertIn('href="#noticia-1"', pagina)  # los capítulos enlazan a su noticia
        self.assertIn('href="/en/feed.xml"', pagina)
        self.assertIn("Write to Cathode", pagina)
        self.assertNotIn("Escúchalo", pagina)
        self.assertTrue((en / "episodes" / "2026-12-18-capitulos.json").exists())
        portada_en = (en / "index.html").read_text(encoding="utf-8")
        self.assertIn('hreflang="es" href="https://catodo.es/"', portada_en)
        self.assertIn("Latest episode", portada_en)
        # El naranja de su portada, no el cian de Cátodo; la web en español no lo lleva.
        for pagina_en in (portada_en, pagina):
            self.assertIn("--acento:#fb923c", pagina_en)
            self.assertIn("text-shadow:0 0 4px #fb923c", pagina_en)
        self.assertEqual(feed.estilo_edicion(ediciones.Edicion().podcast), "")
        # Su favicon, el naranja de /en/; la web en español, el cian de la raíz.
        self.assertIn('<link rel="icon" href="/en/favicon.ico" sizes="32x32">', pagina)
        self.assertIn('<link rel="apple-touch-icon" href="/en/apple-touch-icon.png">', portada_en)
        self.assertIn('<link rel="icon" href="/favicon.ico" sizes="32x32">', feed.iconos(ediciones.Edicion().podcast))
        # En el pie, cada una enlaza con la otra en su idioma.
        self.assertIn('<a href="/" hreflang="es" lang="es">En español</a></nav>', pagina)
        self.assertIn(' · <a href="/en/" hreflang="en" lang="en">In English</a></nav>',
                      feed.pie(ediciones.Edicion().podcast))
        # Lo que la web en español necesita para enlazar con la inglesa.
        self.assertEqual(por_fecha["2026-12-18"],
                         [("en", "https://catodo.es/en/episodes/2026-12-18.html", "In English",
                           "Brussels fines TikTok and Spain's tax agency scare")])
        # Debajo del guion, el episodio en español con su título; arriba y en la portada, nada (basta el pie).
        self.assertIn('</details>\n  <p class="otro-idioma suave" lang="es">En español: '
                      '<a href="https://catodo.es/episodios/2026-12-18.html" hreflang="es">Título</a></p>', pagina)
        self.assertEqual(pagina.count("otro-idioma"), 1)
        self.assertNotIn("otro-idioma", portada_en)
        self.assertNotIn("2026-12-17", por_fecha)
        self.assertEqual(portada, [("en", "https://catodo.es/en/")])
        self.assertIn(("https://catodo.es/en/episodes/2026-12-18.html", "2026-12-18"), urls)

    def test_el_feed_en_ingles(self):
        episodio(self.episodios, "2026-12-18", 19, "en", GUION_EN, NOTAS_EN)
        feed.otras_ediciones(self.docs, feed.episodios_publicados(), "https://catodo.es")
        xml = (self.docs / "en" / "feed.xml").read_text(encoding="utf-8")
        self.assertIn("<title>Cathode's Tech News</title>", xml)
        self.assertIn('<itunes:image href="https://catodo.es/en/portada.jpg"/>', xml)
        self.assertIn("<language>en</language>", xml)
        self.assertIn('<guid isPermaLink="false">cathode-2026-12-18</guid>', xml)
        # La web, con la barra final: sin ella, catodo.es/en redirige y los directorios copian esa dirección.
        self.assertEqual(xml.count("<link>https://catodo.es/en/</link>"), 2)
        self.assertIn("<link>https://catodo.es/en/episodes/2026-12-18.html</link>", xml)
        self.assertIn('<atom:link href="https://catodo.es/en/feed.xml"', xml)
        self.assertIn("<itunes:episode>19</itunes:episode>", xml)
        self.assertIn("<strong>Chapters</strong>", xml)
        self.assertIn('url="https://catodo.es/en/episodes/2026-12-18-capitulos.json"', xml)
        # Las notas ya llevan el aviso de IA: no se repite.
        self.assertNotIn("catodo.es/en/#contacto", xml)  # el aviso_ia del programa no se añade al episodio

    def test_la_pagina_en_espanol_enlaza_la_inglesa(self):
        ep = feed.episodios_publicados()[0]
        ep["otros_idiomas"] = [("en", "https://catodo.es/en/episodes/2026-12-18.html", "In English", "Brussels fines TikTok")]
        pagina = feed.generar_pagina_episodio(ep, cargar_yaml("podcast.yaml"))
        self.assertIn('<html lang="es">', pagina)
        self.assertIn('hreflang="es" href="https://catodo.es/episodios/2026-12-18.html"', pagina)
        self.assertIn('hreflang="en" href="https://catodo.es/en/episodes/2026-12-18.html"', pagina)
        self.assertIn('</details>\n  <p class="otro-idioma suave" lang="en">In English: '
                      '<a href="https://catodo.es/en/episodes/2026-12-18.html" hreflang="en">Brussels fines TikTok</a></p>', pagina)
        sin = feed.generar_pagina_episodio(feed.episodios_publicados()[1], cargar_yaml("podcast.yaml"))
        self.assertNotIn("hreflang", sin)


class Ops(unittest.TestCase):
    def test_el_aviso(self):
        en = ediciones.Edicion("en")
        revision = ("# Revisión de Cathode del 2026-12-18\n\n**Verificación:** 2 problemas corregidos.\n\n"
                    "## Añadido respecto al español\n\n- Samaritans 116 123\n\n## Puntos a comprobar\n\n1. El teléfono.\n")
        cuerpo = ops.cuerpo_aviso_edicion("2026-12-18", en, revision,
                                          {"numero": 19, "url_audio": "https://a/x.mp3", "duracion_s": 724}, "main")
        self.assertIn("Cathode, episodio 19", cuerpo)
        self.assertIn("https://catodo.es/en/episodes/2026-12-18.html", cuerpo)
        self.assertIn("1. El teléfono.", cuerpo)
        self.assertIn("Samaritans 116 123", cuerpo)
        self.assertEqual(ops.titulo_edicion("2026-12-18", en), "Cathode 2026-12-18: publicado")

    def test_visto(self):
        with tempfile.TemporaryDirectory() as tmp:
            nota, hilo = Path(tmp) / "nota.md", Path(tmp) / "hilo.json"
            hilo.write_text(json.dumps({"id": "d-1", "title": "Cathode 2026-12-18: publicado"}))
            entorno = {"OPS_REPLY_NOTE_FILE": str(nota), "OPS_DECISION_JSON": str(hilo), "OPS_DECISION_OPTION": "visto"}
            with mock.patch.dict(os.environ, entorno):
                ops.responder()
            self.assertEqual(nota.read_text(), "Visto: Cathode 2026-12-18.")

    def test_sin_el_espanol_en_main_no_empieza(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(ops, "EPISODIOS", Path(tmp)), \
                mock.patch.object(ops.claude_cli, "token_ops", return_value=None), \
                mock.patch.object(ops, "pasos") as pasos:
            with self.assertRaises(SystemExit) as fin:
                ops.edicion("2026-12-18", "en")
        self.assertIn("no está en main", str(fin.exception))
        pasos.assert_not_called()

    def test_los_pasos_de_la_edicion_llevan_su_opcion(self):
        en = ediciones.Edicion("en")
        llamadas = []
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(ediciones, "EPISODIOS", Path(tmp)), \
                mock.patch.object(ops, "ESTADO", None), \
                mock.patch.object(ops, "paso", side_effect=lambda s, f, t, extra=(): llamadas.append((s, t, extra))):
            ops.pasos("2026-12-18", "token", en)
        self.assertEqual(llamadas, [("src/adaptar.py", "token", ("--edicion", "en")),
                                    ("src/tts.py", None, ("--edicion", "en")),
                                    ("src/mix.py", None, ("--edicion", "en"))])


if __name__ == "__main__":
    unittest.main()
