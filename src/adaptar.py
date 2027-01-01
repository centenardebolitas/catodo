"""Adapta el episodio en español ya publicado a otra edición (de momento, «en»: Cathode).

Uso:
    python src/adaptar.py --fecha AAAA-MM-DD [--edicion en] [--desde 2]

Dos pasadas de Claude, como las del guion (src/script.py):
  1. Adaptación: guion y notas en el idioma de la edición, con las mismas noticias, el mismo orden y
     los mismos enlaces, y el contexto pensado para su público (config/<edición>/persona.md). Apunta
     todo lo que añade y no está en el español.
  2. Verificación: compara la adaptación con el español, comprueba lo añadido (con WebSearch y
     WebFetch en fuentes oficiales) y devuelve la versión final, corregida.

Deja en episodes/FECHA/<edición>/: guion.md, notas.md, revision.md (lo que conviene mirar) y la
respuesta de cada pasada en pasadas/. No hace falta memoria propia: la del episodio es la española.
Necesita el episodio en español publicado (publicacion.json): se adapta lo que ya ha salido.
"""

import argparse
import json
import sys
from datetime import date

import claude_cli
import comun
import ediciones
from comun import CONFIG, cargar_yaml, enlaces_en_linea
from comun import persona as persona_es

LEER = ["WebFetch", "WebSearch"]

ESQUEMA_ADAPTACION = {
    "type": "object",
    "properties": {
        "guion": {"type": "string"},
        "notas": {"type": "string"},
        "anadido": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["guion", "notas", "anadido"],
}

ESQUEMA_VERIFICACION = {
    "type": "object",
    "properties": {
        "guion": {"type": "string"},
        "notas": {"type": "string"},
        "problemas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "fragmento": {"type": "string"},
                    "tipo": {"type": "string", "enum": ["infiel", "anadido_sin_comprobar", "error", "formato", "idioma"]},
                    "problema": {"type": "string"},
                    "correccion": {"type": "string"},
                    "fuente": {"type": "string"},
                },
                "required": ["fragmento", "tipo", "problema", "correccion"],
            },
        },
        "dudas_para_revisor": {"type": "array", "items": {"type": "string"}},
        "valoracion": {"type": "string"},
    },
    "required": ["guion", "notas", "problemas", "dudas_para_revisor", "valoracion"],
}

ADAPTACION = """Eres el editor de {nombre}, la edición en otro idioma de Cátodo. Adapta el episodio de hoy, que ya se ha publicado en español.

# Cátodo (vale también para {nombre})
{persona_es}

# Lo propio de {nombre}
{persona}

# Episodio en español: guion
{guion}

# Episodio en español: notas
{notas}

# Qué hacer
1. Escribe el guion completo en el idioma de {nombre}: un bloque por cada bloque del español, en el mismo orden, con el formato de "Formato del guion" de {nombre}. Mismas noticias, mismos hechos, mismas cifras, mismas atribuciones y las mismas cautelas («allegedly», la versión de la otra parte). No es una traducción frase a frase: cuéntalo como lo contaría {nombre}, con naturalidad y pensando en su público.
2. Adapta el contexto como dice "Adaptar el contexto". No añadas noticias ni datos que no estén en el español salvo los imprescindibles para ese contexto (una norma europea por su nombre, los teléfonos de ayuda).
3. Escribe las notas en el formato de {nombre}, con los mismos enlaces y en el mismo orden.
4. En "anadido", una línea por cada cosa que hayas añadido o cambiado de sentido respecto al español (un dato de contexto, un teléfono, el nombre de una norma), para que la verificación lo compruebe. Vacío si no hay nada.
5. Usa la apertura, el cierre y la despedida de hoy tal y como dice "Apertura y cierre" y la sección "This episode".
"""

