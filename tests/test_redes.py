"""Pruebas de la difusión en redes (src/difusion.py y src/redes.py): python -m unittest discover -s tests"""

import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import difusion  # noqa: E402
import ops  # noqa: E402
import redes  # noqa: E402

CAPITULOS = [{"startTime": 0, "title": "Apertura"},
             {"startTime": 23.6, "title": "Huang pide perdón y le espera Washington"},
             {"startTime": 164.7, "title": "Veredicto contra Huawei en Estados Unidos, que recurrirá"},
             {"startTime": 252.1, "title": "Tidal echa la música hecha solo con IA"},
             {"startTime": 592.6, "title": "Cierre"}]
DATOS = {"fecha": "2026-11-25", "titulo": "Huang pide perdón, Tidal veta la música hecha con IA y Microsoft en código rojo",
         "capitulos": CAPITULOS,
         "publicacion": {"numero": 2, "url_audio": "https://audio.catodo.es/e.mp3",
                         "url_portada_web": "https://audio.catodo.es/p.jpg"}}
TEMAS = [["Jensen Huang", "Nvidia", "controles de exportación de chips"],
         [".NET Framework", "Kimi K3.1 Pro", "Huawei"],
         ["Tidal", "música generada con IA"],
         ["ciberataque a Canadá", "cifrado poscuántico"],
         ["Nvidia", "Megaspeed"]]
CON_TEMAS = {**DATOS, "temas": TEMAS}


class Subtitulos(unittest.TestCase):
    def test_frases_y_trozos(self):
        texto = "¿Te acuerdas de lo de Jensen Huang? Ayer te contaba que volvía.\n\nPues *su vuelta* no es tranquila."
        self.assertEqual(difusion.frases(texto), ["¿Te acuerdas de lo de Jensen Huang?", "Ayer te contaba que volvía.",
                                                  "Pues su vuelta no es tranquila."])
        larga = "Según el New York Times y TechCrunch, en su primera reunión con toda la plantilla desde que volvió, Huang pidió perdón."
        partes = difusion.trozos(larga)
        self.assertEqual(" ".join(partes), larga)
        self.assertTrue(all(len(p.split()) <= difusion.PALABRAS_SUBTITULO + 2 for p in partes))

    def test_los_cortes_van_a_las_pausas_cercanas(self):
        tiempos = difusion.repartir(["aaaa", "aaaa"], 0, 10, pausas=[5.8, 9.5])
        self.assertEqual(tiempos, [(0, 5.8), (5.8, 10)])
        lejos = difusion.repartir(["aaaa", "aaaa"], 0, 10, pausas=[8.0])
        self.assertEqual(lejos, [(0, 5.0), (5.0, 10)])

    def test_la_voz_y_el_cierre_caben_en_un_reel_de_60_s(self):
        texto = " ".join(f"Frase número {i} con unas cuantas palabras más." for i in range(40))
        plan = difusion.plan_clip(texto, 100.0, 400.0, [], difusion.CLIP_MAX_S - difusion.CIERRE_S)
        self.assertLessEqual(plan[-1][2] + 0.6 + difusion.CIERRE_S, 60)

    def test_textos_y_onda_dentro_de_la_zona_segura(self):
        x0, y0, x1, y1 = difusion.ZONA_SEGURA
        self.assertGreaterEqual(difusion.DATO_Y, y0)
        self.assertLessEqual(difusion.TITULO_Y + difusion.LINEAS_TEXTO * round(difusion.TITULO_TAM * 1.2), difusion.ONDA_Y)
        self.assertLessEqual(difusion.ONDA_Y + difusion.ONDA_ALTO, difusion.SUBTITULO_Y)
        self.assertLessEqual(difusion.SUBTITULO_Y + difusion.LINEAS_TEXTO * round(difusion.SUBTITULO_TAM * 1.2), y1)

    def test_la_portada_del_clip_a_todo_el_ancho_util_sin_pisar_el_texto(self):
        x0, _, x1, _ = difusion.ZONA_SEGURA
        self.assertEqual(difusion.PORTADA_LADO, x1 - x0)
        self.assertGreaterEqual(difusion.PORTADA_Y, 0)
        self.assertLessEqual(difusion.PORTADA_Y + difusion.PORTADA_LADO, difusion.DATO_Y)

    def test_el_clip_acaba_en_una_frase_y_no_se_pasa(self):
        texto = " ".join(f"Frase número {i} con unas cuantas palabras más." for i in range(40))
        plan = difusion.plan_clip(texto, 100.0, 400.0, pausas=[])
        self.assertLessEqual(plan[-1][2], difusion.CLIP_MAX_S + 0.01)
        self.assertGreaterEqual(plan[-1][2], difusion.CLIP_MIN_S)
        self.assertTrue(plan[-1][0].endswith("."))
        self.assertEqual(plan[0][1], 0)

    def test_la_voz_acaba_antes_del_bzz(self):
        with mock.patch.object(difusion.mix, "duracion", return_value=0.4):
            fin = difusion.fin_de_voz(CAPITULOS, 1, 635.5, noticia=True)
        esperado = 164.7 - (difusion.mix.PAUSA_ANTES_SEPARADOR_S + 0.4 + difusion.mix.PAUSA_TRAS_SEPARADOR_S)
        self.assertAlmostEqual(fin, esperado)
        self.assertEqual(difusion.fin_de_voz(CAPITULOS, 4, 635.5), 635.5)


