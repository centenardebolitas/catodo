"""Pruebas de las entradillas de tema escritas con Claude (src/entradillas.py):
python -m unittest discover -s tests"""

import sys
import unittest
from pathlib import Path
from unittest import mock

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import claude_cli  # noqa: E402
import entradillas  # noqa: E402

YAML = """# Cabecera.
minimo_episodios: 3

# Temas fijados.
temas:
  nvidia:
    nombre: Nvidia
    alias: [Jensen Huang]  # un comentario
    entradilla: >-
      Texto viejo que ocupa
      dos líneas.
  megaspeed:
    nombre: Megaspeed

# Temas sin página.
excluir:
  - Alice Huang          # investigada
"""

LARGA = ("Empresa de Singapur, cliente de Nvidia, a la que congresistas de Estados Unidos señalan por "
         "presuntamente desviar a China servidores con chips de Nvidia. No está acusada.")


class PonerEntradilla(unittest.TestCase):
    def leer(self, texto):
        return yaml.safe_load(texto)

    def test_anade_a_un_tema_sin_entradilla(self):
        texto = entradillas.poner_entradilla(YAML, "megaspeed", "Megaspeed", LARGA)
        datos = self.leer(texto)
        self.assertEqual(datos["temas"]["megaspeed"]["entradilla"], LARGA)
        self.assertEqual(datos["temas"]["nvidia"]["entradilla"], "Texto viejo que ocupa dos líneas.")
        self.assertEqual(datos["excluir"], ["Alice Huang"])
        self.assertIn("# Temas sin página.", texto)
        self.assertIn("  - Alice Huang          # investigada", texto)
        self.assertTrue(all(len(l) <= 100 for l in texto.splitlines()))

    def test_sustituye_la_anterior_sin_tocar_lo_demas(self):
        texto = entradillas.poner_entradilla(YAML, "nvidia", "Nvidia", "Nueva entradilla.")
        datos = self.leer(texto)
        self.assertEqual(datos["temas"]["nvidia"], {"nombre": "Nvidia", "alias": ["Jensen Huang"],
                                                     "entradilla": "Nueva entradilla."})
        self.assertNotIn("Texto viejo", texto)
        self.assertIn("alias: [Jensen Huang]  # un comentario", texto)
        self.assertEqual(datos["temas"]["megaspeed"], {"nombre": "Megaspeed"})

    def test_tema_nuevo_al_final_de_temas(self):
        texto = entradillas.poner_entradilla(YAML, "gta-vi", "GTA VI", "El videojuego de Rockstar.")
        datos = self.leer(texto)
        self.assertEqual(datos["temas"]["gta-vi"], {"nombre": "GTA VI", "entradilla": "El videojuego de Rockstar."})
        self.assertEqual(list(datos["temas"]), ["nvidia", "megaspeed", "gta-vi"])
        self.assertLess(texto.index("gta-vi:"), texto.index("# Temas sin página."))

    def test_el_fichero_de_verdad_sigue_igual_si_se_reescribe_igual(self):
        texto = entradillas.RUTA.read_text(encoding="utf-8")
        datos = self.leer(texto)
        actual = " ".join(datos["temas"]["nvidia"]["entradilla"].split())
        nuevo = entradillas.poner_entradilla(texto, "nvidia", "Nvidia", actual)
        self.assertEqual(self.leer(nuevo), datos)