VERIFICACION = """Eres el verificador de {nombre}, la edición en otro idioma de Cátodo. Comprueba la adaptación del episodio de hoy antes de que se grabe y devuelve la versión final, corregida. Sé exigente: un error emitido es mucho peor que un aviso de más.

# Cátodo (vale también para {nombre})
{persona_es}

# Lo propio de {nombre}
{persona}

# El original en español (ya verificado y publicado): guion
{guion_es}

# El original en español: notas
{notas_es}

# La adaptación: guion
{guion}

# La adaptación: notas
{notas}

# Lo que la adaptación dice haber añadido
{anadido}

# Cómo trabajar
1. Fidelidad: cada noticia de la adaptación tiene que decir lo mismo que el español, ni más ni menos: hechos, cifras, nombres, cargos, atribuciones, cautelas sobre personas y acusaciones. Señala como "infiel" lo que cambie, falte o sobre, y corrígelo.
2. Lo añadido: todo lo que no está en el español (lo de la lista de arriba y lo que encuentres tú) se comprueba con WebSearch y WebFetch en fuentes oficiales (la web del organismo, de la norma o del servicio). No abras los artículos de los medios de las notas: lo que cuentan ya está verificado en español. Si algo no se puede confirmar, quítalo ("anadido_sin_comprobar"). Los teléfonos de ayuda, uno a uno, en la web del propio servicio.
3. Forma: la firma y la parte fija del cierre palabra por palabra, la despedida de hoy, el formato de los bloques y de las notas (los mismos enlaces, en una línea separados por « · »), nada que la voz lea mal. Señala los fallos como "formato" y corrígelos.
4. Idioma: frases que suenen a traducción, modismos que no se entiendan en el resto de Europa, chistes que no funcionen o que atribuyan a {nombre}, que es una IA, cuerpo, objetos o vida de humano («my desk», «my coffee»), aunque vengan del español. Señálalos como "idioma" y corrígelos.
5. Devuelve en "guion" y "notas" la versión final con todo corregido (si no hay nada que corregir, la misma), en "problemas" lo que has cambiado y por qué, en "dudas_para_revisor" lo que debería mirar quien lo escuche, y una valoración breve.
"""


def persona_del_dia(edicion, fecha):
    """config/<edición>/persona.md con la despedida de hoy (como comun.persona para el español)."""
    texto = (edicion.config / "persona.md").read_text(encoding="utf-8")
    despedidas = edicion.podcast.get("despedidas") or {}
    viernes = date.fromisoformat(fecha).weekday() >= 4
    despedida = despedidas.get("viernes" if viernes else "semana", "")
    senalada = comun.fecha_senalada(fecha, edicion.config)
    if senalada:
        cuando = {"hoy": "Today is {}", "finde_proximo": "This weekend is {}",
                  "finde_pasado": "This past weekend was {}"}[senalada["cuando"]].format(senalada["nombre"])
        felicitar = f"- {cuando}: greet the listeners right after the signature. For example: \"{senalada['ejemplo']}\"\n"
    else:
        felicitar = "- No holiday greeting today, even if the Spanish episode has one.\n"
    return (f"{texto.rstrip()}\n\n## This episode\n\n"
            f"- The sign-off today is exactly: \"{despedida}\"\n"
            f"{felicitar}"
            f"- The next episode comes out {'on Monday' if viernes else 'tomorrow'}.\n")