class Textos(unittest.TestCase):
    def test_bluesky_cabe_en_300(self):
        datos = {**DATOS, "capitulos": CAPITULOS + [{"startTime": 600 + i, "title": "x" * 80} for i in range(5)]}
        texto = redes.texto_bluesky(datos)
        self.assertLessEqual(redes.graphemes(texto), 300)
        self.assertTrue(texto.startswith(DATOS["titulo"]))
        self.assertNotIn("Apertura", texto)

    def test_textos_con_enlace_y_aviso_de_ia(self):
        self.assertIn("https://catodo.es/episodios/2026-11-25.html", redes.texto_threads(DATOS))
        self.assertLessEqual(len(redes.texto_threads(DATOS)), 500)
        self.assertIn("IA", redes.texto_instagram(DATOS))
        self.assertIn("• Tidal echa la música hecha solo con IA", redes.texto_facebook(DATOS))

    def test_etiqueta_de_un_tema(self):
        self.assertEqual(redes.etiqueta("Nvidia"), "Nvidia")
        self.assertEqual(redes.etiqueta("Dario Amodei"), "DarioAmodei")
        self.assertEqual(redes.etiqueta("iPhone Duo"), "iPhoneDuo")
        self.assertEqual(redes.etiqueta("cifrado poscuántico"), "CifradoPoscuántico")
        self.assertEqual(redes.etiqueta("bitcoin"), "bitcoin")
        for malo in (".NET Framework", "Kimi K3.1 Pro", "controles de exportación de chips",
                     "Apple Pencil y la norma", "Comité Internacionalizador", "Sixty-Minutes", ""):
            self.assertIsNone(redes.etiqueta(malo), malo)

    def test_etiquetas_del_dia_una_por_noticia_sin_repetir(self):
        self.assertEqual(redes.etiquetas_dia(CON_TEMAS, 5), ["JensenHuang", "Huawei", "Tidal", "CifradoPoscuántico",
                                                            "Nvidia"])
        self.assertEqual(redes.etiquetas_dia(CON_TEMAS, 2), ["JensenHuang", "Huawei"])
        repetidas = {**DATOS, "temas": [["Apple"], ["apple", "Siri"], ["Tecnología", "Podcast"]]}
        self.assertEqual(redes.etiquetas_dia(repetidas, 5), ["Apple", "Siri"])
        self.assertEqual(redes.etiquetas_dia(DATOS, 3), [])
        with mock.patch.dict(redes.AJUSTES, {"threads_tema": ""}):
            self.assertEqual(redes.tema_threads(CON_TEMAS), "JensenHuang")
            self.assertIsNone(redes.tema_threads(DATOS))

    def test_tema_fijo_de_threads(self):
        with mock.patch.dict(redes.AJUSTES, {"threads_tema": " Tecnología "}):
            self.assertEqual(redes.tema_threads(CON_TEMAS), "Tecnología")
            self.assertEqual(redes.tema_threads(DATOS), "Tecnología")

    def test_instagram_dice_primero_donde_escuchar_el_episodio(self):
        texto = redes.texto_instagram(DATOS)
        self.assertTrue(texto.startswith(redes.LLAMADA_INSTAGRAM + "\n\n" + DATOS["titulo"]))
        self.assertIn("perfil", texto.split("\n")[0])

    def test_instagram_como_mucho_cinco_etiquetas(self):
        texto = redes.texto_instagram(CON_TEMAS)
        self.assertTrue(texto.endswith("#JensenHuang #Huawei #Tidal #tecnología #podcast"))
        self.assertEqual(texto.count("#"), 5)
        self.assertTrue(redes.texto_instagram(DATOS).endswith("\n\n#tecnología #podcast"))

    def test_bluesky_con_etiquetas_que_cuentan(self):
        datos = {**CON_TEMAS, "capitulos": CAPITULOS + [{"startTime": 600 + i, "title": "x" * 80} for i in range(5)]}
        texto = redes.texto_bluesky(datos)
        self.assertLessEqual(redes.graphemes(texto), 300)
        self.assertTrue(texto.endswith("\n\n#tecnología"))  # no caben todos los titulares: una sola
        corto = redes.texto_bluesky(CON_TEMAS)
        self.assertTrue(corto.endswith("#tecnología #podcast #JensenHuang"))
        self.assertEqual(corto.count("• "), 3)
        facetas = redes.facetas_bluesky(corto)
        self.assertEqual([f["features"][0]["tag"] for f in facetas], ["tecnología", "podcast", "JensenHuang"])
        texto = corto
        crudo = texto.encode()
        for f in facetas:
            trozo = crudo[f["index"]["byteStart"]:f["index"]["byteEnd"]].decode()
            self.assertEqual(trozo, "#" + f["features"][0]["tag"])
        # Las tildes y el emoji ocupan más de un byte: las posiciones no son las de los caracteres.
        texto = "Cátodo 🎧 y más\n\n#tecnología #CifradoPoscuántico"
        for f in redes.facetas_bluesky(texto):
            trozo = texto.encode()[f["index"]["byteStart"]:f["index"]["byteEnd"]].decode()
            self.assertEqual(trozo, "#" + f["features"][0]["tag"])
        self.assertEqual(redes.facetas_bluesky("Episodio 3 de Cátodo, sin etiquetas"), [])

    def test_youtube_con_etiquetas(self):
        descripcion = redes.descripcion_youtube(CON_TEMAS)
        self.assertTrue(descripcion.endswith("\n\n#JensenHuang #Huawei #Tidal"))
        self.assertLessEqual(len(descripcion), 5000)
        self.assertTrue(redes.descripcion_youtube(DATOS).endswith("#tecnología #podcast"))
        self.assertTrue(redes.descripcion_short(CON_TEMAS, None).endswith("#Shorts #JensenHuang #Huawei #tecnología"))
        etiquetas = redes.etiquetas_youtube(CON_TEMAS)
        self.assertEqual(etiquetas[:4], ["tecnología", "noticias", "podcast", "Cátodo"])
        self.assertIn("Jensen Huang", etiquetas)
        self.assertEqual(etiquetas.count("Nvidia"), 1)
        muchas = {**DATOS, "temas": [[f"Tema número {i} bastante largo", f"Otro tema {i}"] for i in range(40)]}
        self.assertLessEqual(len(",".join(redes.etiquetas_youtube(muchas))), 450)

    def test_youtube_titulo_corto_y_capitulos(self):
        datos = {**DATOS, "titulo": "Un titular <muy> largo " * 10}
        titulo = redes.titulo_youtube(datos)
        self.assertLessEqual(len(titulo), 100)
        self.assertNotIn("<", titulo)
        self.assertTrue(titulo.endswith("| Cátodo 2"))
        descripcion = redes.descripcion_youtube(DATOS)
        self.assertIn("0:00 Apertura\n0:23 Huang pide perdón", descripcion)


