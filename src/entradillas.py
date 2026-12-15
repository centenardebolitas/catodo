"""Redacta con Claude la entradilla de las páginas de tema (/temas/) y la deja en config/temas.yaml.

Uso:
    python src/entradillas.py                  # los temas con página que aún no tienen entradilla
    python src/entradillas.py --tema nvidia    # rehace la de un tema (o la escribe), aunque ya tenga
    python src/entradillas.py --simulacro      # las enseña sin tocar config/temas.yaml

No publica nada: escribe en config/temas.yaml para revisar el borrador (git diff), corregirlo a
mano si hace falta y subirlo. La web la recoge en la siguiente regeneración (make feed o la
publicación del día). Claude solo ve lo que Cátodo contó del tema (notas y memoria de cada
episodio): la entradilla no puede decir nada que no se haya contado.
"""

import argparse
import sys
import textwrap

import claude_cli
import feed
import memoria
from comun import CONFIG, cargar_yaml

RUTA = CONFIG / "temas.yaml"
LIMITE = 600  # caracteres; las entradillas largas no se leen (y la prueba de config pide ≤ 700)

PROMPT = """Escribe la entradilla de la página de un tema en la web de Cátodo, un podcast diario de
noticias de tecnología en español. La página es una cronología de lo que Cátodo ha contado sobre
el tema; la entradilla va bajo el título, antes de la lista, y también es la meta description.

Tema: {nombre}

Lo que ha contado Cátodo sobre este tema, de lo más reciente a lo más antiguo (fecha, titular,
resumen publicado y, tras «Memoria:», el resumen interno de lo que se dijo en el episodio):

{noticias}

Reglas:
- Dos o tres frases, como mucho {limite} caracteres. La primera dice qué es el tema (una empresa,
  una persona, una ley, una tecnología…) y se entiende sola, porque los buscadores pueden
  enseñar solo esa; las siguientes, qué ha contado Cátodo de él.
- Solo hechos que estén en lo de arriba. No añadas nada que sepas por tu cuenta: ni cifras, ni
  fechas, ni cargos, ni contexto. Si dudas de un dato, déjalo fuera.
- Las mismas cautelas que el podcast: atribuye lo que no está confirmado («según…»), di
  «presuntamente» cuando toca y, si alguien está investigado, deja claro que no tiene cargos o
  no está acusado si así se contó. No nombres a particulares investigados.
- Nada de opinión, adjetivos de más ni frases hechas. Castellano de España, tono sobrio y claro.
- Fechas absolutas («en diciembre de 2026»), nunca «hoy», «esta semana» ni «recientemente»: la
  entradilla tiene que seguir siendo cierta dentro de meses.
- Sin Markdown, sin comillas alrededor y sin mencionar que es una entradilla."""

ESQUEMA = {"type": "object", "properties": {"entradilla": {"type": "string"}},
           "required": ["entradilla"], "additionalProperties": False}


def texto_noticias(tema):
    lineas = []
    for e in tema["noticias"]:
        m = memoria.leer(e["fecha"]) or {}
        contadas = m.get("contadas", [])
        interno = contadas[e["orden"]].get("resumen", "") if e["orden"] < len(contadas) else ""
        lineas.append(f"- {e['fecha']} · {e['titular']}: {e['resumen']}"
                      + (f"\n  Memoria: {interno}" if interno else ""))
    return "\n".join(lineas)


def redactar(tema, cl):
    """La entradilla de un tema, en una línea, o ErrorClaude."""
    prompt = PROMPT.format(nombre=tema["nombre"], noticias=texto_noticias(tema), limite=LIMITE)
    respuesta = claude_cli.llamar(prompt, modelo=cl["modelo_guion"], esfuerzo=cl.get("esfuerzo_guion"),
                                  esquema=ESQUEMA, tiempo_max=cl.get("tiempo_max_pasada_s", 1800))
    texto = " ".join(respuesta["entradilla"].split()).strip("«»\"' ")
    if not texto:
        raise claude_cli.ErrorClaude("la entradilla ha llegado vacía")
    return texto


