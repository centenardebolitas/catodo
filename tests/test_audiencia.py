"""Pruebas del informe de audiencia (src/audiencia.py): python -m unittest discover -s tests"""

import json
import os
import re
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import audiencia  # noqa: E402
import ops  # noqa: E402

CLAVE = "episodios/catodo-2026-12-08-abcd1234.mp3"
PUB = {"fecha": "2026-12-08", "numero": 12, "url_audio": f"https://audio.catodo.es/{CLAVE}",
       "bytes": 6_000_000, "duracion_s": 600.0}
APPS = [("Apple Podcasts", re.compile(r"^Podcasts/")), ("Pocket Casts", re.compile(r"^Pocket Casts"))]
ROBOTS = [("Spotify cache service", re.compile(r"^Spotify/1\.0$")), ("Apple Podcasts (Watch)", re.compile(r"^atc/"))]


def fila(dia="2026-12-09", huella="h1", ua="Podcasts/1.0", inicio=0, fin=5_999_999, asn=3352, clave=CLAVE, pais="ES"):
    return {"dia": dia, "clave": clave, "ua": ua, "huella": huella, "pais": pais, "inicio": inicio, "fin": fin,
            "asn": asn, "muestra": 1}


class Fechas(unittest.TestCase):
    def test_semanas(self):
        self.assertEqual(audiencia.semana_iso(date(2026, 12, 14)), "2026-W51")
        self.assertEqual(audiencia.limites_semana("2026-W50"), (date(2026, 12, 7), date(2026, 12, 13)))
        self.assertEqual(audiencia.semana_pasada(date(2026, 12, 14)), "2026-W50")
        self.assertEqual(audiencia.semana_pasada(date(2027, 1, 4)), "2026-W53")

    def test_meses(self):
        self.assertEqual(audiencia.mes_anterior(date(2027, 1, 4)), "2026-12")
        self.assertEqual(audiencia.nombre_mes("2026-11"), "noviembre de 2026")
        self.assertTrue(audiencia.es_primer_lunes(date(2027, 1, 4)))
        self.assertFalse(audiencia.es_primer_lunes(date(2026, 12, 14)))
        self.assertFalse(audiencia.es_primer_lunes(date(2026, 12, 1)))  # martes


