"""Pruebas de las páginas de tema de la web (/temas/, src/feed.py):
python -m unittest discover -s tests"""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import feed  # noqa: E402
import indexnow  # noqa: E402
from comun import cargar_yaml  # noqa: E402

NOTAS_1 = """## Huang pide perdón a Nvidia y se prepara para el Congreso
Jensen Huang pide perdón a la plantilla de Nvidia y comparecerá ante el Congreso.
[TechCrunch](https://a.com/1)

## Tidal dice adiós a la música generada por completo con IA
Tidal retira de su catálogo la música hecha solo con IA.
[Xataka](https://c.com/3)

## Dato curioso: «slopaganda», palabra del año
Oxford elige su palabra del año.
[BBC](https://d.com/4)
"""

MEMORIA_1 = {"fecha": "2026-11-25", "publicado": True, "contadas": [
    {"titulo": "Huang pide perdón en Nvidia y le espera el Congreso", "resumen": "Resumen interno largo.",
     "temas": ["Nvidia", "Jensen Huang", "Congreso de Estados Unidos"]},
    {"titulo": "Tidal prohíbe la música generada por completo con IA", "resumen": "Otro resumen.",
     "temas": ["Tidal", "música generada con IA", "IA"]},
]}

NOTAS_2 = """## Nvidia frena los chips de IA al Sudeste Asiático
Nvidia deja de enviar chips a varios clientes del Sudeste Asiático.
[Reuters](https://e.com/5)

## La NSA mete prisa con la criptografía poscuántica
La agencia pide a las empresas que cambien ya de cifrado.
[Wired](https://f.com/6)
"""

MEMORIA_2 = {"fecha": "2026-11-27", "publicado": True, "contadas": [
    {"titulo": "Nvidia congela los envíos de chips de IA al Sudeste Asiático", "resumen": "R.",
     "temas": ["NVIDIA", "controles de exportación de chips"]},
    {"titulo": "La NSA pide acelerar ya el paso a la criptografía poscuántica", "resumen": "R.",
     "temas": ["NSA", "cifrado poscuántico", "Alice Huang"]},
]}

NOTAS_3 = """## Nvidia presenta por fin su informe trimestral
Investigaciones, posibles multas y un sueldo de un dólar.
[CNBC](https://g.com/7)
"""

MEMORIA_3 = {"fecha": "2026-12-10", "publicado": True, "contadas": [
    {"titulo": "Nvidia presenta su informe trimestral: investigaciones, multas y Huang a un dólar",
     "resumen": "R.", "temas": ["Nvidia", "Jensen Huang", "Alice Huang"]},
]}


def episodio(fecha, numero, notas):
    return {"fecha": fecha, "numero": numero, "titulo": f"Episodio del {fecha}", "notas_md": notas,
            "guion_md": "## Apertura\nHola.", "url_audio": "https://audio.catodo.es/e.mp3",
            "duracion_s": 600, "bytes": 1, "publicado_en": f"{fecha}T05:00:00+01:00", "capitulos": []}


EPISODIOS = [episodio("2026-12-10", 3, NOTAS_3), episodio("2026-11-27", 2, NOTAS_2),
             episodio("2026-11-25", 1, NOTAS_1)]
MEMORIAS = {"2026-11-25": MEMORIA_1, "2026-11-27": MEMORIA_2, "2026-12-10": MEMORIA_3}

CFG_TEMAS = {"minimo_episodios": 2,
             "temas": {"nvidia": {"nombre": "Nvidia"},
                       "criptografia-poscuantica": {"nombre": "Criptografía poscuántica",
                                                    "alias": ["cifrado poscuántico"]}},
             "excluir": ["Alice Huang"]}


def json_ld(pagina):
    bloque = re.search(r'<script type="application/ld\+json">\n(.*?)\n</script>', pagina, re.S)
    return json.loads(bloque.group(1))


