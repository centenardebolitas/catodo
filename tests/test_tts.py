"""Pruebas de la voz (src/tts.py): por qué red sale cada vía.
python -m unittest discover -s tests"""

import contextlib
import io
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import ediciones  # noqa: E402
import tts  # noqa: E402
import urllib3.util.connection as conexion  # noqa: E402

GUION = "## Opening\nHello.\n"


class Red(unittest.TestCase):
    """Google sitúa la IPv6 del VPS de ops en Rusia y la API de Gemini la rechaza (22-12-2026)."""

    def familia_al_sintetizar(self, via):
        """La familia de direcciones que pide urllib3 cuando main() sintetiza."""
        vistas = []
        config = {**ediciones.Edicion("en").tts(), "via": via}

        def sintetizar(*_):
            vistas.append(conexion.allowed_gai_family())
            return tts.envolver_wav(b"\x00\x00" * 240)

        with tempfile.TemporaryDirectory() as carpeta, \
                mock.patch.object(conexion, "allowed_gai_family", lambda: socket.AF_UNSPEC), \
                mock.patch.object(ediciones.Edicion, "carpeta", lambda *_: Path(carpeta)), \
                mock.patch.object(ediciones.Edicion, "tts", lambda _: config), \
                mock.patch.object(tts, "cargar_env", lambda: {"GEMINI_API_KEY": "x"}), \
                mock.patch.object(tts, "sintetizar", sintetizar), \
                mock.patch.object(sys, "argv", ["tts.py", "--fecha", "2026-12-22", "--edicion", "en"]), \
                contextlib.redirect_stdout(io.StringIO()):
            (Path(carpeta) / "guion.md").write_text(GUION, encoding="utf-8")
            tts.main()
        return vistas

    def test_la_api_de_gemini_solo_por_ipv4(self):
        self.assertEqual(self.familia_al_sintetizar("gemini_api"), [socket.AF_INET])

    def test_la_agent_platform_sigue_igual(self):
        self.assertEqual(self.familia_al_sintetizar("agent_platform"), [socket.AF_UNSPEC])


if __name__ == "__main__":
    unittest.main()