class Etiquetas(unittest.TestCase):
    """Toda red lleva etiquetas mientras las admita: una red nueva tiene que entrar en
    redes.ETIQUETAS_RED o, con el motivo, en redes.SIN_ETIQUETAS."""

    def test_toda_red_declara_sus_etiquetas(self):
        for red in redes.REDES:
            with self.subTest(red=red):
                self.assertTrue(red in redes.ETIQUETAS_RED or red in redes.SIN_ETIQUETAS,
                                f"{red}: falta en ETIQUETAS_RED (o en SIN_ETIQUETAS, con el motivo)")
        for red, motivo in redes.SIN_ETIQUETAS.items():
            self.assertTrue(motivo.strip(), f"{red}: SIN_ETIQUETAS necesita el motivo")

    @mock.patch.dict(redes.AJUSTES, {"threads_tema": ""})
    def test_ninguna_red_sale_sin_etiquetas_si_hay_temas(self):
        for red, etiquetas in redes.ETIQUETAS_RED.items():
            with self.subTest(red=red):
                self.assertTrue(etiquetas(CON_TEMAS))

    def test_sin_temas_las_fijas(self):
        for red in ("bluesky", "instagram", "facebook", "youtube", "telegram"):
            with self.subTest(red=red):
                self.assertTrue(redes.ETIQUETAS_RED[red](DATOS))

    def test_bluesky_quita_etiquetas_antes_que_titulares(self):
        # Con las 3 etiquetas no caben todos los titulares; con 2, sí.
        largo = {**CON_TEMAS, "capitulos": CAPITULOS + [{"startTime": 600, "title": "y" * 26}]}
        texto = redes.texto_bluesky(largo)
        self.assertLessEqual(redes.graphemes(texto), 300)
        self.assertEqual(texto.count("• "), 4)
        self.assertTrue(texto.endswith("\n\n#tecnología #podcast"))

    def test_etiquetas_del_dia_cero(self):
        self.assertEqual(redes.etiquetas_dia(CON_TEMAS, 0), [])

    def test_las_etiquetas_salen_en_el_texto(self):
        for red in ("bluesky", "instagram", "facebook", "telegram"):  # Bluesky, con pocos titulares: caben todas
            with self.subTest(red=red):
                texto = redes.textos_de(red, CON_TEMAS, {})
                for e in redes.ETIQUETAS_RED[red](CON_TEMAS):
                    self.assertIn(f"#{e}", texto)

    def test_facebook_con_las_del_dia_y_las_fijas(self):
        texto = redes.texto_facebook(CON_TEMAS)
        self.assertIn("#JensenHuang #Huawei #Tidal #tecnología #podcast", texto)
        self.assertLessEqual(len(texto), 5000)