class Casar(unittest.TestCase):
    def test_titulares_distintos_mismo_orden(self):
        noticias = feed.noticias_de_notas(NOTAS_1)
        self.assertEqual(feed.casar_noticias(MEMORIA_1["contadas"], noticias), [0, 1])

    def test_el_dato_curioso_de_mas_no_descoloca(self):
        # La memoria trae el dato curioso y las notas no lo tienen al final, o al revés.
        noticias = feed.noticias_de_notas(NOTAS_1)
        contadas = MEMORIA_1["contadas"] + [{"titulo": "Dato de cierre: slopaganda, palabra del año de Oxford",
                                             "temas": ["Oxford", "slopaganda"]}]
        self.assertEqual(feed.casar_noticias(contadas, noticias), [0, 1, 2])
        self.assertEqual(feed.casar_noticias(contadas[1:2], noticias), [1])

    def test_sin_coincidencias_claras_no_se_casa(self):
        noticias = feed.noticias_de_notas(NOTAS_1)
        contadas = [{"titulo": "Algo que no tiene nada que ver", "temas": ["Valve"]},
                    {"titulo": "Perdón", "temas": []}]
        self.assertEqual(feed.casar_noticias(contadas, noticias), [None, None])

    def test_empate_no_se_casa(self):
        noticias = [("Nvidia y chips", "Nvidia vende chips."), ("Nvidia y más chips", "Nvidia y chips otra vez.")]
        self.assertEqual(feed.casar_noticias([{"titulo": "Nvidia chips", "temas": []}], noticias), [None])

    def test_no_rompe_el_orden(self):
        noticias = feed.noticias_de_notas(NOTAS_1)
        contadas = list(reversed(MEMORIA_1["contadas"]))
        self.assertEqual(feed.casar_noticias(contadas, noticias), [1, None])

    def test_sin_notas(self):
        self.assertEqual(feed.casar_noticias(MEMORIA_1["contadas"], []), [None, None])


