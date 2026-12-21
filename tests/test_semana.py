"""Pruebas del resumen de la semana (src/semana.py y su parte en feed, redes y ops):
python -m unittest discover -s tests"""

import json
import os
import re
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import feed  # noqa: E402
import ops  # noqa: E402
import redes  # noqa: E402
import semana  # noqa: E402
from comun import cargar_yaml  # noqa: E402

CFG = cargar_yaml("podcast.yaml")


def contada(titulo, temas):
    return {"titulo": titulo, "resumen": f"Resumen de {titulo}.", "asuntos_abiertos": ["Qué pasa luego"],
            "temas": temas}


# Dos días publicados y uno sin publicar de la semana 2026-W50 (lunes 7 a viernes 11 de diciembre).
DIAS = {
    "2026-12-07": {"publicado": True, "contadas": [contada("Nvidia y Justicia", ["Nvidia", "Todd Blanche"]),
                                                   contada("La NSA y el cifrado", ["NSA", "criptografía"])]},
    "2026-12-08": {"publicado": True, "contadas": [contada("Nvidia admite fallos", ["Nvidia", "Tim Teter"]),
                                                   contada("Reddit y la edad", ["Reddit", "verificación de edad"])],
                   "correcciones": [{"fecha": "2026-12-09", "texto": "Era Tim Teter, no Tom.", "mencionada": False}]},
    "2026-12-09": {"publicado": False, "contadas": [contada("No emitida", ["Nada"])]},
}
NOTAS = {
    "2026-12-07": "# Título\n\n## Justicia habla de Nvidia\nTexto.\n\n## La NSA quiere ver primero\nTexto.\n",
    "2026-12-08": "# Título\n\n## Nvidia reconoce fallos\nTexto.\n\n## Reddit adivina tu edad\nTexto.\n\n"
                  "## Dato curioso: Mellanox\nTexto.\n",
    "2026-12-09": "# Título\n\n## No emitida\n",
}
RESUMEN = {
    "titulo": "Nvidia pide perdón y el cifrado en duda",
    "entradilla": "Nvidia pasó de no tener problemas a reconocer fallos, y la NSA quiere ver antes que nadie.",
    "temas": [
        {"nombre": "Nvidia y los chips", "texto": "El lunes, calma.\n\nEl martes, fallos.", "abierto": "La SEC.",
         "noticias": ["2026-12-08#1", "2026-12-07#1"]},
        {"nombre": "El cifrado", "texto": "La NSA quiere ver primero.", "abierto": "",
         "noticias": ["2026-12-07#2"]},
    ],
    "breves": [{"noticia": "2026-12-08#2", "texto": "Reddit estima tu edad."}],
}