class Telegram(unittest.TestCase):
    TOKEN = "123456:ABC-secreto"

    def publicar(self, respuesta=None, datos=DATOS, env=None):
        llamadas = []

        def pedir(metodo, url, **kw):
            llamadas.append((metodo, url, kw))
            return respuesta or {"ok": True, "result": {"message_id": 42, "chat": {"username": "catodo_es"}}}

        with mock.patch.object(redes, "pedir", side_effect=pedir), \
                mock.patch.dict(redes.AJUSTES, {"telegram_canal": "@catodo_es"}):
            hecho = redes.telegram(datos, env or {"TELEGRAM_BOT_TOKEN": self.TOKEN}, {})
        return hecho, llamadas

    def test_texto_en_html_con_enlace_aviso_y_etiquetas(self):
        datos = {**CON_TEMAS, "titulo": "Chips <3 & IA"}
        texto = redes.texto_telegram(datos)
        self.assertTrue(texto.startswith("<b>Chips &lt;3 &amp; IA</b>\n\nEpisodio 2 de Cátodo"))
        self.assertIn("• Tidal echa la música hecha solo con IA", texto)
        self.assertNotIn("Apertura", texto)
        self.assertIn('<a href="https://catodo.es/episodios/2026-11-25.html">', texto)
        self.assertIn(redes.AVISO_IA_CORTO, texto)
        self.assertTrue(texto.endswith("#JensenHuang #Huawei #Tidal #tecnología #podcast"))
        self.assertLessEqual(len(texto), redes.MAX_TELEGRAM)

    def test_publica_en_el_canal_con_la_vista_previa_grande_encima(self):
        hecho, llamadas = self.publicar()
        self.assertEqual(hecho, {"id": 42, "url": "https://t.me/catodo_es/42"})
        metodo, url, kw = llamadas[0]
        self.assertEqual((metodo, url), ("POST", f"https://api.telegram.org/bot{self.TOKEN}/sendMessage"))
        self.assertEqual(kw["json"]["chat_id"], "@catodo_es")
        self.assertEqual(kw["json"]["parse_mode"], "HTML")
        self.assertEqual(kw["json"]["text"], redes.texto_telegram(DATOS))
        self.assertEqual(kw["json"]["link_preview_options"], {
            "url": "https://catodo.es/episodios/2026-11-25.html", "prefer_large_media": True, "show_above_text": True})

    def test_los_errores_no_ensenan_el_token(self):
        for fallo in (redes.ErrorRed(f"POST https://api.telegram.org/bot{self.TOKEN}/sendMessage: HTTP 400: Bad Request"),
                      redes.requests.ConnectionError(f"https://api.telegram.org/bot{self.TOKEN}/sendMessage: caído")):
            with self.subTest(fallo=type(fallo).__name__), \
                    mock.patch.object(redes, "pedir", side_effect=fallo), \
                    mock.patch.dict(redes.AJUSTES, {"telegram_canal": "@catodo_es"}):
                with self.assertRaises(redes.ErrorRed) as error:
                    redes.telegram(DATOS, {"TELEGRAM_BOT_TOKEN": self.TOKEN}, {})
                self.assertNotIn(self.TOKEN, str(error.exception))
                self.assertIn("bot***", str(error.exception))

    def test_si_telegram_no_lo_acepta_falla_con_su_motivo(self):
        with self.assertRaisesRegex(redes.ErrorRed, "chat not found"):
            self.publicar({"ok": False, "description": "Bad Request: chat not found"})

    def test_sin_token_o_sin_canal_falla_con_un_error_de_red(self):
        with self.assertRaisesRegex(redes.ErrorRed, "TELEGRAM_BOT_TOKEN"):
            self.publicar(env={"OTRA": "x"})
        with mock.patch.dict(redes.AJUSTES, {"telegram_canal": ""}), \
                self.assertRaisesRegex(redes.ErrorRed, "telegram_canal"):
            redes.telegram(DATOS, {"TELEGRAM_BOT_TOKEN": self.TOKEN}, {})


class Difundir(unittest.TestCase):
    def setUp(self):
        self.estado = {}
        self.guardados = []
        parches = [
            mock.patch.object(redes, "AJUSTES", {"activas": ["bluesky", "instagram"]}),
            mock.patch.object(redes, "cargar_env", return_value={}),
            mock.patch.object(redes, "esta_publicado", return_value=None),
            mock.patch.object(redes, "cliente_r2", return_value=mock.Mock()),
            mock.patch.object(redes, "leer_estado", side_effect=lambda *a: self.estado),
            mock.patch.object(redes, "guardar_estado",
                              side_effect=lambda c, b, f, e: self.guardados.append(json.loads(json.dumps(e)))),
            mock.patch.object(redes, "subir_clip", return_value="https://audio.catodo.es/clip.mp4"),
            mock.patch.object(difusion, "datos_episodio", return_value=DATOS),
            mock.patch.object(difusion, "generar", return_value=(DATOS, {
                "clip": Path("clip.mp4"), "clip_info": {"noticia": "Huang"}})),
            mock.patch.object(Path, "exists", return_value=True),
        ]
        for p in parches:
            p.start()
            self.addCleanup(p.stop)

    def test_si_una_red_falla_las_demas_salen_y_se_apuntan(self):
        bien = mock.Mock(return_value={"id": "1", "url": "https://bsky.app/x"})
        mal = mock.Mock(side_effect=redes.ErrorRed("HTTP 400"))
        with mock.patch.dict(redes.PUBLICAR, {"bluesky": bien, "instagram": mal}):
            resultados = redes.difundir("2026-11-25")
        self.assertEqual(resultados["bluesky"]["url"], "https://bsky.app/x")
        self.assertIn("HTTP 400", resultados["instagram"]["error"])
        self.assertEqual(list(self.guardados[-1]["redes"]), ["bluesky"])
        self.assertEqual(mal.call_args.args[2]["url_clip"], "https://audio.catodo.es/clip.mp4")

    def test_no_publica_dos_veces(self):
        self.estado = {"redes": {"bluesky": {"url": "https://bsky.app/x"}}}
        bluesky, instagram = mock.Mock(), mock.Mock(return_value={"id": "2"})
        with mock.patch.dict(redes.PUBLICAR, {"bluesky": bluesky, "instagram": instagram}):
            redes.difundir("2026-11-25")
        bluesky.assert_not_called()
        instagram.assert_called_once()

    def test_sin_redes_activas_no_hace_nada(self):
        with mock.patch.object(redes, "AJUSTES", {"activas": []}):
            self.assertEqual(redes.difundir("2026-11-25"), {})
        difusion.generar.assert_not_called()

    def test_si_el_episodio_no_esta_en_la_web_no_publica(self):
        with mock.patch.object(redes, "esta_publicado", return_value="HTTP 404"):
            with self.assertRaises(SystemExit):
                redes.difundir("2026-11-25")

    def test_espera_a_que_salga_en_la_web(self):
        respuestas = iter(["HTTP 404", "HTTP 404", None])
        with mock.patch.object(redes, "esta_publicado", side_effect=lambda d: next(respuestas)), \
                mock.patch.object(redes.time, "sleep") as dormir:
            self.assertIsNone(redes.esperar_publicado(DATOS, 900, cada=30))
        self.assertEqual(dormir.call_count, 2)
        with mock.patch.object(redes, "esta_publicado", return_value="HTTP 404"), \
                mock.patch.object(redes.time, "sleep"):
            self.assertEqual(redes.esperar_publicado(DATOS, 0), "HTTP 404")