class Temas(unittest.TestCase):
    def setUp(self):
        self.leer = mock.patch("memoria.leer", side_effect=MEMORIAS.get).start()
        self.addCleanup(mock.patch.stopall)
        self.cfg = cargar_yaml("podcast.yaml")
        self.temas = feed.temas_con_pagina(EPISODIOS, CFG_TEMAS)
        self.por_slug = {t["slug"]: t for t in self.temas}

    def test_slug(self):
        self.assertEqual(feed.slug("Criptografía poscuántica"), "criptografia-poscuantica")
        self.assertEqual(feed.slug("Take-Two"), "take-two")
        self.assertEqual(feed.slug("GTA VI"), "gta-vi")

    def test_nombre_en_frase(self):
        self.assertEqual(feed.en_frase("Criptografía poscuántica"), "criptografía poscuántica")
        for propio in ("Nvidia", "Comisión Europea", "Dots de ChatGPT", "GTA VI", "Jensen Huang"):
            self.assertEqual(feed.en_frase(propio), propio)

    def test_minimo_de_episodios_alias_y_excluidos(self):
        # Nvidia (3 episodios, con la grafía NVIDIA) y Jensen Huang (2); no Tidal (1), ni la
        # criptografía (1, aunque cuente el alias), ni Alice Huang (excluida), ni IA (genérico).
        self.assertEqual([t["slug"] for t in self.temas], ["nvidia", "jensen-huang"])
        self.assertEqual(self.por_slug["nvidia"]["episodios"], 3)
        todos = feed.noticias_por_tema(EPISODIOS, CFG_TEMAS)
        self.assertIn("criptografia-poscuantica", todos)
        self.assertNotIn("cifrado-poscuantico", todos)
        self.assertNotIn("alice-huang", todos)
        self.assertNotIn("ia", todos)

    def test_nombre_fijado_o_la_grafia_mas_usada(self):
        self.assertEqual(self.por_slug["nvidia"]["nombre"], "Nvidia")
        self.assertEqual(self.por_slug["jensen-huang"]["nombre"], "Jensen Huang")

    def test_cronologia_con_anclas_y_textos_de_las_notas(self):
        noticias = self.por_slug["nvidia"]["noticias"]
        self.assertEqual([n["fecha"] for n in noticias], ["2026-12-10", "2026-11-27", "2026-11-25"])
        self.assertEqual(noticias[0]["url"], "/episodios/2026-12-10.html#noticia-1")
        self.assertEqual(noticias[2]["titular"], "Huang pide perdón a Nvidia y se prepara para el Congreso")
        self.assertTrue(noticias[2]["resumen"].startswith("Jensen Huang pide perdón a la plantilla"))

    def test_sin_casar_enlaza_al_episodio(self):
        memorias = {**MEMORIAS, "2026-12-10": {"contadas": [
            {"titulo": "Algo distinto", "resumen": "Lo que se contó.", "temas": ["Nvidia"]}]}}
        self.leer.side_effect = memorias.get
        nvidia = feed.noticias_por_tema(EPISODIOS, CFG_TEMAS)["nvidia"]["noticias"][0]
        self.assertEqual(nvidia["url"], "/episodios/2026-12-10.html")
        self.assertEqual((nvidia["titular"], nvidia["resumen"]), ("Algo distinto", "Lo que se contó."))

    def test_una_noticia_entra_una_vez_aunque_case_por_dos_alias(self):
        cfg = {**CFG_TEMAS, "temas": {"nvidia": {"nombre": "Nvidia", "alias": ["Jensen Huang"]}}}
        nvidia = feed.noticias_por_tema(EPISODIOS, cfg)["nvidia"]
        self.assertEqual(len(nvidia["noticias"]), 3)

    def test_pagina_de_tema(self):
        pagina = feed.generar_pagina_tema(self.por_slug["nvidia"], self.cfg)
        self.assertIn("<title>Nvidia: noticias y cronología · Cátodo</title>", pagina)
        self.assertIn('<link rel="canonical" href="https://catodo.es/temas/nvidia.html">', pagina)
        descripcion = re.search(r'<meta name="description" content="([^"]*)">', pagina).group(1)
        self.assertTrue(descripcion.startswith("Lo que ha contado Cátodo sobre Nvidia"))
        self.assertLessEqual(len(descripcion), 156)
        self.assertIn('href="/episodios/2026-11-27.html#noticia-1"', pagina)
        self.assertLess(pagina.index("2026-12-10.html"), pagina.index("2026-11-25.html"))
        self.assertIn("<footer>", pagina)
        datos = json_ld(pagina)
        self.assertEqual(datos["@type"], "CollectionPage")
        self.assertEqual(datos["about"]["name"], "Nvidia")
        lista = datos["mainEntity"]
        self.assertEqual(lista["@type"], "ItemList")
        self.assertEqual(lista["numberOfItems"], 3)
        self.assertEqual(lista["itemListElement"][0]["url"], "https://catodo.es/episodios/2026-12-10.html#noticia-1")

    def test_entradilla(self):
        cfg = {**CFG_TEMAS, "temas": {**CFG_TEMAS["temas"], "nvidia": {
            "nombre": "Nvidia", "entradilla": "El gigante de los chips.\n  Huang no tiene cargos."}}}
        nvidia = {t["slug"]: t for t in feed.temas_con_pagina(EPISODIOS, cfg)}["nvidia"]
        self.assertEqual(nvidia["entradilla"], "El gigante de los chips. Huang no tiene cargos.")
        pagina = feed.generar_pagina_tema(nvidia, self.cfg)
        self.assertIn('<p class="entradilla">El gigante de los chips. Huang no tiene cargos.</p>', pagina)
        self.assertIn("escrita con IA", pagina)
        self.assertIn('<meta name="description" content="El gigante de los chips. Huang no tiene cargos.">', pagina)
        self.assertEqual(json_ld(pagina)["description"], "El gigante de los chips. Huang no tiene cargos.")

    def test_description_con_frases_enteras(self):
        primera = "Una primera frase con bastantes palabras, lo justo para pasar de largo los cien caracteres sin ningún problema."
        larga = primera + " " + "palabra " * 30 + "fin."
        self.assertEqual(feed.descripcion_tema({"entradilla": larga}), primera)
        corta = feed.descripcion_tema({"entradilla": "Corta. " + "palabra " * 30})
        self.assertTrue(corta.startswith("Corta. palabra") and corta.endswith("…"))
        self.assertTrue(feed.descripcion_tema({"entradilla": "palabra " * 40}).endswith("…"))

    def test_sin_entradilla_no_hay_aviso_de_ia(self):
        pagina = feed.generar_pagina_tema(self.por_slug["nvidia"], self.cfg)
        self.assertNotIn('class="entradilla"', pagina)
        self.assertNotIn("escrita con IA", pagina)

    def test_indice(self):
        pagina = feed.generar_indice_temas(self.temas, self.cfg)
        self.assertIn('<link rel="canonical" href="https://catodo.es/temas/">', pagina)
        self.assertIn('href="/temas/nvidia.html"', pagina)
        self.assertIn('href="/temas/jensen-huang.html"', pagina)
        self.assertEqual(len(json_ld(pagina)["mainEntity"]["itemListElement"]), 2)

    def test_episodio_enlaza_sus_temas(self):
        ep = EPISODIOS[2]
        temas = feed.temas_de_episodio(self.temas, ep["fecha"])
        self.assertEqual([t["slug"] for t in temas], ["nvidia", "jensen-huang"])
        pagina = feed.generar_pagina_episodio(ep, self.cfg, temas=temas)
        self.assertIn('<a href="/temas/nvidia.html">Nvidia</a>', pagina)
        self.assertNotIn("temas-episodio\"", feed.generar_pagina_episodio(ep, self.cfg))

    def test_pie_enlaza_el_indice(self):
        self.assertIn('href="/temas/"', feed.pie(self.cfg))

    def test_sitemap(self):
        sitemap = feed.generar_sitemap(EPISODIOS, self.cfg, temas=self.temas)
        self.assertIn("<loc>https://catodo.es/temas/</loc><lastmod>2026-12-10</lastmod>", sitemap)
        self.assertIn("<loc>https://catodo.es/temas/jensen-huang.html</loc><lastmod>2026-12-10</lastmod>", sitemap)

    def test_escribir_borra_los_temas_que_ya_no_tienen_pagina(self):
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp)
            (destino / "temas").mkdir()
            (destino / "temas" / "viejo.html").write_text("x")
            feed.escribir_temas(self.temas, self.cfg, destino)
            self.assertEqual(sorted(p.name for p in (destino / "temas").iterdir()),
                             ["index.html", "jensen-huang.html", "nvidia.html"])

    def test_indexnow_avisa_del_indice_con_su_url(self):
        self.assertEqual(indexnow.url_de("docs/temas/index.html", "https://catodo.es"), "https://catodo.es/temas/")
        self.assertEqual(indexnow.url_de("docs/temas/nvidia.html", "https://catodo.es"),
                         "https://catodo.es/temas/nvidia.html")


class Configuracion(unittest.TestCase):
    def test_temas_yaml(self):
        cfg = feed.cargar_temas()
        self.assertGreaterEqual(cfg["minimo_episodios"], 2)
        for clave, t in cfg["temas"].items():
            self.assertEqual(clave, feed.slug(clave), f"slug con caracteres raros: {clave}")
            self.assertTrue(t.get("nombre"), clave)
        for clave, t in cfg["temas"].items():
            if t.get("entradilla"):
                self.assertLessEqual(len(t["entradilla"]), 700, f"entradilla demasiado larga: {clave}")
                self.assertNotIn("Alice Huang", t["entradilla"], clave)
        # Un alias no puede estar en dos temas.
        alias = [a.lower() for t in cfg["temas"].values() for a in [t["nombre"]] + (t.get("alias") or [])]
        self.assertEqual(len(alias), len(set(alias)))


if __name__ == "__main__":
    unittest.main()