class Iab(unittest.TestCase):
    def test_id3(self):
        self.assertEqual(audiencia.tamano_id3(b"ID3\x04\x00\x00\x00\x00\x02\x01"), 10 + 257)
        self.assertEqual(audiencia.tamano_id3(b"\xff\xfb\x90\x00" + b"\x00" * 6), 0)

    def test_minimo_es_id3_mas_un_minuto(self):
        self.assertEqual(audiencia.minimo_bytes(PUB, 1000), 1000 + 600_000)
        self.assertEqual(audiencia.minimo_bytes({**PUB, "bytes": 100, "duracion_s": 30}, 0), 100)

    def test_cubiertos_junta_rangos_solapados(self):
        self.assertEqual(audiencia.cubiertos([(0, 99), (50, 149), (300, 399), (320, 330)]), 250)
        self.assertEqual(audiencia.cubiertos([]), 0)

    def contar(self, filas, **kw):
        return audiencia.contar(filas, {CLAVE: 601_000}, ROBOTS, APPS, kw.get("asn", [16509]))

    def test_una_por_huella_episodio_y_dia(self):
        d = self.contar([fila(), fila(), fila(dia="2026-12-10"), fila(huella="h2")])
        self.assertEqual(len(d), 3)
        self.assertEqual(d[0]["app"], "Apple Podcasts")

    def test_rangos_parciales_cuentan_si_suman_el_minuto(self):
        self.assertEqual(self.contar([fila(inicio=0, fin=1)]), [])  # bytes=0-1, la sonda típica
        self.assertEqual(self.contar([fila(inicio=0, fin=300_000)]), [])
        self.assertEqual(len(self.contar([fila(inicio=0, fin=300_000), fila(inicio=300_001, fin=700_000)])), 1)

    def test_fuera_robots_centros_de_datos_y_reloj(self):
        filas = [fila(ua="Spotify/1.0"), fila(ua="atc/1.0 watchOS/10"), fila(ua=""), fila(asn=16509),
                 fila(clave="episodios/otra.mp3"), fila(inicio=-1, fin=-1)]
        self.assertEqual(self.contar(filas), [])

    def test_sin_lista_de_opawg_filtra_lo_basico(self):
        d = audiencia.contar([fila(ua="Googlebot/2.1"), fila(ua="python-requests/2"), fila(huella="h3")],
                             {CLAVE: 1}, None, APPS)
        self.assertEqual(len(d), 1)

    def test_resumen(self):
        pubs = {CLAVE: PUB, "episodios/catodo-2026-12-18-ffff.mp3": {**PUB, "fecha": "2026-12-18", "numero": 14}}
        descargas = [{"dia": "2026-12-08", "clave": CLAVE, "app": "Apple Podcasts", "pais": "ES", "peso": 1},
                     {"dia": "2026-12-14", "clave": CLAVE, "app": "Pocket Casts", "pais": "MX", "peso": 1},
                     {"dia": "2026-12-15", "clave": CLAVE, "app": "Pocket Casts", "pais": "ES", "peso": 1},
                     {"dia": "2026-12-18", "clave": "episodios/catodo-2026-12-18-ffff.mp3", "app": "Otras", "pais": "ES",
                      "peso": 1}]
        r = audiencia.resumen_descargas(descargas, pubs, date(2026, 12, 14), date(2026, 12, 20))
        self.assertEqual(r["total"], 3)
        self.assertEqual(r["por_app"]["Pocket Casts"], 2)
        ep = {e["fecha"]: e for e in r["por_episodio"]}
        self.assertEqual(ep["2026-12-08"]["a_7_dias"], 2)  # el 15 ya no entra: son sus 7 primeros días
        self.assertTrue(ep["2026-12-08"]["completo"])
        self.assertEqual(ep["2026-12-18"]["a_7_dias"], 1)
        self.assertFalse(ep["2026-12-18"]["completo"])
        self.assertEqual(r["por_episodio_30"], [])  # ninguno cumple 30 días esa semana

    def test_a_30_dias_los_que_los_cumplen_esa_semana(self):
        def uno(dia):
            return {"dia": dia, "clave": CLAVE, "app": "Otras", "pais": "ES", "peso": 1}
        # Publicado el 8 de diciembre: su día 30 es el 6 de enero (semana del 4 al 10).
        descargas = [uno("2026-12-07"), uno("2026-12-08"), uno("2027-01-06"), uno("2027-01-07")]
        r = audiencia.resumen_descargas(descargas, {CLAVE: PUB}, date(2027, 1, 4), date(2027, 1, 10))
        self.assertEqual(r["por_episodio_30"],
                         [{"fecha": "2026-12-08", "numero": PUB["numero"], "a_30_dias": 2, "completo": True}])
        self.assertEqual(r["por_episodio"], [])

    def test_cada_episodio_una_sola_vez_a_30_dias(self):
        lunes = date(2026, 12, 14)
        for resto in range(7):  # publicado cualquier día de la semana
            pub = {**PUB, "fecha": date(2026, 12, 7 + resto).isoformat()}
            veces = [s for s in range(8) if audiencia.resumen_descargas(
                [], {CLAVE: pub}, lunes + timedelta(days=7 * s), lunes + timedelta(days=7 * s + 6))["por_episodio_30"]]
            self.assertEqual(len(veces), 1, pub["fecha"])