def bloque(entradilla, sangria="    "):
    """entradilla: >- con el texto partido en líneas, como las escritas a mano."""
    lineas = textwrap.wrap(entradilla, width=96 - len(sangria) - 2, break_long_words=False,
                           break_on_hyphens=False)
    return [f"{sangria}entradilla: >-"] + [f"{sangria}  {l}" for l in lineas]


def poner_entradilla(texto, slug, nombre, entradilla):
    """config/temas.yaml (como texto, para no perder los comentarios) con la entradilla del tema.

    Si el tema ya está en temas:, se sustituye o se añade su entradilla; si no, se añade al final
    de temas: con su nombre."""
    lineas = texto.split("\n")
    inicio = lineas.index("temas:")
    fin = next((i for i in range(inicio + 1, len(lineas)) if lineas[i] and not lineas[i].startswith(" ")),
               len(lineas))
    while fin - 1 > inicio and (not lineas[fin - 1].strip() or lineas[fin - 1].startswith("#")):
        fin -= 1  # los comentarios y huecos de la sección siguiente se quedan donde están
    clave = next((i for i in range(inicio + 1, fin) if lineas[i] == f"  {slug}:"), None)
    if clave is None:
        nuevas = [f"  {slug}:", f"    nombre: {nombre}"] + bloque(entradilla)
        return "\n".join(lineas[:fin] + nuevas + lineas[fin:])
    final = next((i for i in range(clave + 1, fin) if not lineas[i].startswith("    ")), fin)
    cuerpo = lineas[clave + 1:final]
    # Fuera la entradilla anterior (la clave y sus líneas, más sangradas).
    limpio, saltar = [], False
    for linea in cuerpo:
        if linea.startswith("    entradilla:"):
            saltar = True
            continue
        if saltar and linea.startswith("      "):
            continue
        saltar = False
        limpio.append(linea)
    return "\n".join(lineas[:clave + 1] + limpio + bloque(entradilla) + lineas[final:])


def main():
    parser = argparse.ArgumentParser(description="Entradillas de las páginas de tema, escritas con Claude")
    parser.add_argument("--tema", help="slug del tema que se rehace (aunque ya tenga entradilla)")
    parser.add_argument("--simulacro", action="store_true", help="las enseña sin escribir config/temas.yaml")
    args = parser.parse_args()

    cfg_temas = feed.cargar_temas()
    temas = feed.temas_con_pagina(feed.episodios_publicados(), cfg_temas)
    if args.tema:
        temas = [t for t in temas if t["slug"] == args.tema]
        if not temas:
            sys.exit(f"{args.tema} no es un tema con página (mira docs/temas/ o config/temas.yaml).")
    else:
        temas = [t for t in temas if not t.get("entradilla")]
    if not temas:
        print("Todos los temas con página tienen entradilla: nada que hacer.")
        return

    cl = cargar_yaml("settings.yaml")["claude"]
    hechas = 0
    for tema in temas:
        print(f"{tema['nombre']} ({tema['slug']}, {len(tema['noticias'])} noticias)…", flush=True)
        try:
            entradilla = redactar(tema, cl)
        except claude_cli.ErrorClaude as e:
            print(f"  No se ha podido: {e}")
            continue
        aviso = f"  (ojo: {len(entradilla)} caracteres, más de {LIMITE})" if len(entradilla) > LIMITE else ""
        print(f"  {entradilla}{aviso}\n")
        if not args.simulacro:
            RUTA.write_text(poner_entradilla(RUTA.read_text(encoding="utf-8"), tema["slug"], tema["nombre"],
                                             entradilla), encoding="utf-8")
            hechas += 1
    if hechas:
        print(f"{hechas} {'entradilla escrita' if hechas == 1 else 'entradillas escritas'} en config/temas.yaml. "
              "Revísalas (git diff config/temas.yaml), corrige lo que haga falta, ejecuta `make feed` "
              "y súbelo: la web las recoge en la siguiente regeneración.")


if __name__ == "__main__":
    main()