def revision(fecha, edicion, adaptacion, verificacion):
    """revision.md: lo que conviene mirar de la adaptación (va en el aviso de ops)."""
    r = [f"# Revisión de {edicion.podcast['titulo']} del {fecha}", "",
         f"**Verificación:** {len(verificacion['problemas'])} problemas corregidos. {verificacion['valoracion']}", ""]
    if adaptacion["anadido"]:
        r += ["## Añadido respecto al español", ""] + [f"- {a}" for a in adaptacion["anadido"]] + [""]
    r += ["## Puntos a comprobar", ""]
    r += [f"{n}. {d}" for n, d in enumerate(verificacion["dudas_para_revisor"], 1)] or ["Nada destacado."]
    if verificacion["problemas"]:
        r += ["", "## Corregido por la verificación", ""]
        r += [f"- **{p['tipo']}**: «{p['fragmento'][:120]}» → {p['problema']} Corrección: {p['correccion']}"
              + (f" ({p['fuente']})" if p.get("fuente") else "") for p in verificacion["problemas"]]
    return "\n".join(r) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Adapta el episodio en español a otra edición")
    parser.add_argument("--fecha", default=date.today().isoformat())
    parser.add_argument("--edicion", default="en", choices=ediciones.adaptaciones())
    parser.add_argument("--desde", type=int, default=1, choices=(1, 2),
                        help="repite a partir de esta pasada, reutilizando la anterior")
    args = parser.parse_args()

    edicion = ediciones.Edicion(args.edicion)
    original = ediciones.Edicion().carpeta(args.fecha)
    if not (original / "publicacion.json").exists():
        sys.exit(f"El episodio en español del {args.fecha} no está publicado: se adapta lo que ya ha salido.")
    guion_es = (original / "guion.md").read_text(encoding="utf-8")
    notas_es = (original / "notas.md").read_text(encoding="utf-8")
    carpeta = edicion.carpeta(args.fecha)
    pasadas = carpeta / "pasadas"
    cl = cargar_yaml("settings.yaml")["claude"]
    nombre = edicion.podcast["titulo"]
    comunes = {"nombre": nombre, "persona_es": persona_es(args.fecha),
               "persona": persona_del_dia(edicion, args.fecha)}

    def pasada(n, etiqueta, prompt, esquema, herramientas=None):
        ruta = pasadas / f"{n:02d}-{etiqueta}.json"
        if n < args.desde and ruta.exists():
            print(f"[{n}/2] {etiqueta}: reutilizo la pasada anterior")
            return json.loads(ruta.read_text(encoding="utf-8"))["structured_output"]
        print(f"[{n}/2] {etiqueta}…", flush=True)
        return claude_cli.llamar(prompt, modelo=cl["modelo_guion"], esfuerzo=cl.get("esfuerzo_guion"),
                                 esquema=esquema, herramientas=herramientas, registro=ruta,
                                 tiempo_max=cl["tiempo_max_pasada_s"])

    try:
        adaptacion = pasada(1, "adaptacion", ADAPTACION.format(guion=guion_es, notas=notas_es, **comunes),
                            ESQUEMA_ADAPTACION)
        verificacion = pasada(2, "verificacion", VERIFICACION.format(
            guion_es=guion_es, notas_es=notas_es, guion=adaptacion["guion"], notas=adaptacion["notas"],
            anadido="\n".join(f"- {a}" for a in adaptacion["anadido"]) or "(nada)", **comunes),
            ESQUEMA_VERIFICACION, LEER)
    except claude_cli.ErrorClaude as e:
        sys.exit(f"\nNo se ha podido adaptar el episodio: {e}")

    guion = verificacion["guion"].strip() + "\n"
    apertura, noticias, cierre = edicion.estructura(guion)
    noticias_es = ediciones.Edicion().estructura(guion_es)[1]
    bloques = len(edicion.bloques_de(guion))
    if not (apertura and cierre and noticias == noticias_es):
        sys.exit(f"La adaptación no tiene la estructura del español ({noticias} noticias frente a {noticias_es}, "
                 f"o le falta «## {edicion.bloques['apertura']}» al principio o «## {edicion.bloques['cierre']}» al "
                 f"final): no se graba. Repite con `python src/adaptar.py --fecha {args.fecha} --edicion {args.edicion}`.")
    (carpeta / "guion.md").write_text(guion, encoding="utf-8")
    (carpeta / "notas.md").write_text(enlaces_en_linea(verificacion["notas"].strip()) + "\n", encoding="utf-8")
    (carpeta / "revision.md").write_text(revision(args.fecha, edicion, adaptacion, verificacion), encoding="utf-8")
    print(f"\n{nombre} del {args.fecha} listo: {bloques} bloques; la verificación ha corregido "
          f"{len(verificacion['problemas'])} cosas y deja {len(verificacion['dudas_para_revisor'])} dudas. "
          f"Revisa {carpeta.relative_to(CONFIG.parent)}/guion.md y revision.md.")


if __name__ == "__main__":
    main()