class Ediciones(unittest.TestCase):
    """Las descargas de Cathode (en/episodios/cathode-…) se cuentan igual que las de Cátodo, pero aparte."""

    CLAVE_EN = "en/episodios/cathode-2026-12-08-9098e8b6.mp3"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        raiz = Path(self.tmp.name)
        for carpeta, pub in ((raiz / "2026-12-08", PUB),
                             (raiz / "2026-12-08" / "en", {**PUB, "url_audio": f"https://audio.catodo.es/{self.CLAVE_EN}"})):
            carpeta.mkdir(parents=True, exist_ok=True)
            (carpeta / "publicacion.json").write_text(json.dumps(pub), encoding="utf-8")
        parche = mock.patch.object(audiencia, "EPISODIOS", raiz)
        parche.start()
        self.addCleanup(parche.stop)

    def test_episodios_de_cada_edicion(self):
        self.assertEqual(list(audiencia.episodios()), [CLAVE])
        self.assertEqual(list(audiencia.episodios("en")), [self.CLAVE_EN])

    def test_descargas_de_cathode_aparte(self):
        filas = [fila(), fila(huella="h2"), fila(huella="h3", clave=self.CLAVE_EN, pais="NL")]
        with mock.patch.object(audiencia, "filas_contador", return_value=filas), \
                mock.patch.object(audiencia, "leer_id3", side_effect=lambda env, claves: {c: 0 for c in claves}), \
                mock.patch.object(audiencia, "listas_opawg", return_value=(ROBOTS, APPS)):
            d = audiencia.descargas({}, date(2026, 12, 7), date(2026, 12, 13))
        self.assertEqual(d["total"], 2)  # las de Cathode no se suman
        en = d["ediciones"]["en"]
        self.assertEqual((en["titulo"], en["total"], en["por_pais"]), ("Cathode", 1, {"NL": 1}))
        self.assertEqual(en["por_episodio"][0]["a_7_dias"], 1)

    def test_el_informe_las_saca_aparte(self):
        datos = {**DATOS, "generado": "2026-12-21T07:00:00+00:00",
                 "descargas": {**DATOS["descargas"], "ediciones": {"en": {
                     "titulo": "Cathode", "total": 12, "por_app": {"Apple Podcasts": 12}, "por_pais": {"GB": 9, "NL": 3},
                     "por_episodio": [{"fecha": "2026-12-18", "numero": 19, "a_7_dias": 12, "completo": False}]}}}}
        anterior = {"descargas": {"total": 100, "ediciones": {"en": {"total": 6}}}}
        texto = audiencia.texto_informe(datos, anterior)
        self.assertIn("### Descargas: 150 (+50 % frente a la anterior)", texto)
        self.assertIn("### Descargas de Cathode: 12 (+100 % frente a la anterior)", texto)
        self.assertIn("| nº 19 | vie 18/12 | 12 | cuenta hasta el 24/12 |", texto)
        self.assertIn("| GB | 9 | 75 % |", texto)
        # La nota de IAB, una sola vez y al final de las descargas.
        self.assertEqual(texto.count("Según IAB v2.3"), 1)
        self.assertLess(texto.index("Descargas de Cathode"), texto.index("Según IAB v2.3"))

    def test_sin_episodios_en_ingles_no_hay_seccion(self):
        texto = audiencia.texto_informe({**DATOS, "generado": "2026-12-21T07:00:00+00:00"})
        self.assertNotIn("Cathode", texto)


class Cifras(unittest.TestCase):
    def test_leer_cifras(self):
        self.assertEqual(audiencia.leer_cifras("Spotify 120, apple: 1.080 y Amazon 4"),
                         {"spotify": 120, "apple": 1080, "amazon": 4})
        self.assertEqual(audiencia.leer_cifras("Spotify 12"), {"spotify": 12})
        self.assertEqual(audiencia.leer_cifras("visto"), {})

    def test_apuntar_cifras(self):
        guardado = {}
        with mock.patch.object(audiencia, "leer_json_r2", return_value={"2026-10": {"spotify": 1}}), \
             mock.patch.object(audiencia, "guardar_json_r2", side_effect=lambda env, clave, datos: guardado.update(
                 {clave: datos})):
            nota = audiencia.apuntar_cifras({}, "Spotify 120, Apple 80", "2026-11")
        datos = guardado["metricas/plataformas.json"]
        self.assertEqual(datos["2026-10"], {"spotify": 1})
        self.assertEqual(datos["2026-11"]["spotify"], 120)
        self.assertIn("noviembre de 2026", nota)
        self.assertIn("Sin cifra de Amazon Music", nota)

    def test_sin_cifras_no_guarda(self):
        with mock.patch.object(audiencia, "guardar_json_r2") as guardar:
            nota = audiencia.apuntar_cifras({}, "hola", "2026-11")
        guardar.assert_not_called()
        self.assertIn("No he guardado nada", nota)


