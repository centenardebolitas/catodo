"""Las ediciones de Cátodo: la original, en español, y sus adaptaciones a otros idiomas.

La española es la de siempre y no cambia nada: episodes/FECHA/, catodo-FECHA.mp3, episodios/ en R2
y la web en docs/. Una adaptación (de momento solo «en», Cathode, para público europeo) es el mismo
episodio contado en otro idioma, hecho a partir del español ya publicado (src/adaptar.py), con su voz
(tts.py y mix.py con --edicion) y su programa aparte (publish.py --edicion, feed.py):

  - carpeta del episodio: episodes/FECHA/<código>/ (guion.md, notas.md, capitulos.json…);
  - MP3: <archivo>-FECHA.mp3 (cathode-2026-12-18.mp3);
  - en R2: <código>/episodios/<archivo>-FECHA-<huella>.mp3;
  - web y feed: docs/<código>/ (catodo.es/en/ y catodo.es/en/feed.xml).

Los datos de cada adaptación están en config/<código>/ (podcast.yaml, persona.md y
pronunciacion.yaml) y su voz, en settings.yaml (ediciones.<código>.tts), que se suma a la de tts.
"""

import re
from functools import cached_property

from comun import CONFIG, EPISODIOS, RAIZ, cargar_yaml

ORIGINAL = "es"
DOCS = RAIZ / "docs"
# Los encabezados de los bloques del guion en español (config/persona.md, «Formato del guion»).
BLOQUES_ES = {"apertura": "Apertura", "noticia": "Noticia", "cierre": "Cierre"}


class Edicion:
    def __init__(self, codigo=ORIGINAL):
        if codigo != ORIGINAL and not (CONFIG / codigo / "podcast.yaml").exists():
            raise ValueError(f"No hay edición «{codigo}»: falta config/{codigo}/podcast.yaml.")
        self.codigo = codigo

    def __repr__(self):
        return f"Edicion({self.codigo!r})"

    @property
    def original(self):
        return self.codigo == ORIGINAL

    @property
    def config(self):
        """La carpeta de su configuración: config/ o config/<código>/."""
        return CONFIG if self.original else CONFIG / self.codigo

    def yaml(self, nombre):
        return cargar_yaml(nombre if self.original else f"{self.codigo}/{nombre}")

    @cached_property
    def podcast(self):
        """Los datos del programa (config/podcast.yaml o config/<código>/podcast.yaml)."""
        return self.yaml("podcast.yaml")

    @property
    def archivo(self):
        """Cómo empiezan sus MP3: catodo-FECHA.mp3, cathode-FECHA.mp3."""
        return self.podcast.get("archivo", "catodo")

    @property
    def bloques(self):
        """Los encabezados de apertura, noticia y cierre de su guion («Noticia 1: …», «Story 1: …»)."""
        return {**BLOQUES_ES, **(self.podcast.get("bloques") or {})}

    def carpeta(self, fecha):
        return EPISODIOS / fecha if self.original else EPISODIOS / fecha / self.codigo

    def mp3(self, fecha):
        return self.carpeta(fecha) / f"{self.archivo}-{fecha}.mp3"

    @property
    def carpeta_r2(self):
        return "episodios" if self.original else f"{self.codigo}/episodios"

    @property
    def docs(self):
        """Dónde va su web: docs/ o docs/<código>/."""
        return DOCS if self.original else DOCS / self.codigo

    def tts(self):
        """Los ajustes de voz: los de settings.yaml (tts) con lo propio de la edición encima."""
        ajustes = cargar_yaml("settings.yaml")
        propios = {} if self.original else ((ajustes.get("ediciones") or {}).get(self.codigo) or {}).get("tts") or {}
        return {**ajustes["tts"], **propios}

    def pronunciacion(self):
        ruta = self.config / "pronunciacion.yaml"
        return (self.yaml("pronunciacion.yaml").get("sustituciones") if ruta.exists() else None) or {}

    def bloques_de(self, guion):
        """Los encabezados de los bloques de un guion («Apertura», «Noticia 1: …», «Cierre»)."""
        return [t.strip() for t in re.findall(r"(?m)^## (.+)$", guion)]

    def estructura(self, guion):
        """(apertura, noticias, cierre) de un guion: si empieza y acaba como debe y cuántas noticias trae."""
        cabeceras = self.bloques_de(guion)
        return (bool(cabeceras) and cabeceras[0] == self.bloques["apertura"],
                sum(self.es_noticia(c) for c in cabeceras),
                bool(cabeceras) and cabeceras[-1] == self.bloques["cierre"])

    def es_noticia(self, cabecera):
        """Si el encabezado de un bloque es el de una noticia («Noticia 2: …», «Story 2: …»)."""
        return cabecera.strip().lower().startswith(self.bloques["noticia"].lower())


def adaptaciones():
    """Los códigos de las ediciones adaptadas que existen (las carpetas de config/ con podcast.yaml)."""
    return sorted(p.parent.name for p in CONFIG.glob("*/podcast.yaml"))


def opcion(parser):
    """El argumento --edicion de los scripts (por defecto, la española)."""
    parser.add_argument("--edicion", default=ORIGINAL, choices=[ORIGINAL, *adaptaciones()],
                        help="la edición del episodio (por defecto, la original en español)")