class TokenThreads(unittest.TestCase):
    def test_renueva_y_guarda_y_respeta_una_credencial_nueva(self):
        with tempfile.TemporaryDirectory() as d:
            env = {"CATODO_ESTADO": d, "THREADS_TOKEN": "viejo"}
            with mock.patch.object(redes, "pedir", return_value={"access_token": "renovado"}) as pedir:
                self.assertEqual(redes.token_threads(env), "renovado")
                self.assertEqual(redes.token_threads(env), "renovado")  # recién renovado: no vuelve a pedir
                self.assertEqual(pedir.call_count, 1)
            self.assertEqual(oct(os.stat(Path(d) / "threads-token.json").st_mode & 0o777), "0o600")
            env["THREADS_TOKEN"] = "nuevo"
            with mock.patch.object(redes, "pedir", side_effect=redes.ErrorRed("caducado")):
                self.assertEqual(redes.token_threads(env), "nuevo")


class Meta(unittest.TestCase):
    def test_facebook_pide_el_token_de_la_pagina_con_el_del_usuario_del_sistema(self):
        llamadas = []

        def pedir(metodo, url, **kw):
            llamadas.append((metodo, url, kw))
            if metodo == "GET":
                return {"access_token": "token-de-pagina"}
            return {"id": "v1"}

        with mock.patch.object(redes, "pedir", side_effect=pedir), \
                mock.patch.object(redes, "AJUSTES", {"facebook_pagina": "615"}):
            hecho = redes.facebook(DATOS, {"META_TOKEN": "suat"}, {"url_clip": "https://audio.catodo.es/c.mp4"})
        self.assertEqual(hecho["url"], "https://www.facebook.com/615/videos/v1")
        self.assertEqual(llamadas[0][2]["params"]["access_token"], "suat")
        self.assertIn("/615/videos", llamadas[1][1])
        self.assertEqual(llamadas[1][2]["data"]["access_token"], "token-de-pagina")
        comentario = llamadas[2]
        self.assertTrue(comentario[1].endswith("/v1/comments"))
        self.assertIn("https://catodo.es/episodios/2026-11-25.html", comentario[2]["data"]["message"])
        self.assertEqual(comentario[2]["data"]["access_token"], "token-de-pagina")

    def test_si_falla_el_comentario_el_video_cuenta_como_publicado(self):
        def pedir(metodo, url, **kw):
            if url.endswith("/comments"):
                raise redes.ErrorRed("HTTP 403: falta pages_manage_engagement")
            return {"access_token": "tp"} if metodo == "GET" else {"id": "v1"}

        with mock.patch.object(redes, "pedir", side_effect=pedir), mock.patch.object(redes.time, "sleep"), \
                mock.patch.object(redes, "AJUSTES", {"facebook_pagina": "615"}):
            hecho = redes.facebook(DATOS, {"META_TOKEN": "suat"}, {"url_clip": "x"})
        self.assertEqual(hecho["id"], "v1")
        self.assertIn("403", hecho["comentario_error"])

    def threads_con(self, estados, datos=DATOS, rechaza_tema=False):
        """Llama a redes.threads con un Threads falso: `estados`, lo que devuelve cada contenedor."""
        llamadas, creados = [], []

        def pedir(metodo, url, **kw):
            llamadas.append((metodo, url, kw))
            if url.endswith("/me/threads"):
                if rechaza_tema and "topic_tag" in kw["data"]:
                    raise redes.ErrorRed("POST /me/threads: HTTP 400: Invalid parameter topic_tag")
                creados.append(kw["data"]["media_type"])
                return {"id": f"c{len(creados)}"}
            if url.endswith("/threads_publish"):
                return {"id": "p1"}
            if url.endswith("/p1"):
                return {"permalink": "https://www.threads.com/@catodo.es/post/x"}
            return estados[int(url.rsplit("/c", 1)[1]) - 1]

        with mock.patch.object(redes, "pedir", side_effect=pedir), \
                mock.patch.object(redes, "token_threads", return_value="t"), mock.patch.object(redes.time, "sleep"):
            hecho = redes.threads(datos, {"THREADS_TOKEN": "t"}, {"url_clip": "https://audio.catodo.es/c.mp4"})
        return hecho, llamadas, creados

    @mock.patch.dict(redes.AJUSTES, {"threads_tema": ""})
    def test_threads_publica_el_clip(self):
        hecho, llamadas, creados = self.threads_con([{"status": "FINISHED"}])
        self.assertEqual(creados, ["VIDEO"])
        self.assertEqual(hecho, {"id": "p1", "url": "https://www.threads.com/@catodo.es/post/x"})
        self.assertIn("error_message", next(kw["params"]["fields"] for m, u, kw in llamadas if u.endswith("/c1")))

    @mock.patch.dict(redes.AJUSTES, {"threads_tema": ""})
    def test_threads_con_el_tema_de_la_primera_noticia(self):
        hecho, llamadas, creados = self.threads_con([{"status": "FINISHED"}], datos=CON_TEMAS)
        crear = next(kw["data"] for m, u, kw in llamadas if u.endswith("/me/threads"))
        self.assertEqual(crear["topic_tag"], "JensenHuang")
        self.assertEqual(hecho["tema"], "JensenHuang")
        self.assertNotIn("sin_tema", hecho)

    @mock.patch.dict(redes.AJUSTES, {"threads_tema": "Tecnología"})
    def test_threads_con_el_tema_fijo_tambien_en_la_portada(self):
        hecho, llamadas, creados = self.threads_con([{"status": "ERROR", "error_message": "UNKNOWN"},
                                                     {"status": "FINISHED"}], datos=CON_TEMAS)
        self.assertEqual(creados, ["VIDEO", "IMAGE"])
        temas = [kw["data"].get("topic_tag") for m, u, kw in llamadas if u.endswith("/me/threads")]
        self.assertEqual(temas, ["Tecnología", "Tecnología"])
        self.assertEqual(hecho["tema"], "Tecnología")

    def test_si_threads_rechaza_el_tema_publica_sin_el(self):
        hecho, llamadas, creados = self.threads_con([{"status": "FINISHED"}], datos=CON_TEMAS, rechaza_tema=True)
        intentos = [kw["data"] for m, u, kw in llamadas if u.endswith("/me/threads")]
        self.assertEqual(len(intentos), 2)
        self.assertNotIn("topic_tag", intentos[1])
        self.assertEqual(creados, ["VIDEO"])
        self.assertTrue(hecho["sin_tema"])
        self.assertIn("topic_tag", hecho["tema_error"])
        self.assertNotIn("tema", hecho)

    def test_si_threads_no_procesa_el_video_publica_la_portada(self):
        hecho, llamadas, creados = self.threads_con([{"status": "ERROR", "error_message": "UNKNOWN"},
                                                     {"status": "FINISHED"}])
        self.assertEqual(creados, ["VIDEO", "IMAGE"])
        imagen = [kw["data"] for m, u, kw in llamadas if u.endswith("/me/threads")][1]
        self.assertEqual(imagen["image_url"], "https://audio.catodo.es/p.jpg")
        self.assertIn("https://catodo.es/episodios/2026-11-25.html", imagen["text"])
        publicar = next(kw["data"] for m, u, kw in llamadas if u.endswith("/threads_publish"))
        self.assertEqual(publicar["creation_id"], "c2")
        self.assertTrue(hecho["sin_video"])
        self.assertIn("ERROR: UNKNOWN", hecho["video_error"])
        self.assertIn("contenedor c1", hecho["video_error"])

    def test_si_threads_tampoco_procesa_la_imagen_falla(self):
        with self.assertRaises(redes.ErrorProcesado):
            self.threads_con([{"status": "ERROR", "error_message": "UNKNOWN"},
                              {"status": "ERROR", "error_message": "FAILED_DOWNLOADING_IMAGE"}])

    def test_instagram_dice_el_motivo_del_error(self):
        def pedir(metodo, url, **kw):
            if metodo == "POST":
                return {"id": "c1"}
            return {"status_code": "ERROR", "status": "Error: 2207026"}

        with mock.patch.object(redes, "pedir", side_effect=pedir), mock.patch.object(redes.time, "sleep"), \
                mock.patch.object(redes, "AJUSTES", {"instagram_id": "17"}):
            with self.assertRaisesRegex(redes.ErrorProcesado, "2207026"):
                redes.instagram(DATOS, {"META_TOKEN": "suat"}, {"url_clip": "x"})

    def test_sin_id_de_instagram_falla_con_un_error_de_red(self):
        with mock.patch.object(redes, "AJUSTES", {}):
            with self.assertRaises(redes.ErrorRed):
                redes.instagram(DATOS, {"META_TOKEN": "suat"}, {"url_clip": "x"})