DATOS = {
    "semana": "2026-W51", "desde": "2026-12-14", "hasta": "2026-12-20", "errores": {"web": "HTTP 403"},
    "descargas": {"total": 150, "por_app": {"Apple Podcasts": 100, "Pocket Casts": 50}, "por_pais": {"ES": 120},
                  "por_episodio": [{"fecha": "2026-12-14", "numero": 13, "a_7_dias": 40, "completo": True},
                                   {"fecha": "2026-12-18", "numero": 17, "a_7_dias": 20, "completo": False}]},
    "youtube": {"por_tipo": {"video_on_demand": {"views": 300, "engagedViews": 200, "estimatedMinutesWatched": 1500,
                                                 "subscribersGained": 5, "subscribersLost": 1},
                             "shorts": {"views": 2000, "subscribersGained": 2, "subscribersLost": 0}},
                "suscriptores": 120},
    "instagram": {"metricas": {"postCount": 5, "views": 900, "reach": 700, "reactions": 30, "comments": 0}},
    "bluesky": {"posts": 5, "interacciones": {"likeCount": 7, "repostCount": 2, "replyCount": 1}, "seguidores": 40},
}


class Informe(unittest.TestCase):
    def test_texto(self):
        texto = audiencia.texto_informe({**DATOS, "generado": "2026-12-21T07:00:00+00:00"}, {"descargas": {"total": 100}})
        self.assertIn("## La semana en cifras (14 de diciembre al 20 de diciembre)", texto)
        self.assertIn("### Descargas: 150 (+50 % frente a la anterior)", texto)
        self.assertIn("No incluye Spotify", texto)
        # El más reciente primero; el que aún no ha cumplido 7 días lo dice.
        self.assertIn("| nº 17 | vie 18/12 | 20 | cuenta hasta el 24/12 |\n| nº 13 | lun 14/12 | 40 |  |", texto)
        self.assertIn("| Apple Podcasts | 100 | 67 % |", texto)
        self.assertIn("| ES | 120 | 80 % |", texto)
        self.assertIn("| YouTube | – | 300 episodios (200 comprometidas), 2.000 Shorts | – | – | "
                      "1.500 min vistos de episodios | 120 (+6) |", texto)
        self.assertIn("| Instagram | 5 Reels | 900 | 700 | 30 | – | – |", texto)
        self.assertIn("| Bluesky | 5 posts | – | – | 7 | 2 reposts, 1 respuesta | 40 |", texto)
        self.assertIn("### Sin datos\n\n- **Web:** HTTP 403", texto)

    def test_tabla_a_30_dias(self):
        d = {**DATOS["descargas"], "contador_desde": "2026-12-15", "por_episodio_30": [
            {"fecha": "2026-12-14", "numero": 15, "a_30_dias": 60, "completo": True},
            {"fecha": "2026-12-15", "numero": 16, "a_30_dias": 75, "completo": True}]}
        datos = {**DATOS, "desde": "2027-01-11", "hasta": "2027-01-17", "descargas": d}
        texto = audiencia.texto_informe({**datos, "generado": "2027-01-18T07:00:00+00:00"})
        self.assertIn("| Episodio | Publicado | Descargas en sus 30 primeros días | Nota |\n| --- | --- | --- | --- |\n"
                      "| nº 16 | mar 15/12 | 75 |  |\n| nº 15 | lun 14/12 | 60 | medido desde el 15/12 |", texto)
        # A media semana, la ventana que no se ha cerrado lo dice.
        texto = audiencia.texto_informe({**datos, "generado": "2027-01-13T07:00:00+00:00"}, en_curso=True)
        self.assertIn("| nº 16 | mar 15/12 | 75 | cuenta hasta el 13/01 |", texto)
        # Las semanas guardadas antes de tener esta cifra siguen saliendo.
        self.assertNotIn("30 primeros días", audiencia.texto_informe(DATOS))

    def test_tabla_escapa_las_barras(self):
        self.assertEqual(audiencia.tabla(["A"], [["x|y"]])[-1], "| x\\|y |")

    def test_episodios_de_antes_del_contador(self):
        d = {"contador_desde": "2026-12-15", "por_episodio": [
            {"fecha": "2026-12-07", "numero": 10, "a_7_dias": 0, "completo": True},
            {"fecha": "2026-12-11", "numero": 14, "a_7_dias": 1, "completo": True},
            {"fecha": "2026-12-15", "numero": 16, "a_7_dias": 8, "completo": False}]}
        filas = audiencia.filas_episodios(d, date(2026, 12, 20), date(2026, 12, 19))
        self.assertEqual(filas, [
            ["nº 16", "mar 15/12", "8", "cuenta hasta el 21/12"],
            ["nº 14", "vie 11/12", "1", "medido desde el 15/12"],
            ["nº 10", "lun 07/12", "–", "sin medir"]])

    def test_medido_desde(self):
        self.assertEqual(audiencia.medido_desde(date(2026, 12, 7), "2026-12-15"), "2026-12-15")
        self.assertIsNone(audiencia.medido_desde(date(2026, 12, 15), "2026-12-15"))
        self.assertIsNone(audiencia.medido_desde(date(2026, 12, 21), "2026-12-15"))
        with mock.patch.dict(audiencia.AJUSTES, {"medido_desde": ""}):
            self.assertIsNone(audiencia.medido_desde(date(2026, 12, 7)))
        self.assertEqual(audiencia.medido_desde(date(2026, 12, 7)), "2026-12-15")  # el de settings.yaml

    def test_semana_sin_medir(self):
        datos = {"semana": "2026-W50", "desde": "2026-12-07", "hasta": "2026-12-13", "errores": {},
                 "descargas": {"total": 0, "contador_desde": "2026-12-15", "por_app": {}, "por_pais": {},
                               "por_episodio": [{"fecha": "2026-12-07", "numero": 10, "a_7_dias": 0, "completo": True}]},
                 "web": {"medido_desde": "2026-12-15", "visitas": 0, "paginas_vistas": 0, "paginas": [], "referentes": []}}
        texto = audiencia.texto_informe(datos)
        self.assertIn("### Descargas: sin medir. El contador empezó el 15/12.", texto)
        self.assertIn("### Web: sin medir. La analítica empezó el 15/12.", texto)
        self.assertNotIn("| Episodio |", texto)
        self.assertNotIn("Según IAB", texto)

    def test_semana_medida_a_medias(self):
        datos = {**DATOS, "errores": {}, "descargas": {**DATOS["descargas"], "contador_desde": "2026-12-15"},
                 "web": {"medido_desde": "2026-12-15", "visitas": 40, "paginas_vistas": 103, "paginas": [], "referentes": []}}
        texto = audiencia.texto_informe(datos, en_curso=True)
        self.assertIn("### Descargas: 150 (desde el 15/12)\n", texto)
        self.assertIn("### Web: 40 visitas, 103 páginas vistas (desde el 15/12)", texto)

    def test_api_de_google_desactivada(self):
        r = mock.Mock(status_code=403, content=b"x")
        r.json.return_value = {"error": {"code": 403, "message": "YouTube Analytics API has not been used...", "details": [
            {"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "SERVICE_DISABLED", "metadata": {
                "consumer": "projects/983488745876", "service": "youtubeanalytics.googleapis.com",
                "serviceTitle": "YouTube Analytics API",
                "activationUrl": "https://console.developers.google.com/apis/api/youtubeanalytics.googleapis.com/overview?project=983488745876"}}]}}
        with mock.patch.object(audiencia.requests, "request", return_value=r):
            with self.assertRaises(audiencia.ErrorFuente) as error:
                audiencia.pedir("GET", "https://youtubeanalytics.googleapis.com/v2/reports?ids=x")
        self.assertEqual(str(error.exception),
                         "GET https://youtubeanalytics.googleapis.com/v2/reports: HTTP 403: YouTube Analytics API "
                         "desactivada en el proyecto 983488745876 de Google Cloud; se activa en "
                         "https://console.developers.google.com/apis/api/youtubeanalytics.googleapis.com/overview?project=983488745876")
        self.assertLess(len(str(error.exception)), 300)

    def test_otros_errores_en_una_linea(self):
        r = mock.Mock(status_code=400, content=b"x")
        r.json.return_value = {"error": "invalid_grant", "error_description": "Token has been expired or revoked."}
        self.assertEqual(audiencia.motivo_error(r), "invalid_grant: Token has been expired or revoked.")
        r.json.return_value = {"error": {"code": 500, "message": "Algo\n  ha fallado"}}
        self.assertEqual(audiencia.motivo_error(r), "Algo ha fallado")
        r.json.side_effect = ValueError
        r.text = "<html>\n502 Bad Gateway\n</html>"
        self.assertEqual(audiencia.motivo_error(r), "<html> 502 Bad Gateway </html>")

    def test_una_fuente_rota_no_tumba_las_demas(self):
        fuentes = {"descargas": mock.Mock(side_effect=audiencia.ErrorFuente("faltan CLOUDFLARE_ANALYTICS_TOKEN")),
                   "bluesky": mock.Mock(return_value={"posts": 0, "interacciones": {}, "seguidores": 1})}
        with mock.patch.dict(audiencia.FUENTES, fuentes, clear=True):
            datos = audiencia.recoger("2026-W51", env={})
        self.assertIn("CLOUDFLARE", datos["errores"]["descargas"])
        self.assertEqual(datos["bluesky"]["seguidores"], 1)

    def test_seccion_del_episodio_solo_pide_cifras_el_primer_lunes(self):
        with mock.patch.object(audiencia, "informe_semana") as inf:
            self.assertEqual(audiencia.seccion_aviso("2026-12-15"), ("", False))
            self.assertEqual(audiencia.seccion_aviso("2026-12-14"), ("", False))
            texto, libre = audiencia.seccion_aviso("2027-01-04")
            self.assertTrue(libre)
            self.assertIn("Cifras de diciembre de 2026", texto)
            inf.assert_not_called()

    def test_semana_en_curso_sin_comparar(self):
        texto = audiencia.texto_informe(DATOS, {"descargas": {"total": 100}}, en_curso=True)
        self.assertIn("## Esta semana, hasta hoy (desde el lunes 14 de diciembre)", texto)
        self.assertIn("### Descargas: 150\n", texto)