class Redactar(unittest.TestCase):
    TEMA = {"slug": "megaspeed", "nombre": "Megaspeed",
            "noticias": [{"fecha": "2026-12-09", "titular": "Nueva acusación", "resumen": "La fiscalía…",
                          "orden": 0}]}
    CL = {"modelo_guion": "opus", "esfuerzo_guion": "high"}

    def test_pide_solo_lo_contado_y_limpia_la_respuesta(self):
        memorias = {"2026-12-09": {"contadas": [{"resumen": "Lo que se dijo en el episodio."}]}}
        with mock.patch("memoria.leer", side_effect=memorias.get), \
             mock.patch("claude_cli.llamar", return_value={"entradilla": "  «Empresa de\nSingapur.»  "}) as llamar:
            self.assertEqual(entradillas.redactar(self.TEMA, self.CL), "Empresa de Singapur.")
        prompt = llamar.call_args.args[0]
        self.assertIn("Tema: Megaspeed", prompt)
        self.assertIn("2026-12-09 · Nueva acusación: La fiscalía…", prompt)
        self.assertIn("Memoria: Lo que se dijo en el episodio.", prompt)
        self.assertIn("Solo hechos que estén en lo de arriba", prompt)
        self.assertEqual(llamar.call_args.kwargs["esquema"], entradillas.ESQUEMA)
        self.assertIsNone(llamar.call_args.kwargs.get("herramientas"))  # sin buscar en la web

    def test_vacia_es_un_error(self):
        with mock.patch("memoria.leer", return_value=None), \
             mock.patch("claude_cli.llamar", return_value={"entradilla": "  "}):
            with self.assertRaises(claude_cli.ErrorClaude):
                entradillas.redactar(self.TEMA, self.CL)


class Comando(unittest.TestCase):
    def setUp(self):
        self.ruta = Path(__file__).resolve().parent / f".{self.id().rsplit('.', 1)[-1]}.yaml"
        self.ruta.write_text(YAML, encoding="utf-8")
        self.addCleanup(self.ruta.unlink, missing_ok=True)
        temas = [{"slug": "nvidia", "nombre": "Nvidia", "noticias": [], "entradilla": "Ya tiene."},
                 {"slug": "megaspeed", "nombre": "Megaspeed", "noticias": [], "entradilla": None}]
        mock.patch("entradillas.RUTA", self.ruta).start()
        mock.patch("feed.episodios_publicados", return_value=[]).start()
        mock.patch("feed.temas_con_pagina", return_value=temas).start()
        mock.patch("entradillas.cargar_yaml", return_value={"claude": {"modelo_guion": "opus"}}).start()
        self.addCleanup(mock.patch.stopall)

    def ejecutar(self, *argumentos):
        with mock.patch.object(sys, "argv", ["entradillas.py", *argumentos]), \
             mock.patch("builtins.print"):
            entradillas.main()

    def test_solo_las_que_faltan(self):
        with mock.patch("entradillas.redactar", return_value="Empresa de Singapur.") as redactar:
            self.ejecutar()
        self.assertEqual([c.args[0]["slug"] for c in redactar.call_args_list], ["megaspeed"])
        datos = yaml.safe_load(self.ruta.read_text(encoding="utf-8"))
        self.assertEqual(datos["temas"]["megaspeed"]["entradilla"], "Empresa de Singapur.")
        self.assertEqual(datos["temas"]["nvidia"]["entradilla"], "Texto viejo que ocupa dos líneas.")

    def test_tema_rehace_aunque_tenga(self):
        with mock.patch("entradillas.redactar", return_value="Otra.") as redactar:
            self.ejecutar("--tema", "nvidia")
        self.assertEqual([c.args[0]["slug"] for c in redactar.call_args_list], ["nvidia"])
        self.assertEqual(yaml.safe_load(self.ruta.read_text(encoding="utf-8"))["temas"]["nvidia"]["entradilla"],
                         "Otra.")

    def test_simulacro_no_escribe(self):
        with mock.patch("entradillas.redactar", return_value="Empresa de Singapur."):
            self.ejecutar("--simulacro")
        self.assertEqual(self.ruta.read_text(encoding="utf-8"), YAML)

    def test_si_claude_falla_sigue_y_no_escribe_ese(self):
        with mock.patch("entradillas.redactar", side_effect=claude_cli.ErrorClaude("caído")):
            self.ejecutar()
        self.assertEqual(self.ruta.read_text(encoding="utf-8"), YAML)

    def test_tema_sin_pagina(self):
        with self.assertRaises(SystemExit):
            self.ejecutar("--tema", "no-existe")


if __name__ == "__main__":
    unittest.main()