CANALES = [{"id": "b1", "name": "catodo.bsky", "service": "bluesky", "type": "profile",
            "isDisconnected": False, "isLocked": False},
           {"id": "ig1", "name": "catodo.es", "service": "instagram", "type": "business",
            "isDisconnected": False, "isLocked": False}]


class InstagramPorBuffer(unittest.TestCase):
    ENV = {"BUFFER_API_KEY": "clave", "META_TOKEN": "suat"}

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.clip = Path(self.dir.name) / "clip.mp4"
        self.clip.write_bytes(b"video")
        self.addCleanup(self.dir.cleanup)

    def con(self, estados, canales=CANALES, crear=None, subida=None):
        """Llama a redes.instagram con Buffer simulado; devuelve (resultado, peticiones GraphQL)."""
        llamadas, estados = [], list(estados)

        def pedir(metodo, url, **kw):
            self.assertEqual(url, redes.BUFFER)
            self.assertEqual(kw["headers"]["Authorization"], "Bearer clave")
            consulta, variables = kw["json"]["query"], kw["json"]["variables"]
            llamadas.append((consulta, variables))
            if "organizations" in consulta:
                return {"data": {"account": {"organizations": [{"id": "org1"}]}}}
            if "channels" in consulta:
                return {"data": {"channels": canales}}
            if "createPost" in consulta:
                return {"data": {"createPost": crear or {"post": {"id": "p1", "status": "sending", "externalLink": None}}}}
            return {"data": {"post": estados.pop(0)}}

        respuesta = mock.Mock(status_code=201, **{"json.return_value": subida or {"id": "a1", "status": "ready"}})
        with mock.patch.object(redes, "pedir", side_effect=pedir), mock.patch.object(redes.time, "sleep"), \
                mock.patch.object(redes, "AJUSTES", {}), \
                mock.patch.object(redes.requests, "post", return_value=respuesta) as subir:
            resultado = redes.instagram(DATOS, self.ENV, {"clip": self.clip, "url_clip": "x"})
        self.subida = subir.call_args
        return resultado, llamadas

    def test_sube_el_clip_y_publica_el_reel_al_momento(self):
        resultado, llamadas = self.con([{"status": "sent", "externalLink": "https://instagram.com/reel/X", "error": None}])
        self.assertEqual(resultado, {"id": "p1", "via": "buffer", "url": "https://instagram.com/reel/X"})
        self.assertEqual(self.subida.args[0], "https://uploads.buffer.com/uploads")
        self.assertIn("organizationId b3JnMQ==", self.subida.kwargs["headers"]["Upload-Metadata"])
        post = next(v["input"] for c, v in llamadas if "createPost" in c)
        self.assertEqual(post["channelId"], "ig1")
        self.assertEqual((post["mode"], post["schedulingType"]), ("shareNow", "automatic"))
        self.assertEqual(post["assets"], [{"video": {"id": "a1"}}])
        # Sin firstComment: en el plan gratuito de Buffer es de pago y rechaza el post entero.
        self.assertEqual(post["metadata"]["instagram"], {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": True})
        self.assertEqual(post["text"], redes.texto_instagram(DATOS))

    def test_sin_clave_de_buffer_va_por_meta(self):
        with mock.patch.object(redes, "instagram_meta", return_value={"id": "m"}) as meta, \
                mock.patch.object(redes, "instagram_buffer") as por_buffer:
            redes.instagram(DATOS, {"META_TOKEN": "suat"}, {})
        meta.assert_called_once()
        por_buffer.assert_not_called()

    def test_si_buffer_no_lo_publica_falla_con_su_motivo(self):
        with self.assertRaisesRegex(redes.ErrorProcesado, "aspect ratio"):
            self.con([{"status": "sending", "externalLink": None, "error": None},
                      {"status": "error", "externalLink": None, "error": {"message": "Bad aspect ratio"}}])

    def test_si_tarda_queda_como_hecho_para_no_duplicarlo(self):
        with mock.patch.object(redes, "ESPERA_MAX_S", 0), \
                mock.patch.object(redes, "esperar", side_effect=redes.ErrorRed("sigue procesándose")):
            resultado, _ = self.con([])
        self.assertTrue(resultado["pendiente"])
        self.assertEqual(resultado["id"], "p1")

    def test_si_buffer_rechaza_el_post_falla(self):
        with self.assertRaisesRegex(redes.ErrorRed, "aspect"):
            self.con([], crear={"message": "Invalid aspect"})

    def test_sin_canal_de_instagram_falla(self):
        with self.assertRaisesRegex(redes.ErrorRed, "ningún canal"):
            self.con([], canales=CANALES[:1])

    def test_canal_desconectado_falla(self):
        caido = [{**CANALES[1], "isDisconnected": True}]
        with self.assertRaisesRegex(redes.ErrorRed, "desconectado"):
            self.con([], canales=caido)

    def test_subida_que_no_queda_lista_falla(self):
        with self.assertRaisesRegex(redes.ErrorRed, "processing"):
            self.con([], subida={"id": "a1", "status": "processing"})

    def test_errores_de_graphql(self):
        with mock.patch.object(redes, "pedir", return_value={"errors": [{"message": "Unauthorized"}]}):
            with self.assertRaisesRegex(redes.ErrorRed, "Unauthorized"):
                redes.buffer(self.ENV, "{ account { id } }")


class PodcastDeYoutube(unittest.TestCase):
    def publicar(self, ajustes, respuesta=None, error=None):
        post = mock.Mock(return_value=respuesta, side_effect=error)
        with mock.patch.object(redes, "AJUSTES", ajustes), \
                mock.patch.object(redes, "token_google", return_value="tok"), \
                mock.patch.object(redes, "subir_youtube", return_value="vid1"), \
                mock.patch.object(redes.requests, "post", post):
            hecho = redes.youtube(DATOS, {}, {"video": Path("e.mp4")})
        return hecho, post

    def test_el_episodio_entra_en_la_lista_del_podcast(self):
        hecho, post = self.publicar({"youtube_podcast": "PLx"}, mock.Mock(status_code=200))
        self.assertEqual(hecho, {"id": "vid1", "url": "https://youtu.be/vid1", "podcast": "PLx"})
        self.assertEqual(post.call_args.kwargs["json"]["snippet"],
                         {"playlistId": "PLx", "resourceId": {"kind": "youtube#video", "videoId": "vid1"}})

    def test_sin_permiso_el_video_queda_publicado_y_lo_avisa(self):
        hecho, _ = self.publicar({"youtube_podcast": "PLx"}, mock.Mock(status_code=403, text="insufficientPermissions"))
        self.assertEqual(hecho["url"], "https://youtu.be/vid1")
        self.assertNotIn("podcast", hecho)
        self.assertIn("autorizar-youtube.sh", hecho["podcast_error"])

    def test_un_fallo_de_red_tampoco_rompe_la_publicacion(self):
        hecho, _ = self.publicar({"youtube_podcast": "PLx"}, error=redes.requests.ConnectionError("caído"))
        self.assertIn("caído", hecho["podcast_error"])

    def test_sin_lista_no_se_toca_nada(self):
        hecho, post = self.publicar({})
        post.assert_not_called()
        self.assertEqual(hecho, {"id": "vid1", "url": "https://youtu.be/vid1"})

    def test_el_permiso_pide_subir_y_gestionar_listas(self):
        self.assertIn("https://www.googleapis.com/auth/youtube", redes.ALCANCES_YOUTUBE)
        self.assertIn("https://www.googleapis.com/auth/youtube.upload", redes.ALCANCES_YOUTUBE)


class AvisoDeOps(unittest.TestCase):
    def test_difundir_solo_con_redes_activas_y_por_defecto_no(self):
        with mock.patch.object(redes, "AJUSTES", {"activas": []}):
            self.assertEqual([o["key"] for o in ops.opciones_aviso()], ["visto"])
        with mock.patch.object(redes, "AJUSTES", {"activas": ["bluesky"]}):
            opciones = ops.opciones_aviso()
        self.assertEqual([o["key"] for o in opciones], ["difundir", "visto"])
        self.assertEqual(opciones[1]["label"], "No difundir")
        cuerpo = ops.cuerpo_aviso("2026-11-26", "", {"numero": 3, "url_audio": "https://a/x.mp3"}, "main",
                                  ["bluesky", "youtube"])
        self.assertIn("«Difundir en redes» lo publica en Bluesky, YouTube", cuerpo)

    def responder(self, opcion, **parches):
        with tempfile.TemporaryDirectory() as d:
            hilo = Path(d) / "hilo.json"
            hilo.write_text(json.dumps({"title": "Cátodo 2026-11-26: publicado", "messages": []}))
            nota = Path(d) / "nota.md"
            entorno = {"OPS_DECISION_OPTION": opcion, "OPS_DECISION_JSON": str(hilo),
                       "OPS_REPLY_NOTE_FILE": str(nota), "OPS_DECISION_ID": "7"}
            with mock.patch.dict(os.environ, entorno), mock.patch.object(ops, "cargar_env", return_value={}), \
                    mock.patch.object(redes, "difundir", **parches) as difundir:
                ops.responder()
            return difundir, (nota.read_text() if nota.exists() else None)

    def test_responder_difundir_publica_y_lo_cuenta(self):
        difundir, nota = self.responder("difundir", return_value={"bluesky": {"url": "https://bsky.app/x"}})
        self.assertEqual(difundir.call_args.args[0], "2026-11-26")
        self.assertEqual(difundir.call_args.kwargs["esperar"], ops.ESPERA_WEB_S)
        self.assertIn("- Bluesky: https://bsky.app/x", nota)

    def test_responder_difundir_cuenta_si_threads_salio_sin_video(self):
        _, nota = self.responder("difundir", return_value={"threads": {
            "url": "https://www.threads.com/@catodo.es/post/x", "sin_video": True,
            "video_error": "Threads (contenedor c1): el vídeo no se ha podido procesar (ERROR: UNKNOWN)"}})
        self.assertIn("- Threads: https://www.threads.com/@catodo.es/post/x (con la portada en vez del vídeo:", nota)

    def test_responder_difundir_cuenta_si_instagram_sigue_en_buffer(self):
        _, nota = self.responder("difundir", return_value={"instagram": {"id": "p1", "via": "buffer", "pendiente": True}})
        self.assertIn("- Instagram: publicado (lo publica Buffer, pero aún no había salido", nota)

    def test_responder_difundir_cuenta_si_youtube_no_entro_en_el_podcast(self):
        _, nota = self.responder("difundir", return_value={"youtube": {
            "url": "https://youtu.be/v", "podcast_error": "no se ha podido añadir al pódcast: HTTP 403"}})
        self.assertIn("- YouTube: https://youtu.be/v (sin entrar en el pódcast: no se ha podido añadir", nota)

    def test_responder_difundir_falla_sin_nota_para_que_ops_lo_reintente(self):
        with self.assertRaises(SystemExit):
            self.responder("difundir", return_value={"bluesky": {"error": "HTTP 500"}})

    def test_no_difundir_no_publica(self):
        difundir, nota = self.responder("visto")
        difundir.assert_not_called()
        self.assertIn("Visto", nota)


if __name__ == "__main__":
    unittest.main()