class TrabajoOps(unittest.TestCase):
    def correr(self, hoy, avisado=None, falla_guardar=False):
        guardado = {}

        def guardar(env, clave, datos):
            if falla_guardar:
                raise RuntimeError("R2 caído")
            guardado[clave] = datos

        with mock.patch.dict(audiencia.FUENTES, {"bluesky": mock.Mock(
                return_value={"posts": 1, "interacciones": {}, "seguidores": 3})}, clear=True), \
                mock.patch.object(audiencia, "leer_json_r2", return_value=None), \
                mock.patch.object(audiencia, "guardar_json_r2", side_effect=guardar):
            texto, aviso, ok = audiencia.trabajo_ops(env={}, hoy=hoy, avisado=avisado)
        return texto, aviso, ok, guardado

    def test_el_lunes_avisa_con_la_semana_pasada_entera(self):
        texto, aviso, ok, guardado = self.correr(date(2026, 12, 21))
        self.assertTrue(ok)
        self.assertEqual(list(guardado), ["metricas/2026-W51.json"])
        self.assertNotIn("Esta semana", texto)
        self.assertIn("## La semana en cifras (14 de diciembre al 20 de diciembre)", texto)
        self.assertEqual(aviso["decision"]["title"], "Cátodo: la semana en cifras (2026-W51)")
        self.assertEqual(aviso["decision"]["defaultOption"], "visto")
        self.assertEqual(aviso["message"], texto)

    def test_los_demas_dias_avisa_con_la_semana_en_curso(self):
        texto, aviso, ok, guardado = self.correr(date(2026, 12, 23))
        self.assertTrue(ok)
        self.assertEqual(list(guardado), ["metricas/2026-W51.json"])  # la pasada, cada día más completa
        self.assertLess(texto.index("## Esta semana, hasta hoy (desde el lunes 21 de diciembre)"),
                        texto.index("## La semana en cifras (14 de diciembre al 20 de diciembre)"))
        self.assertEqual(aviso["decision"]["title"], "Cátodo: la semana, hasta el 23 de diciembre")
        self.assertTrue(aviso["message"].startswith("## Esta semana, hasta hoy"))
        self.assertNotIn("## La semana en cifras", aviso["message"])

    def test_un_aviso_al_dia(self):
        _, aviso, ok, _ = self.correr(date(2026, 12, 23), avisado="2026-12-23")
        self.assertTrue(ok)
        self.assertIsNone(aviso)
        _, aviso, _, _ = self.correr(date(2026, 12, 23), avisado="2026-12-22")
        self.assertIsNotNone(aviso)

    def test_si_no_puede_guardar_no_avisa_y_falla(self):
        texto, aviso, ok, _ = self.correr(date(2026, 12, 21), falla_guardar=True)
        self.assertFalse(ok)
        self.assertIsNone(aviso)
        self.assertIn("- **Histórico (R2):** R2 caído", texto)