class ConEpisodios(unittest.TestCase):
    """Una carpeta de episodios y otra de semanas de mentira."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        raiz = Path(self.dir.name)
        self.episodios, self.semanas = raiz / "episodes", raiz / "semanas"
        for fecha, memoria in DIAS.items():
            carpeta = self.episodios / fecha
            carpeta.mkdir(parents=True)
            (carpeta / "memoria.json").write_text(json.dumps({"fecha": fecha, **memoria}), encoding="utf-8")
            (carpeta / "notas.md").write_text(NOTAS[fecha], encoding="utf-8")
            (carpeta / "publicacion.json").write_text("{}", encoding="utf-8")
        for objeto, nombre, valor in ((semana, "EPISODIOS", self.episodios), (semana, "SEMANAS", self.semanas)):
            parche = mock.patch.object(objeto, nombre, valor)
            parche.start()
            self.addCleanup(parche.stop)

    def guardar(self, resumen=RESUMEN, nombre="2026-W50"):
        self.semanas.mkdir(exist_ok=True)
        datos = {"semana": nombre, "dias": semana.dias(nombre), "escrito": "2026-12-12", **json.loads(json.dumps(resumen))}
        (self.semanas / f"{nombre}.json").write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
        return datos


class Fechas(unittest.TestCase):
    def test_semana_iso(self):
        self.assertEqual(semana.semana_de("2026-12-09"), "2026-W50")
        self.assertEqual(semana.dias("2026-W50"), ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"])

    def test_la_semana_terminada_es_la_del_ultimo_viernes(self):
        self.assertEqual(semana.semana_terminada(date(2026, 12, 12)), "2026-W50")  # sábado
        self.assertEqual(semana.semana_terminada(date(2026, 12, 13)), "2026-W50")  # domingo
        self.assertEqual(semana.semana_terminada(date(2026, 12, 11)), "2026-W50")  # viernes
        self.assertEqual(semana.semana_terminada(date(2026, 12, 15)), "2026-W50")  # martes siguiente

    def test_rango(self):
        self.assertEqual(semana.rango("2026-W50"), "del 7 al 11 de diciembre de 2026")
        self.assertEqual(semana.rango("2026-W49"), "del 30 de noviembre al 4 de diciembre de 2026")
        self.assertEqual(semana.rango("2026-W53"), "del 28 de diciembre de 2026 al 1 de enero de 2027")

    def test_semana_no_valida(self):
        with self.assertRaises(ValueError):
            semana.dias("2026-50")


class Noticias(ConEpisodios):
    def test_solo_los_episodios_publicados_y_con_el_titular_de_las_notas(self):
        lista, _ = semana.noticias("2026-W50")
        self.assertEqual([n["id"] for n in lista], ["2026-12-07#1", "2026-12-07#2", "2026-12-08#1", "2026-12-08#2"])
        self.assertEqual(lista[3]["titular"], "Reddit adivina tu edad")  # el del ancla, no el de la memoria
        self.assertEqual(lista[3]["titulo"], "Reddit y la edad")

    def test_recoge_las_correcciones(self):
        _, correcciones = semana.noticias("2026-W50")
        self.assertEqual(correcciones, [{"episodio": "2026-12-08", "fecha": "2026-12-09", "texto": "Era Tim Teter, no Tom."}])

    def test_el_prompt_lleva_ids_correcciones_y_reglas_de_contenido_pero_no_las_de_voz(self):
        texto = semana.prompt("2026-W50", *semana.noticias("2026-W50"))
        self.assertIn("[2026-12-08#2] **Reddit y la edad**", texto)
        self.assertIn("Era Tim Teter, no Tom.", texto)
        self.assertIn("presuntamente", texto)  # reglas de contenido de persona.md
        self.assertNotIn("Buenos días, soy Cátodo", texto)  # la firma es de voz
        self.assertNotIn("No emitida", texto)


class Validacion(ConEpisodios):
    def test_un_resumen_completo_no_tiene_problemas(self):
        self.assertEqual(semana.problemas(RESUMEN, semana.noticias("2026-W50")[0]), [])

    def test_detecta_noticias_que_faltan_sobran_o_se_repiten(self):
        malo = json.loads(json.dumps(RESUMEN))
        malo["breves"] = [{"noticia": "2026-12-07#1", "texto": "Otra vez."}, {"noticia": "2026-12-09#1", "texto": "?"}]
        fallos = semana.problemas(malo, semana.noticias("2026-W50")[0])
        self.assertIn("falta la noticia 2026-12-08#2", fallos)
        self.assertIn("la noticia 2026-12-07#1 sale 2 veces", fallos)
        self.assertIn("la noticia 2026-12-09#1 no existe", fallos)

    def test_escribir_lo_vuelve_a_pedir_si_no_cuadra_y_ordena_por_emision(self):
        malo = {**json.loads(json.dumps(RESUMEN)), "breves": []}
        with mock.patch("claude_cli.llamar", side_effect=[malo, json.loads(json.dumps(RESUMEN))]) as llamar, \
                mock.patch.object(semana, "RAIZ", Path(self.dir.name)):
            ruta = semana.escribir("2026-W50")
        self.assertEqual(llamar.call_count, 2)
        self.assertIn("falta la noticia 2026-12-08#2", llamar.call_args.args[0])
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        self.assertEqual(datos["semana"], "2026-W50")
        self.assertEqual(datos["temas"][0]["noticias"], ["2026-12-07#1", "2026-12-08#1"])

    def test_escribir_falla_si_sigue_sin_cuadrar(self):
        malo = {**json.loads(json.dumps(RESUMEN)), "breves": []}
        with mock.patch("claude_cli.llamar", return_value=malo), mock.patch.object(semana, "RAIZ", Path(self.dir.name)):
            with self.assertRaises(SystemExit):
                semana.escribir("2026-W50")
        self.assertFalse((self.semanas / "2026-W50.json").exists())

    def test_sin_noticias_no_hay_resumen(self):
        with self.assertRaises(SystemExit):
            semana.escribir("2026-W40")


class Pagina(ConEpisodios):
    def test_cada_noticia_enlaza_a_su_ancla_y_lleva_las_correcciones(self):
        pagina = semana.pagina(self.guardar(), CFG)
        self.assertIn('href="/episodios/2026-12-07.html#noticia-1">Justicia habla de Nvidia</a>', pagina)
        self.assertIn('href="/episodios/2026-12-08.html#noticia-2">Reddit adivina tu edad →</a>', pagina)
        self.assertIn('<span class="dia">Mar 8</span>', pagina)
        self.assertIn("Era Tim Teter, no Tom.", pagina)
        self.assertIn("<p>El martes, fallos.</p>", pagina)  # párrafos separados
        self.assertIn("Lo que queda abierto:</strong> La SEC.", pagina)
        self.assertEqual(pagina.count("Lo que queda abierto"), 1)  # el tema sin nada abierto no lo pone

    def test_canonical_descripcion_y_datos_estructurados(self):
        pagina = semana.pagina(self.guardar(), CFG)
        self.assertIn('<link rel="canonical" href="https://catodo.es/semana/2026-W50.html">', pagina)
        self.assertIn('<meta name="description" content="Nvidia pasó de no tener problemas', pagina)
        ld = json.loads(re.search(r'<script type="application/ld\+json">\n(.*?)\n</script>', pagina, re.S)
                        .group(1).replace("<\\/", "</"))
        self.assertEqual(ld["@type"], "Article")
        self.assertEqual(ld["datePublished"][:10], "2026-12-12")
        self.assertEqual([m["url"] for m in ld["mentions"]],
                         ["https://catodo.es/episodios/2026-12-07.html", "https://catodo.es/episodios/2026-12-08.html"])

    def test_paginas_portada_sitemap_y_vecinas(self):
        self.guardar(nombre="2026-W49")
        self.guardar()
        destino = Path(self.dir.name) / "docs"
        resumenes = semana.generar_paginas(destino, CFG)
        self.assertEqual([r["semana"] for r in resumenes], ["2026-W50", "2026-W49"])
        self.assertTrue((destino / "semana" / "2026-W50.html").exists())
        self.assertIn('href="/semana/2026-W49.html"', (destino / "semana" / "2026-W50.html").read_text(encoding="utf-8"))
        self.assertIn('href="/semana/2026-W50.html"', semana.bloque_portada(resumenes))
        self.assertIn("<loc>https://catodo.es/semana/2026-W50.html</loc><lastmod>2026-12-12</lastmod>",
                      feed.generar_sitemap([], CFG, resumenes))
        self.assertIn('class="portada-semana"', feed.generar_portada([], CFG, resumenes))

    def test_sin_resumenes_no_cambia_nada(self):
        self.assertEqual(semana.generar_paginas(Path(self.dir.name) / "docs", CFG), [])
        self.assertEqual(semana.bloque_portada([]), "")
        self.assertNotIn('class="portada-semana"', feed.generar_portada([], CFG))


class Redes(ConEpisodios):
    def datos(self):
        self.guardar()
        return redes.datos_semana("2026-W50")

    def test_una_etiqueta_por_tema_y_no_todas_de_la_primera_historia(self):
        self.assertEqual(redes.etiquetas_dia(self.datos(), 3), ["Nvidia", "NSA", "Reddit"])

    def test_textos(self):
        datos = self.datos()
        bluesky = redes.texto_bluesky_semana(datos)
        self.assertLessEqual(redes.graphemes(bluesky), 300)
        self.assertIn("• Nvidia y los chips", bluesky)
        self.assertIn("#tecnología", bluesky)
        self.assertIn("https://catodo.es/semana/2026-W50.html", redes.texto_threads_semana(datos))
        facebook = redes.texto_facebook_semana(datos)
        self.assertIn("https://catodo.es/semana/2026-W50.html", facebook)
        self.assertIn("#Nvidia #NSA #Reddit #tecnología #podcast", facebook)
        telegram = redes.texto_telegram_semana(datos)
        self.assertIn('<a href="https://catodo.es/semana/2026-W50.html">', telegram)
        self.assertIn("• Nvidia y los chips", telegram)
        self.assertTrue(telegram.endswith("#Nvidia #NSA #Reddit #tecnología #podcast"))

    def test_las_redes_de_la_semana_llevan_etiquetas(self):
        # La regla de siempre: toda red lleva etiquetas mientras las admita.
        for red in redes.REDES_SEMANA:
            self.assertIn(red, redes.ETIQUETAS_RED)
            self.assertEqual(set(redes.REDES_SEMANA), set(redes.PUBLICAR_SEMANA))

    def test_solo_las_activas_que_lo_admiten(self):
        with mock.patch.dict(redes.AJUSTES, {"activas": ["bluesky", "instagram", "youtube", "threads"]}):
            self.assertEqual(redes.activas_semana(), ["bluesky", "threads"])

    def test_no_repite_las_ya_publicadas(self):
        self.guardar()
        estado = {"redes": {"bluesky": {"url": "https://bsky.app/x"}}}
        publicar = mock.Mock(return_value={"id": "1", "url": "https://threads.net/x"})
        with mock.patch.dict(redes.AJUSTES, {"activas": ["bluesky", "threads"]}), \
                mock.patch.dict(redes.PUBLICAR_SEMANA, {"threads": publicar}), \
                mock.patch.object(redes, "esperar_web", return_value=None), \
                mock.patch.object(redes, "cliente_r2"), \
                mock.patch.object(redes, "leer_estado", return_value=estado), \
                mock.patch.object(redes, "guardar_estado") as guardar:
            resultados = redes.difundir_semana("2026-W50")
        self.assertEqual(list(resultados), ["threads"])
        self.assertEqual(guardar.call_args.args[2], "semana-2026-W50")

    def test_si_una_red_falla_las_demas_salen_y_quedan_apuntadas(self):
        # El reintento de ops (la respuesta sale con error) solo repite la que falló.
        self.guardar()
        estado = {}
        bien = mock.Mock(return_value={"id": "1", "url": "https://bsky.app/x"})
        mal = mock.Mock(side_effect=redes.ErrorRed("HTTP 500"))
        with mock.patch.dict(redes.AJUSTES, {"activas": ["threads", "bluesky"]}), \
                mock.patch.dict(redes.PUBLICAR_SEMANA, {"threads": mal, "bluesky": bien}), \
                mock.patch.object(redes, "esperar_web", return_value=None), \
                mock.patch.object(redes, "cliente_r2"), \
                mock.patch.object(redes, "leer_estado", return_value=estado), \
                mock.patch.object(redes, "guardar_estado"):
            resultados = redes.difundir_semana("2026-W50")
            self.assertEqual(resultados["threads"], {"error": "HTTP 500"})
            self.assertEqual(list(estado["redes"]), ["bluesky"])
            bien.reset_mock()
            mal.side_effect, mal.return_value = None, {"id": "2", "url": "https://threads.net/x"}
            resultados = redes.difundir_semana("2026-W50")
        bien.assert_not_called()
        self.assertEqual(list(resultados), ["threads"])
        self.assertEqual(set(estado["redes"]), {"bluesky", "threads"})

    def test_si_no_esta_en_la_web_falla(self):
        self.guardar()
        with mock.patch.dict(redes.AJUSTES, {"activas": ["bluesky"]}), \
                mock.patch.object(redes, "esperar_web", return_value="HTTP 404"), \
                mock.patch.object(redes, "cliente_r2") as r2:
            with self.assertRaises(SystemExit) as error:
                redes.difundir_semana("2026-W50")
        self.assertIn("aún no está en la web", str(error.exception.code))
        r2.assert_not_called()


class Ops(ConEpisodios):
    def setUp(self):
        super().setUp()
        self.nota = Path(self.dir.name) / "nota.md"
        self.hilo = Path(self.dir.name) / "hilo.json"
        self.entorno = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(self.entorno)))
        os.environ.update(OPS_REPLY_NOTE_FILE=str(self.nota), OPS_DECISION_JSON=str(self.hilo), OPS_DECISION_ID="d-1")

    def responder(self, opcion, titulo):
        self.hilo.write_text(json.dumps({"id": "d-1", "title": titulo}))
        os.environ["OPS_DECISION_OPTION"] = opcion
        ops.responder()
        return self.nota.read_text()

    def test_el_titulo_lleva_la_semana_y_no_parece_una_fecha(self):
        titulo = ops.titulo_semana("2026-W50")
        self.assertEqual(ops.semana_de_titulo(titulo), "2026-W50")
        self.assertIsNone(ops.fecha_de_titulo(titulo))
        self.assertIsNone(ops.semana_de_titulo(ops.titulo("2026-12-12")))

    def test_difundir_la_semana(self):
        with mock.patch.object(ops, "difundir_semana", return_value={"bluesky": {"url": "https://bsky.app/x"}}) as d:
            nota = self.responder(ops.OPCION_DIFUNDIR, ops.titulo_semana("2026-W50"))
        d.assert_called_once_with("2026-W50")
        self.assertIn("Resumen de la semana 2026-W50 difundido", nota)
        self.assertIn("- Bluesky: https://bsky.app/x", nota)

    def test_si_falla_una_red_la_respuesta_sale_con_error(self):
        # Para que ops avise de la respuesta fallida y la reintente: lo único que llega a Ulises.
        resultados = {"bluesky": {"url": "https://bsky.app/x"}, "telegram": {"error": "HTTP 502"}}
        with mock.patch.object(redes, "difundir_semana", return_value=resultados):
            with self.assertRaises(SystemExit) as error:
                self.responder(ops.OPCION_DIFUNDIR, ops.titulo_semana("2026-W50"))
        self.assertNotIn(error.exception.code, (0, None))
        self.assertIn("telegram: HTTP 502", error.exception.code)

    def test_no_difundir_la_semana(self):
        for opcion in (ops.OPCION_NO_DIFUNDIR, ops.OPCION_VISTO):
            with mock.patch.object(ops, "difundir_semana") as d:
                nota = self.responder(opcion, ops.titulo_semana("2026-W50"))
            d.assert_not_called()
            self.assertIn("Visto el resumen de la semana 2026-W50", nota)

    def aviso(self, activas):
        destino = Path(self.dir.name) / "decision.json"
        os.environ["OPS_DECISION_FILE"] = str(destino)
        with mock.patch.object(ops, "redes_semana", return_value=activas):
            ops.aviso_semana("2026-W50")
        return json.loads(destino.read_text(encoding="utf-8"))

    def test_aviso_que_se_difunde_solo(self):
        datos = self.guardar()
        aviso = self.aviso(["bluesky", "threads"])
        decision = aviso["decision"]
        self.assertEqual(decision["title"], "Cátodo semana 2026-W50: publicado")
        self.assertEqual([o["key"] for o in decision["options"]], [ops.OPCION_DIFUNDIR, ops.OPCION_NO_DIFUNDIR])
        self.assertEqual([o["label"] for o in decision["options"]], ["Difundir en redes", "No difundir"])
        self.assertEqual(decision["defaultOption"], ops.OPCION_NO_DIFUNDIR)
        self.assertEqual(decision["autoOption"], ops.OPCION_DIFUNDIR)  # ops la aplica sin avisar (ops#166)
        self.assertIn("https://catodo.es/semana/2026-W50.html", aviso["message"])
        self.assertIn(datos["titulo"], aviso["message"])
        self.assertIn("se difunde solo en Bluesky, Threads", aviso["message"])
        self.assertNotIn("«No difundir»", aviso["message"])  # ya no pide elegir

    def test_aviso_sin_redes_activas_solo_visto(self):
        self.guardar()
        decision = self.aviso([])["decision"]
        self.assertEqual(decision["options"], [{"key": ops.OPCION_VISTO, "label": "Visto"}])
        self.assertNotIn("autoOption", decision)  # ops no lo abre: un aviso sin nada que decidir

    def test_aviso_sin_poder_leer_las_redes_se_intenta_igual(self):
        # Si no se pueden leer, la respuesta lo intenta y, si falla, ops avisa: no se queda sin difundir callando.
        self.guardar()
        aviso = self.aviso(None)
        self.assertEqual(aviso["decision"]["autoOption"], ops.OPCION_DIFUNDIR)
        self.assertIn("No se han podido leer las redes activas", aviso["message"])

if __name__ == "__main__":
    unittest.main()