class EnOps(unittest.TestCase):
    def test_con_informe_recorta_el_informe(self):
        self.assertEqual(ops.con_informe("cuerpo", ""), "cuerpo")
        largo = ops.con_informe("cuerpo", "x" * 20_000)
        self.assertLessEqual(len(largo), ops.MAX_CUERPO)
        self.assertTrue(largo.startswith("cuerpo"))

    def test_si_la_peticion_falla_el_aviso_sale(self):
        with mock.patch.object(audiencia, "seccion_aviso", side_effect=RuntimeError("roto")):
            texto, libre = ops.informe_audiencia("2027-01-04")
        self.assertIn("no ha salido la petición (roto)", texto)
        self.assertFalse(libre)

    def responder(self, hilo, opcion=None, texto=None):
        with tempfile.TemporaryDirectory() as tmp:
            hilo_ruta, nota_ruta = Path(tmp) / "hilo.json", Path(tmp) / "nota.txt"
            hilo_ruta.write_text(json.dumps(hilo), encoding="utf-8")
            entorno = {"OPS_DECISION_JSON": str(hilo_ruta), "OPS_REPLY_NOTE_FILE": str(nota_ruta)}
            if opcion:
                entorno["OPS_DECISION_OPTION"] = opcion
            if texto:
                entorno["OPS_DECISION_TEXT"] = texto
            with mock.patch.dict(os.environ, entorno), mock.patch.object(ops, "cargar_env", return_value={}), \
                 mock.patch.object(ops, "corregir") as corregir, \
                 mock.patch.object(audiencia, "apuntar_cifras", return_value="Apuntadas.") as apuntar:
                ops.responder()
            return (nota_ruta.read_text(encoding="utf-8") if nota_ruta.exists() else ""), corregir, apuntar

    def test_texto_al_aviso_publicado_son_cifras(self):
        nota, corregir, apuntar = self.responder({"title": "Cátodo 2027-01-04: publicado"}, texto="Spotify 120")
        self.assertEqual(nota, "Apuntadas.")
        apuntar.assert_called_once_with({}, "Spotify 120", "2026-12")
        corregir.assert_not_called()

    def test_texto_al_aviso_de_revision_sigue_siendo_un_comentario(self):
        _, corregir, apuntar = self.responder({"title": ops.titulo("2027-01-04")}, texto="cambia la noticia 2")
        corregir.assert_called_once()
        apuntar.assert_not_called()

    def test_cifras_junto_a_visto(self):
        hilo = {"title": "Cátodo 2027-01-04: publicado",
                "messages": [{"author": "user", "optionKey": "visto", "body": "Spotify 120, Apple 80"}]}
        nota, _, apuntar = self.responder(hilo, opcion="visto")
        self.assertEqual(nota, "Visto el episodio del 2027-01-04.\n\nApuntadas.")
        apuntar.assert_called_once()

    def test_visto_sin_texto_no_apunta(self):
        nota, _, apuntar = self.responder({"title": "Cátodo 2026-12-14: publicado"}, opcion="visto")
        self.assertEqual(nota, "Visto el episodio del 2026-12-14.")
        apuntar.assert_not_called()


if __name__ == "__main__":
    unittest.main()
