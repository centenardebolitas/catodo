"""Cátodo en ops (trabajo catodo.preparar, ops#118 y ops#122): publicación, decisión y respuesta.

Uso (lo lanzan scripts/ops/preparar.sh y scripts/ops/responder.sh):
    python src/ops.py publicar --fecha AAAA-MM-DD
    python src/ops.py preparar --fecha AAAA-MM-DD
    python src/ops.py decision --fecha AAAA-MM-DD
    python src/ops.py responder
    python src/ops.py difundir --fecha AAAA-MM-DD
    python src/ops.py semana [--semana AAAA-Www]
    python src/ops.py edicion --fecha AAAA-MM-DD [--edicion en]

semana: lo del sábado a las 5:00 (el mismo trabajo catodo.preparar: scripts/ops/preparar.sh
lo lanza si es sábado, para compartir credenciales y el token de Threads renovado de su HOME). Escribe el resumen de
la semana que termina (src/semana.py, una pasada de Claude), regenera la web con su página y
deja el commit, que ops empuja a main. Con redes activas que lo admitan (Bluesky, Threads,
Facebook y Telegram), la decisión trae «Difundir en redes» como autoOption (ops#166): ops la abre
ya cerrada con esa opción, sin avisar a Ulises, y en cuanto sale el push la atiende responder,
como la del episodio (el título lleva la semana). Si alguna red falla, responder sale con error
y ops avisa y lo reintenta. Sin redes activas, solo «Visto»: un aviso que ops no abre.

edicion: la adaptación del episodio del día a otra edición (de momento, «en»: Cathode), en su propio
trabajo de ops (scripts/ops/edicion.sh), después de catodo.preparar: necesita el episodio en
español ya en main. Adapta (src/adaptar.py, dos pasadas de Claude), pone la voz y monta
(tts.py y mix.py con --edicion), publica (publish.py --edicion, sin push: lo empuja ops) y abre un
aviso con el enlace y lo que conviene mirar, con «Visto». Retoma como publicar si falla a medias.

publicar: lo de cada mañana desde el 26 de noviembre de 2026. Prepara el episodio
del día como preparar y lo publica solo, sin revisión previa: lo deja como
publicación automática en su memoria, sube el MP3 a R2, regenera feed y web y deja el
commit, que ops empuja a main (commandGitPush). Las personas lo revisan después, al
escucharlo, y se corrige con `make corregir`. Abre un aviso con el enlace y los puntos
a comprobar. Con redes activas, sus opciones son «Difundir en redes» y «No difundir»
(la de por defecto); sin ellas, solo «Visto».
Si una ejecución falla, la siguiente de la misma fecha retoma desde el paso que
falló: lo hecho se guarda fuera del clon, que ops limpia (CATODO_ESTADO; ver pasos).

preparar: lo de `make noche`, paso a paso. El token de Claude que da ops por el
descriptor de OPS_CLAUDE_TOKEN_FD solo se puede leer una vez: se lee aquí, lo
primero, y a los pasos que llaman a Claude (rank y script) se les pasa por un
descriptor nuevo cada vez. Los demás no lo ven.

decision: tras preparar el episodio, sube el MP3 y el guion a una ruta de R2 no
enlazada (revision/<fecha>-<aleatorio>), y deja en OPS_DECISION_FILE la decisión
que ops abre en el móvil: resumen, puntos a comprobar, orden del episodio y los
enlaces para escucharlo y leerlo. Opciones: «Aprobar y programar» y «No publicar»,
que es la de por defecto porque no cambia nada.

difundir: el episodio en las redes activas (src/redes.py). Lo hace responder al elegir
«Difundir en redes»; a mano, para repetirlo (solo publica en las redes que falten).

responder: lo corre ops cuando Ulises contesta. Con un texto (OPS_DECISION_TEXT, sin
opción) aplica el comentario al guion y deja una versión nueva para revisar
(corregir; ver src/comentarios.py). Con una opción (OPS_DECISION_OPTION). Con
«aprobar» deja la aprobación humana en la memoria del episodio y lo programa como
`make programar`, pero sin push: deja el commit y lo empuja ops a la rama
programado. En los dos casos borra el audio y el guion de revisión de R2. Lo que
cuenta va a OPS_REPLY_NOTE_FILE, que ops pone como nota en el hilo. Con «difundir»
publica el episodio en las redes activas; si alguna falla, sale con error y ops lo
reintenta (las ya publicadas no se repiten).
"""

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import claude_cli
import comentarios
import ediciones
import memoria
from comun import EPISODIOS, RAIZ, cargar_env
from comun import persona as persona_del_dia

CARPETA_REVISION = "revision"
OPCION_VISTO = "visto"
OPCION_DIFUNDIR = "difundir"
OPCION_NO_DIFUNDIR = "no-difundir"
OPCION_APROBAR = "aprobar"
OPCION_NO_PUBLICAR = "no-publicar"
OPCIONES = [
    {"key": OPCION_APROBAR, "label": "Aprobar y programar"},
    {"key": OPCION_NO_PUBLICAR, "label": "No publicar"},
]
# Lo que admite ops en el cuerpo de una decisión.
MAX_CUERPO = 10_000
FECHA = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
SEMANA_TITULO = re.compile(r"\bsemana (\d{4}-W\d{2})\b")
# Lo que espera «Difundir en redes» a que el episodio esté en catodo.es (GitHub Pages tarda
# unos minutos tras el push): si se elige nada más llegar el aviso, no falla por eso.
ESPERA_WEB_S = 900


def titulo(fecha):
    """Lo que sale en el push del móvil. Lleva la fecha ISO: la respuesta la saca de aquí."""
    return f"Cátodo {fecha}: revisar y aprobar"


def semana_de_titulo(texto):
    """«2026-W50» del título del aviso del resumen de la semana, o None."""
    encontrada = SEMANA_TITULO.search(texto or "")
    return encontrada.group(1) if encontrada else None


def fecha_de_titulo(texto):
    encontrada = FECHA.search(texto or "")
    return encontrada.group(1) if encontrada else None


def secciones(markdown):
    """{título de sección ##: texto} de un markdown."""
    partes = re.split(r"(?m)^## ", markdown)
    resultado = {"": partes[0].strip()}
    for parte in partes[1:]:
        cabecera, _, cuerpo = parte.partition("\n")
        resultado[cabecera.strip()] = cuerpo.strip()
    return resultado


def cuerpo_decision(fecha, revision_md, url_audio, url_guion, minutos, url_portada=None):
    """El cuerpo de la decisión: lo que hay que mirar, sin «Qué tienes que hacer» (es del Mac)."""
    partes = secciones(revision_md)
    cabecera = re.sub(r"(?m)^# .*\n?", "", partes.get("", "")).strip()
    lineas = [
        f"Episodio del **{fecha}**, unos {minutos:.0f} minutos.",
        "",
        f"- [Escuchar el episodio]({url_audio})",
        f"- [Leer el guion]({url_guion})",
        *([f"- [Ver la portada]({url_portada}) (el guion en emojis)"] if url_portada else []),
        "",
        cabecera,
        "",
        "## Puntos a comprobar",
        "",
        partes.get("Puntos a comprobar", "Nada destacado."),
        "",
        "## Orden del episodio",
        "",
        partes.get("Orden del episodio", ""),
    ]
    if partes.get("Se queda para otro día"):
        lineas += ["", "## Se queda para otro día", "", partes["Se queda para otro día"]]
    lineas += ["", "«Aprobar y programar» deja constancia de tu revisión y lo deja en la rama `programado`. "
                   "«No publicar» no cambia nada. También puedes responder con comentarios "
                   "(«en la noticia 1 añade “presuntamente”»): los aplico y te paso la versión nueva."]
    texto = "\n".join(lineas).strip()
    if len(texto) > MAX_CUERPO:
        aviso = "\n\n(Recortado: el resto, en revision.md del estado del trabajo.)"
        texto = texto[:MAX_CUERPO - len(aviso)].rstrip() + aviso
    return texto


def cliente_r2(env):
    import boto3

    faltan = [v for v in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY") if not env.get(v)]
    if faltan:
        sys.exit(f"Faltan las credenciales de R2: {', '.join(faltan)}.")
    return boto3.client(
        "s3", endpoint_url=f"https://{env['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
        aws_access_key_id=env["R2_ACCESS_KEY_ID"], aws_secret_access_key=env["R2_SECRET_ACCESS_KEY"],
        region_name="auto")


def base_publica(env):
    return env.get("R2_PUBLIC_BASE_URL", "https://audio.catodo.es").rstrip("/")


# (script, si llama a Claude): lo de `make preparar` y `make audio`.
PASOS = [("src/fetch.py", False), ("src/rank.py", True), ("src/script.py", True),
         ("src/tts.py", False), ("src/mix.py", False)]
# Los de una edición adaptada (`make ingles`), todos con --edicion.
PASOS_EDICION = [("src/adaptar.py", True), ("src/tts.py", False), ("src/mix.py", False)]

# Lo ya hecho de cada episodio, fuera del clon: ops lo deja limpio (git reset --hard y
# git clean -ffdx) antes de cada ejecución, y episodes/<fecha>/ desaparecería con todo lo
# que no está en git (noticias, pasadas, bloques de voz). Va en el HOME del trabajo
# (CATODO_ESTADO, ver scripts/ops/lib.sh), que ops conserva. Fuera de ops no se usa.
ESTADO = os.environ.get("CATODO_ESTADO")
HECHOS = ".pasos-hechos.json"
DIAS_ESTADO = 7


def carpeta_estado(fecha):
    return Path(ESTADO) / fecha if ESTADO else None


def origen(fecha, edicion=None):
    """La carpeta del episodio que se guarda y se restaura: la española o la de una edición."""
    return edicion.carpeta(fecha) if edicion else EPISODIOS / fecha


def podar_estado():
    """Borra lo guardado de episodios de hace más de DIAS_ESTADO días."""
    if not ESTADO or not Path(ESTADO).is_dir():
        return
    limite = (date.today() - timedelta(days=DIAS_ESTADO)).isoformat()
    for vieja in Path(ESTADO).iterdir():
        if vieja.is_dir() and FECHA.fullmatch(vieja.name) and vieja.name < limite:
            shutil.rmtree(vieja, ignore_errors=True)


def restaurar(fecha, edicion=None):
    """Si una ejecución anterior de esta fecha falló, devuelve su carpeta del episodio a
    episodes/<fecha>/ y la lista de pasos que terminó. Si no, []."""
    guardada = carpeta_estado(fecha)
    if not guardada or not guardada.is_dir():
        return []
    hechos = json.loads((guardada / HECHOS).read_text(encoding="utf-8")) if (guardada / HECHOS).exists() else []
    shutil.copytree(guardada, origen(fecha, edicion), dirs_exist_ok=True, ignore=shutil.ignore_patterns(HECHOS))
    print(f"Retomo el {fecha} de una ejecución anterior: hechos {', '.join(hechos) or 'ninguno'}.", flush=True)
    return hechos


def guardar(fecha, hechos, edicion=None):
    """Copia episodes/<fecha>/ fuera del clon con los pasos terminados. Se copia entero en
    una carpeta nueva y luego se cambia por la anterior: si se corta a medias, la de antes
    sigue entera."""
    guardada = carpeta_estado(fecha)
    carpeta = origen(fecha, edicion)
    if not guardada or not carpeta.is_dir():
        return
    nueva = guardada.with_name(f"{fecha}.nueva")
    shutil.rmtree(nueva, ignore_errors=True)
    shutil.copytree(carpeta, nueva)
    (nueva / HECHOS).write_text(json.dumps(hechos), encoding="utf-8")
    shutil.rmtree(guardada, ignore_errors=True)
    nueva.rename(guardada)


def olvidar(fecha):
    """El episodio salió bien: relanzar el trabajo vuelve a empezar de cero."""
    guardada = carpeta_estado(fecha)
    if guardada:
        shutil.rmtree(guardada, ignore_errors=True)


def pasos(fecha, token, edicion=None):
    """Los pasos de la preparación, retomando donde se quedó una ejecución anterior que falló:
    los pasos que terminó no se repiten (si falla el montaje, no se rehacen noticias, guion
    ni voz). Lo hecho se guarda aunque el paso falle: tts.py se salta los bloques ya hechos.
    Con una edición, los de su adaptación (PASOS_EDICION) y solo su carpeta."""
    podar_estado()
    hechos = restaurar(fecha, edicion)
    extra = ("--edicion", edicion.codigo) if edicion else ()
    rehacer = False  # rehecho un paso, se rehacen también los siguientes
    try:
        for script, con_claude in (PASOS_EDICION if edicion else PASOS):
            if script in hechos and not rehacer:
                print(f"== {script}: hecho en una ejecución anterior", flush=True)
                continue
            rehacer = True
            hechos = [h for h in hechos if h != script]
            print(f"== {script}", flush=True)
            paso(script, fecha, token if con_claude else None, extra)
            hechos.append(script)
    finally:
        guardar(fecha, hechos, edicion)


def paso(script, fecha, token, extra=()):
    """Un paso de la preparación, en su proceso. Con token, por un descriptor suyo."""
    env = {k: v for k, v in os.environ.items() if k != "OPS_CLAUDE_TOKEN_FD"}
    abrir = {}
    leer = None
    if token:
        leer, escribir = os.pipe()
        os.write(escribir, f"{token}\n".encode())
        os.close(escribir)
        env["OPS_CLAUDE_TOKEN_FD"] = str(leer)
        abrir["pass_fds"] = (leer,)
    try:
        resultado = subprocess.run([sys.executable, script, "--fecha", fecha, *extra], cwd=RAIZ, env=env, **abrir)
    finally:
        if leer is not None:
            os.close(leer)
    if resultado.returncode != 0:
        sys.exit(f"{script} ha fallado (código {resultado.returncode}).")


def preparar(fecha):
    token = claude_cli.token_ops()  # lo primero: luego ya no se puede leer
    pasos(fecha, token)
    portada(fecha)
    decision(fecha)
    olvidar(fecha)


def publicar(fecha):
    """Prepara el episodio del día y lo publica solo (commit sin push: lo empuja ops)."""
    token = claude_cli.token_ops()  # lo primero: luego ya no se puede leer
    pasos(fecha, token)
    portada(fecha)
    memoria.publicacion_automatica(fecha, "Publicado solo tras las comprobaciones automáticas; "
                                          "lo revisan personas después, al escucharlo.")
    print("== src/publish.py", flush=True)
    python("src/publish.py", "--fecha", fecha, "--sin-push")
    aviso_publicado(fecha)
    olvidar(fecha)


def edicion(fecha, codigo):
    """La adaptación del episodio del día (trabajo aparte de ops, scripts/ops/edicion.sh): la prepara,
    la publica (commit sin push: lo empuja ops) y deja el aviso."""
    token = claude_cli.token_ops()  # lo primero: luego ya no se puede leer
    ed = ediciones.Edicion(codigo)
    if not (EPISODIOS / fecha / "publicacion.json").exists():
        sys.exit(f"El episodio en español del {fecha} no está en main: {ed.podcast['titulo']} sale después. "
                 "Si catodo.preparar ha fallado o aún no ha terminado, relánzalo cuando lo haya hecho.")
    pasos(fecha, token, ed)
    portada(fecha, ed)
    print("== src/publish.py", flush=True)
    python("src/publish.py", "--fecha", fecha, "--edicion", codigo, "--sin-push")
    aviso_edicion(fecha, ed)
    olvidar(fecha)


def titulo_edicion(fecha, ed):
    return f"{ed.podcast['titulo']} {fecha}: publicado"


def cuerpo_aviso_edicion(fecha, ed, revision_md, publicacion, rama):
    """El aviso de la adaptación publicada: los enlaces y lo que conviene mirar al escucharla."""
    partes = secciones(revision_md)
    cabecera = re.sub(r"(?m)^# .*\n?", "", partes.get("", "")).strip()
    web = ed.podcast["web"].rstrip("/")
    lineas = [
        f"{ed.podcast['titulo']}, episodio {publicacion['numero']} del **{fecha}**, unos "
        f"{publicacion.get('duracion_s', 0) / 60:.0f} minutos. Publicado solo: ops lo empuja a `{rama}`.",
        "",
        f"- [Escuchar el episodio]({publicacion['url_audio']})",
        f"- [Página del episodio]({web}/{ed.podcast.get('carpeta_web', 'episodios')}/{fecha}.html)",
        "",
        cabecera,
        "",
        "## Puntos a comprobar al escucharlo",
        "",
        partes.get("Puntos a comprobar", "Nada destacado."),
    ]
    if partes.get("Añadido respecto al español"):
        lineas += ["", "## Añadido respecto al español", "", partes["Añadido respecto al español"]]
    texto = "\n".join(lineas).strip()
    if len(texto) > MAX_CUERPO:
        aviso = "\n\n(Recortado: el resto, en revision.md del estado del trabajo.)"
        texto = texto[:MAX_CUERPO - len(aviso)].rstrip() + aviso
    return texto


def aviso_edicion(fecha, ed):
    """Deja en OPS_DECISION_FILE el aviso de la adaptación publicada, con «Visto»."""
    destino = os.environ.get("OPS_DECISION_FILE")
    if not destino:
        print("Sin OPS_DECISION_FILE: no dejo aviso (fuera de ops).")
        return
    carpeta = ed.carpeta(fecha)
    revision = carpeta / "revision.md"
    publicacion = json.loads((carpeta / "publicacion.json").read_text(encoding="utf-8"))
    cuerpo = cuerpo_aviso_edicion(fecha, ed, revision.read_text(encoding="utf-8") if revision.exists() else "",
                                  publicacion, os.environ.get("OPS_GIT_PUSH", "main"))
    datos = {"message": cuerpo,
             "decision": {"title": titulo_edicion(fecha, ed), "options": [{"key": OPCION_VISTO, "label": "Visto"}],
                          "defaultOption": OPCION_VISTO, "allowFreeText": False}}
    Path(destino).write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    print(f"Aviso listo para ops: {titulo_edicion(fecha, ed)}")


def difundir(fecha, esperar=ESPERA_WEB_S):
    """El episodio en las redes activas (src/redes.py). Falla si alguna red falla, para que
    ops lo avise y lo reintente; las demás se publican igual. Devuelve los resultados."""
    import redes
    resultados = redes.difundir(fecha, esperar=esperar)
    fallos = {r: v["error"] for r, v in resultados.items() if "error" in v}
    if fallos:
        sys.exit("Han fallado: " + "; ".join(f"{r}: {e}" for r, e in fallos.items()))
    return resultados


def resumen_semana(nombre):
    """Escribe el resumen de la semana, regenera la web y deja el commit (sin push: lo empuja ops).

    Si una ejecución anterior escribió el resumen y luego falló, se usa ese (está en
    CATODO_ESTADO, fuera del clon que ops limpia): no se gasta otra pasada de Claude."""
    import feed
    import semana

    claude_cli.token_ops()  # lo primero: luego ya no se puede leer
    ruta = semana.SEMANAS / f"{nombre}.json"
    guardado = Path(ESTADO) / f"semana-{nombre}.json" if ESTADO else None
    if ruta.exists():
        print(f"El resumen de {nombre} ya está escrito: solo regenero la web.", flush=True)
    elif guardado and guardado.exists():
        print(f"Retomo el resumen de {nombre} de una ejecución anterior.", flush=True)
        semana.SEMANAS.mkdir(exist_ok=True)
        shutil.copy(guardado, ruta)
    else:
        print(f"== src/semana.py ({nombre})", flush=True)
        semana.escribir(nombre)
        if guardado:
            guardado.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ruta, guardado)
    print("== src/feed.py", flush=True)
    feed.generar_todo()
    subprocess.run(["git", "add", "docs", str(ruta.relative_to(RAIZ))], cwd=RAIZ, check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=RAIZ).returncode:
        subprocess.run(["git", "commit", "-q", "-m", f"Resumen de la semana {nombre}"], cwd=RAIZ, check=True)
    aviso_semana(nombre)
    if guardado:
        guardado.unlink(missing_ok=True)


def redes_semana():
    """Las redes activas del resumen, o None si no se han podido leer."""
    try:  # el resumen ya está publicado: nada de aquí puede tumbar el aviso
        import redes
        return redes.activas_semana()
    except Exception as e:  # noqa: BLE001
        print(f"Aviso: no se han podido leer las redes activas ({e}).")
        return None


def decision_semana(nombre, activas):
    """Con redes activas (o sin saber cuáles, si no se han podido leer), «Difundir en redes» se
    aplica sola (autoOption, ops#166): el resumen es texto y no hace falta revisarlo. ops abre la
    decisión ya cerrada, sin aviso, y responder la difunde tras el push; si falla (también si no
    se pueden leer las redes), sale con error y ops avisa. Sin redes activas, solo «Visto», que ops
    no abre (un aviso sin nada que decidir)."""
    decision = {"title": titulo_semana(nombre), "allowFreeText": False}
    if activas == []:
        return {**decision, "options": [{"key": OPCION_VISTO, "label": "Visto"}], "defaultOption": OPCION_VISTO}
    return {**decision,
            "options": [{"key": OPCION_DIFUNDIR, "label": "Difundir en redes"},
                        {"key": OPCION_NO_DIFUNDIR, "label": "No difundir"}],
            "defaultOption": OPCION_NO_DIFUNDIR, "autoOption": OPCION_DIFUNDIR}


def cuerpo_aviso_semana(nombre, resumen, url, redes_activas=()):
    temas = "\n".join(f"- {t['nombre']} ({len(t['noticias'])} noticias)" for t in resumen["temas"])
    lineas = [
        f"Resumen de la semana **{nombre}**: «{resumen['titulo']}». Publicado solo: ops lo empuja a "
        f"`{os.environ.get('OPS_GIT_PUSH', 'main')}` y en unos minutos está en catodo.es.",
        "",
        f"- [Leer el resumen]({url})",
        "",
        resumen["entradilla"],
        "",
        "## Temas",
        "",
        temas,
        "",
        f"Y {len(resumen['breves'])} breves.",
        "",
        *([f"En cuanto esté en la web se difunde solo en {', '.join(nombre_red(r) for r in redes_activas)}. "
           "Solo te avisa ops si falla alguna red.", ""] if redes_activas else []),
        *(["No se han podido leer las redes activas: se intenta difundir igual y, si falla, te avisa ops.", ""]
          if redes_activas is None else []),
        "Si algo no cuadra, corrige el episodio de ese día con `make corregir` y vuelve a escribir el "
        f"resumen con `make semana SEMANA={nombre}`.",
    ]
    return "\n".join(lineas).strip()[:MAX_CUERPO]


def aviso_semana(nombre):
    """Deja en OPS_DECISION_FILE el aviso del resumen publicado. Con redes activas, la difusión
    se aplica sola (decision_semana): Ulises no recibe nada salvo que falle."""
    import semana
    destino = os.environ.get("OPS_DECISION_FILE")
    if not destino:
        print("Sin OPS_DECISION_FILE: no dejo aviso (fuera de ops).")
        return
    from comun import cargar_yaml
    resumen = json.loads((semana.SEMANAS / f"{nombre}.json").read_text(encoding="utf-8"))
    activas = redes_semana()
    datos = {
        "message": cuerpo_aviso_semana(nombre, resumen, semana.url(cargar_yaml("podcast.yaml"), nombre), activas),
        "decision": decision_semana(nombre, activas),
    }
    Path(destino).write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    print(f"Aviso listo para ops: {titulo_semana(nombre)}"
          + (" (se difunde solo)" if "autoOption" in datos["decision"] else ""))


def titulo_semana(nombre):
    """Lo que sale en el push del móvil. Lleva la semana: la respuesta la saca de aquí."""
    return f"Cátodo semana {nombre}: publicado"


def difundir_semana(nombre, esperar=ESPERA_WEB_S):
    """El resumen de la semana en las redes activas que lo admiten. Falla (código distinto de 0)
    si alguna red falla, para que ops avise de la respuesta fallida y la reintente; las demás se
    publican igual y, apuntadas en R2, el reintento no las repite."""
    import redes
    resultados = redes.difundir_semana(nombre, esperar=esperar)
    fallos = {r: v["error"] for r, v in resultados.items() if "error" in v}
    if fallos:
        sys.exit("Han fallado: " + "; ".join(f"{r}: {e}" for r, e in fallos.items()))
    return resultados


def lineas_difusion(resultados):
    return [(f"- {nombre_red(r)}: {v['url']}" if v.get("url") else f"- {nombre_red(r)}: publicado")
            + (f" (sin el comentario con el enlace: {v['comentario_error']})" if v.get("comentario_error") else "")
            + (f" (con la portada en vez del vídeo: {v['video_error']})" if v.get("sin_video") else "")
            + (" (lo publica Buffer, pero aún no había salido: compruébalo en publish.buffer.com)" if v.get("pendiente") else "")
            + (f" (sin entrar en el pódcast: {v['podcast_error']})" if v.get("podcast_error") else "")
            for r, v in resultados.items()]


def responder_semana(nombre, opcion, nota):
    if opcion == OPCION_DIFUNDIR:
        lineas = lineas_difusion(difundir_semana(nombre))
        nota(f"Resumen de la semana {nombre} difundido en redes.\n\n" + "\n".join(lineas) if lineas
             else f"El resumen de la semana {nombre} ya estaba en todas las redes activas: no he publicado nada.")
    elif opcion in (OPCION_VISTO, OPCION_NO_DIFUNDIR):
        nota(f"Visto el resumen de la semana {nombre}.")
    else:
        nota(f"Opción «{opcion}» para el resumen de la semana {nombre}: no he hecho nada.")


def cuerpo_aviso(fecha, revision_md, publicacion, rama, redes_activas=()):
    """El aviso de un episodio que ya ha salido: el enlace y lo que conviene mirar al escucharlo."""
    partes = secciones(revision_md)
    cabecera = re.sub(r"(?m)^# .*\n?", "", partes.get("", "")).strip()
    minutos = publicacion.get("duracion_s", 0) / 60
    lineas = [
        f"Episodio {publicacion['numero']} del **{fecha}**, unos {minutos:.0f} minutos. "
        f"Publicado solo: ops lo empuja a `{rama}` y en unos minutos está en catodo.es y en las apps.",
        "",
        f"- [Escuchar el episodio]({publicacion['url_audio']})",
        f"- [Página del episodio](https://catodo.es/episodios/{fecha}.html)",
        "",
        cabecera,
        "",
        *([f"«Difundir en redes» lo publica en {', '.join(nombre_red(r) for r in redes_activas)}; "
           "«No difundir» no hace nada.", ""] if redes_activas else []),
        "## Puntos a comprobar al escucharlo",
        "",
        partes.get("Puntos a comprobar", "Nada destacado."),
        "",
        "## Orden del episodio",
        "",
        partes.get("Orden del episodio", ""),
        "",
        "Si algo no cuadra, corrígelo con `make corregir`: va a las notas del episodio y se menciona en el siguiente.",
    ]
    texto = "\n".join(lineas).strip()
    if len(texto) > MAX_CUERPO:
        aviso = "\n\n(Recortado: el resto, en revision.md del estado del trabajo.)"
        texto = texto[:MAX_CUERPO - len(aviso)].rstrip() + aviso
    return texto


def nombre_red(red):
    return {"youtube": "YouTube"}.get(red, red.capitalize())


def redes_activas():
    try:  # el episodio ya está publicado: nada de aquí puede tumbar el aviso
        import redes
        return redes.activas()
    except Exception as e:  # noqa: BLE001
        print(f"Aviso: no se han podido leer las redes activas ({e}).")
        return []


def opciones_aviso(activas=None):
    """Con redes activas, «Difundir en redes» y «No difundir» (la de por defecto, que no
    cambia nada); sin ellas, solo «Visto»."""
    activas = redes_activas() if activas is None else activas
    if not activas:
        return [{"key": OPCION_VISTO, "label": "Visto"}]
    return [{"key": OPCION_DIFUNDIR, "label": "Difundir en redes"},
            {"key": OPCION_VISTO, "label": "No difundir"}]


def titulo_publicado(fecha):
    return f"Cátodo {fecha}: publicado"


def informe_audiencia(fecha):
    """El primer lunes de mes, el aviso pide las cifras de los paneles del mes anterior y admite
    contestar con ellas (src/audiencia.py). «La semana en cifras» ya no va aquí: la manda su
    propio trabajo, catodo.audiencia, para que el histórico no dependa del episodio. El episodio
    ya está publicado: si esto falla, el aviso sale sin ello y lo dice."""
    try:
        import audiencia
        return audiencia.seccion_aviso(fecha)
    except Exception as e:  # noqa: BLE001
        print(f"Aviso: sin la petición de cifras de audiencia ({e}).")
        return f"Las cifras de los paneles: no ha salido la petición ({str(e)[:300]}).", False


def con_informe(cuerpo, informe):
    """El cuerpo del aviso con el informe detrás, sin pasar de MAX_CUERPO (se recorta el informe)."""
    if not informe:
        return cuerpo
    texto = f"{cuerpo}\n\n{informe}"
    if len(texto) > MAX_CUERPO:
        aviso = "\n\n(Recortado: el informe entero, con `python src/audiencia.py`.)"
        texto = texto[:MAX_CUERPO - len(aviso)].rstrip() + aviso
    return texto


def cifras_del_aviso(fecha, texto, env):
    """Apunta las cifras de los paneles que Ulises contesta al aviso del primer lunes de mes."""
    import audiencia
    return audiencia.apuntar_cifras(env, texto, audiencia.mes_anterior(date.fromisoformat(fecha)))


def texto_con_opcion(hilo):
    """Lo último que ha escrito Ulises junto a una opción, si algo."""
    return next((m.get("body").strip() for m in reversed(hilo.get("messages", []))
                 if m.get("author") == "user" and m.get("optionKey") and (m.get("body") or "").strip()), None)


def aviso_publicado(fecha):
    """Deja en OPS_DECISION_FILE el aviso del episodio publicado (ver opciones_aviso)."""
    destino = os.environ.get("OPS_DECISION_FILE")
    if not destino:
        print("Sin OPS_DECISION_FILE: no dejo aviso (fuera de ops).")
        return
    carpeta = EPISODIOS / fecha
    revision = carpeta / "revision.md"
    publicacion = json.loads((carpeta / "publicacion.json").read_text(encoding="utf-8"))
    activas = redes_activas()
    informe, pide_cifras = informe_audiencia(fecha)
    cuerpo = cuerpo_aviso(fecha, revision.read_text(encoding="utf-8") if revision.exists() else "",
                          publicacion, os.environ.get("OPS_GIT_PUSH", "main"), activas)
    datos = {
        "message": con_informe(cuerpo, informe),
        "decision": {"title": titulo_publicado(fecha), "options": opciones_aviso(activas),
                     "defaultOption": OPCION_VISTO, "allowFreeText": pide_cifras},
    }
    Path(destino).write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    print(f"Aviso listo para ops: Cátodo {fecha}: publicado")


def portada(fecha, ed=None):
    """La portada del episodio (src/portada_episodio.py; la de una edición, con los emojis del
    español en su color). Si falla, el episodio sigue sin ella: no es motivo para quedarse sin
    programa (publish.py solo la sube si existe)."""
    ed = ed or ediciones.Edicion()
    carpeta = EPISODIOS / fecha if ed.original else EPISODIOS / fecha / ed.codigo
    print("== src/portada_episodio.py", flush=True)
    resultado = subprocess.run([sys.executable, "src/portada_episodio.py", "--fecha", fecha, "--edicion", ed.codigo],
                               cwd=RAIZ)
    if resultado.returncode != 0:
        print(f"Aviso: no se ha podido hacer la portada (código {resultado.returncode}); el episodio irá sin ella.",
              flush=True)
        for nombre in ("portada.jpg", "portada-web.jpg"):
            (carpeta / nombre).unlink(missing_ok=True)


def decision(fecha):
    import publish  # ffprobe y la comprobación de la URL

    carpeta = EPISODIOS / fecha
    mp3 = carpeta / f"catodo-{fecha}.mp3"
    revision = carpeta / "revision.md"
    guion = carpeta / "guion.md"
    for ruta in (mp3, revision, guion):
        if not ruta.exists():
            sys.exit(f"Falta {ruta.relative_to(RAIZ)}: la preparación no ha terminado.")
    destino = os.environ.get("OPS_DECISION_FILE")
    if not destino:
        sys.exit("Falta OPS_DECISION_FILE: esto lo lanza ops (scripts/ops/preparar.sh).")

    env = cargar_env()
    url_audio, url_guion = subir_revision(carpeta, fecha, env)
    datos = {
        "message": cuerpo_decision(fecha, revision.read_text(encoding="utf-8"), url_audio, url_guion,
                                   publish.duracion(mp3) / 60, url_portada_revision(carpeta, env)),
        "decision": decision_episodio(fecha),
    }
    Path(destino).write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    print(f"Decisión lista para ops: {titulo(fecha)}")


def decision_episodio(fecha):
    """Las opciones de siempre, y texto libre para los comentarios (ops los atiende con responder)."""
    return {"title": titulo(fecha), "options": OPCIONES, "defaultOption": OPCION_NO_PUBLICAR,
            "allowFreeText": True}


def subir_revision(carpeta, fecha, env):
    """Sube el MP3 y el guion a una ruta nueva no enlazada de R2 (borra la anterior). Devuelve sus URL."""
    import publish

    borrar_revision(carpeta, env)
    mp3 = carpeta / f"catodo-{fecha}.mp3"
    bucket = env.get("R2_BUCKET", "catodo-audio")
    prefijo = f"{CARPETA_REVISION}/{fecha}-{secrets.token_urlsafe(16)}"
    claves = {"audio": f"{prefijo}.mp3", "guion": f"{prefijo}-guion.txt"}
    r2 = cliente_r2(env)
    # Sin caché: es una ruta de un solo uso, y se borra al contestar.
    r2.upload_file(str(mp3), bucket, claves["audio"], ExtraArgs={
        "ContentType": "audio/mpeg", "CacheControl": "private, no-store"})
    r2.upload_file(str(carpeta / "guion.md"), bucket, claves["guion"], ExtraArgs={
        "ContentType": "text/plain; charset=utf-8", "CacheControl": "private, no-store"})
    if (carpeta / "portada-web.jpg").exists():
        claves["portada"] = f"{prefijo}-portada.jpg"
        r2.upload_file(str(carpeta / "portada-web.jpg"), bucket, claves["portada"], ExtraArgs={
            "ContentType": "image/jpeg", "CacheControl": "private, no-store"})
    (carpeta / "revision-ops.json").write_text(json.dumps(claves), encoding="utf-8")
    url_audio = f"{base_publica(env)}/{claves['audio']}"
    publish.comprobar_url(url_audio, mp3.stat().st_size)
    return url_audio, f"{base_publica(env)}/{claves['guion']}"


def url_portada_revision(carpeta, env):
    """La URL de la portada que subió subir_revision, o None si no hay."""
    ruta = carpeta / "revision-ops.json"
    clave = json.loads(ruta.read_text(encoding="utf-8")).get("portada") if ruta.exists() else None
    return f"{base_publica(env)}/{clave}" if clave else None


def borrar_revision(carpeta, env):
    """Borra de R2 el audio y el guion de revisión, si los hay. No falla si ya no están."""
    ruta = carpeta / "revision-ops.json"
    if not ruta.exists():
        return
    claves = json.loads(ruta.read_text(encoding="utf-8"))
    r2 = cliente_r2(env)
    for clave in claves.values():
        r2.delete_object(Bucket=env.get("R2_BUCKET", "catodo-audio"), Key=clave)
    ruta.unlink()


def python(*argumentos):
    subprocess.run([sys.executable, *argumentos], cwd=RAIZ, check=True)


def corregir(fecha, comentario, hilo, nota):
    """Aplica un comentario de Ulises y deja la ronda nueva en OPS_DECISION_ROUND_FILE.

    Se puede repetir: si systemd lo reintenta (falló la voz, R2 u ops), el comentario
    ya aplicado no se vuelve a aplicar (comentarios-ops/<mensaje>.json), y la voz, el
    montaje y la subida se rehacen siempre (tts.py y mix.py van por caché): lo que se
    enseña es siempre lo que hay en guion.md.
    """
    import publish
    import script
    from comun import CONFIG, cargar_yaml, enlaces_en_linea
    from reservas import Reservas

    carpeta = EPISODIOS / fecha
    guion_ruta, notas_ruta = carpeta / "guion.md", carpeta / "notas.md"
    if not guion_ruta.exists() or not (carpeta / f"catodo-{fecha}.mp3").exists():
        nota(f"El episodio del {fecha} ya no está en ops (lo ha limpiado una preparación posterior): "
             "no puedo aplicar el comentario.")
        return
    anteriores = comentarios.comentarios_anteriores(hilo)
    version = len(anteriores) + 2  # la 1 es la de la preparación
    hecho_ruta = carpeta / "comentarios-ops" / f"{comentarios.clave_comentario(hilo)}.json"
    if hecho_ruta.exists():
        print("Comentario ya aplicado en un intento anterior: rehago la voz y la subida.", flush=True)
        hecho = json.loads(hecho_ruta.read_text(encoding="utf-8"))
    else:
        ajustes = cargar_yaml("settings.yaml")
        cl = ajustes["claude"]
        persona = persona_del_dia(fecha)
        escaleta_ruta = carpeta / "escaleta.json"
        escaleta = (script.json_bonito(script.preparar_escaleta(json.loads(escaleta_ruta.read_text(encoding="utf-8")),
                                                                Reservas()))
                    if escaleta_ruta.exists() else "(no está)")
        guion = guion_ruta.read_text(encoding="utf-8")
        notas = notas_ruta.read_text(encoding="utf-8") if notas_ruta.exists() else ""
        emojis_ruta = carpeta / "emojis.txt"
        emojis = emojis_ruta.read_text(encoding="utf-8").strip() if emojis_ruta.exists() else ""

        print("Aplicando el comentario…", flush=True)
        correccion = claude_cli.llamar(
            comentarios.CORRECCION.format(persona=persona, escaleta=escaleta, comentario=comentario,
                                          anteriores="\n\n".join(anteriores) or "(ninguno)", guion=guion, notas=notas,
                                          emojis=emojis or "(no hay)", reglas_emojis=script.reglas_emojis()),
            modelo=cl["modelo_guion"], esfuerzo=cl.get("esfuerzo_guion"), esquema=comentarios.ESQUEMA_CORRECCION,
            herramientas=script.LEER_FUENTES, registro=carpeta / "pasadas" / f"comentario-{version}.json",
            tiempo_max=cl["tiempo_max_pasada_s"])
        nuevo = correccion["guion"].strip() + "\n"
        notas_nuevas = (enlaces_en_linea(correccion["notas"].strip()) + "\n") if correccion["notas"].strip() else notas
        cambios_texto = comentarios.diferencias(guion, nuevo) + "\n" + comentarios.diferencias(notas, notas_nuevas)
        problemas = []
        # Siempre que cambie algo: lo que diga el modelo de sí mismo no basta.
        if cambios_texto.strip():
            print("Verificando lo que ha cambiado…", flush=True)
            verificacion = claude_cli.llamar(
                script.VERIFICACION.format(persona=persona, escaleta=escaleta, guion=nuevo)
                + comentarios.VERIFICAR_CAMBIOS.format(diferencias=cambios_texto),
                modelo=cl["modelo_guion"], esfuerzo=cl.get("esfuerzo_guion"), esquema=script.ESQUEMA_VERIFICACION,
                herramientas=script.LEER_FUENTES,
                registro=carpeta / "pasadas" / f"comentario-{version}-verificacion.json",
                tiempo_max=cl["tiempo_max_pasada_s"])
            problemas = verificacion["problemas"]
        hecho = {"version": version, "correccion": correccion, "problemas": problemas,
                 "bloques": comentarios.bloques_cambiados(guion, nuevo),
                 "notas_cambiadas": comentarios.diferencias(notas, notas_nuevas)}
        guion_ruta.write_text(nuevo, encoding="utf-8")
        notas_ruta.write_text(notas_nuevas, encoding="utf-8")
        script.escribir_emojis(carpeta, correccion.get("emojis", []))
        comentarios.actualizar_memoria(carpeta / "memoria.json", correccion)
        with open(carpeta / "revision.md", "a", encoding="utf-8") as f:
            f.write(comentarios.apunte_revision(version, comentario, correccion, problemas))
        hecho_ruta.parent.mkdir(exist_ok=True)
        hecho_ruta.write_text(json.dumps(hecho, ensure_ascii=False), encoding="utf-8")

    # Siempre: tts.py solo rehace los bloques cuyo texto ha cambiado.
    python("src/tts.py", "--fecha", fecha)
    python("src/mix.py", "--fecha", fecha)
    portada(fecha)  # por si el comentario ha cambiado el guion en emojis
    env = cargar_env()
    url_audio, url_guion = subir_revision(carpeta, fecha, env)
    mp3 = carpeta / f"catodo-{fecha}.mp3"
    ronda = {
        "message": comentarios.mensaje_ronda(fecha, hecho["version"], hecho["correccion"], hecho["problemas"],
                                             hecho["bloques"], url_audio, url_guion, publish.duracion(mp3) / 60,
                                             hecho["notas_cambiadas"], url_portada_revision(carpeta, env)),
        "decision": decision_episodio(fecha),
    }
    Path(os.environ["OPS_DECISION_ROUND_FILE"]).write_text(json.dumps(ronda, ensure_ascii=False), encoding="utf-8")
    print(ronda["message"])


def nota_de_aprobacion(hilo, id_decision):
    """La nota de la aprobación: lo que haya escrito Ulises junto a la opción, como NOTA= en el Mac."""
    texto = next((m.get("body") for m in reversed(hilo.get("messages", []))
                  if m.get("author") == "user" and m.get("optionKey") and (m.get("body") or "").strip()), None)
    base = f"Aprobado en ops (decisión {id_decision}), tras revisar los puntos a comprobar y escuchar el audio."
    return f"{base} {texto.strip()}" if texto else base


def responder():
    opcion = os.environ.get("OPS_DECISION_OPTION")
    texto = os.environ.get("OPS_DECISION_TEXT")
    id_decision = os.environ.get("OPS_DECISION_ID", "?")
    nota_ruta = os.environ.get("OPS_REPLY_NOTE_FILE")
    with open(os.environ["OPS_DECISION_JSON"], encoding="utf-8") as f:
        hilo = json.load(f)
    if not (opcion or texto) or not nota_ruta:
        sys.exit("Faltan OPS_DECISION_OPTION (o OPS_DECISION_TEXT) u OPS_REPLY_NOTE_FILE: esto lo lanza ops.")

    def nota(texto):
        Path(nota_ruta).write_text(texto, encoding="utf-8")
        print(texto)

    semana = semana_de_titulo(hilo.get("title"))
    if semana:
        responder_semana(semana, opcion, nota)
        return
    for codigo in ediciones.adaptaciones():  # el aviso de una adaptación solo tiene «Visto»
        ed = ediciones.Edicion(codigo)
        if (hilo.get("title") or "").startswith(f"{ed.podcast['titulo']} "):
            nota(f"Visto: {hilo['title'].removesuffix(': publicado')}.")
            return
    fecha = fecha_de_titulo(hilo.get("title"))
    if not fecha:
        nota(f"No sé de qué episodio es «{hilo.get('title')}»: no he hecho nada.")
        return
    carpeta = EPISODIOS / fecha
    env = cargar_env()

    publicado = hilo.get("title") == titulo_publicado(fecha)
    extra = ""
    junto = texto_con_opcion(hilo) if publicado and opcion else None
    if junto and re.search(r"\d", junto):  # las cifras del mes, escritas junto a una opción
        try:
            extra = "\n\n" + cifras_del_aviso(fecha, junto, env)
        except Exception as e:  # noqa: BLE001  que no estorbe a la opción elegida
            extra = f"\n\nNo he podido apuntar las cifras: {e}"
    if opcion == OPCION_VISTO:
        nota(f"Visto el episodio del {fecha}.{extra}")
        return
    if opcion == OPCION_NO_DIFUNDIR:  # avisos abiertos antes de que la difusión dependiera de la decisión
        nota(f"No se difunde el episodio del {fecha} en redes.")
        return
    if opcion == OPCION_DIFUNDIR:
        # Si alguna red falla, sale con error: ops lo reintenta y solo se repiten las que faltan.
        lineas = lineas_difusion(difundir(fecha))
        nota((f"Episodio del {fecha} difundido en redes.\n\n" + "\n".join(lineas) if lineas
              else f"El episodio del {fecha} ya estaba en todas las redes activas: no he publicado nada.") + extra)
        return
    if not opcion and publicado:
        # Al aviso de un episodio ya publicado solo se contesta con texto el primer lunes de
        # mes, para dar las cifras de los paneles (src/audiencia.py).
        nota(cifras_del_aviso(fecha, texto, env))
        return
    if not opcion:
        # Un comentario: el texto no autoriza a publicar, solo a preparar otra versión.
        corregir(fecha, texto, hilo, nota)
        return
    if opcion == OPCION_NO_PUBLICAR:
        borrar_revision(carpeta, env)
        nota(f"No se publica el episodio del {fecha}. Se ha borrado el audio de revisión.")
        return
    if opcion != OPCION_APROBAR:
        nota(f"Opción desconocida «{opcion}»: no he hecho nada.")
        return

    mem = memoria.leer(fecha)
    if mem is None or not (carpeta / f"catodo-{fecha}.mp3").exists():
        # Lo limpió una preparación posterior: repetir no lo arregla.
        nota(f"El episodio del {fecha} ya no está en ops (lo ha limpiado una preparación posterior): "
             "no se ha programado nada.")
        return
    memoria.aprobar(fecha, nota_de_aprobacion(hilo, id_decision))
    # Como `make programar`, sin push: el commit lo empuja ops a la rama programado.
    python("src/tts.py", "--fecha", fecha)
    python("src/mix.py", "--fecha", fecha)
    python("src/publish.py", "--fecha", fecha, "--programar", "--sin-push")
    borrar_revision(carpeta, env)
    publicacion = json.loads((carpeta / "publicacion.json").read_text(encoding="utf-8"))
    rama = os.environ.get("OPS_GIT_PUSH", "programado")
    nota(f"Aprobado y listo. Episodio {publicacion['numero']} ({fecha}), "
         f"[audio definitivo]({publicacion['url_audio']}). ops lo empuja a `{rama}`; para publicarlo, "
         "pásalo a main a mano: Actions › Publicar episodio programado › Run workflow.")


def main():
    parser = argparse.ArgumentParser(description="Cátodo en ops: decisión y respuesta")
    ordenes = parser.add_subparsers(dest="orden", required=True)
    solo = ordenes.add_parser("publicar", help="prepara el episodio del día y lo publica solo (lo empuja ops)")
    solo.add_argument("--fecha", required=True)
    todo = ordenes.add_parser("preparar", help="prepara el episodio y deja la decisión para ops")
    todo.add_argument("--fecha", required=True)
    abrir = ordenes.add_parser("decision", help="sube el audio de revisión y deja la decisión para ops")
    abrir.add_argument("--fecha", required=True)
    ordenes.add_parser("responder", help="aplica la opción que ha elegido Ulises")
    redes_ = ordenes.add_parser("difundir", help="publica el episodio del día en las redes activas")
    redes_.add_argument("--fecha", required=True)
    resumen = ordenes.add_parser("semana", help="escribe y publica el resumen de la semana (lo empuja ops)")
    resumen.add_argument("--semana", help="AAAA-Www (por defecto, la que termina el viernes más reciente)")
    adaptar = ordenes.add_parser("edicion", help="adapta el episodio del día a otra edición y la publica (lo empuja ops)")
    adaptar.add_argument("--fecha", required=True)
    adaptar.add_argument("--edicion", default="en", choices=ediciones.adaptaciones())
    args = parser.parse_args()
    if args.orden == "publicar":
        publicar(args.fecha)
    elif args.orden == "preparar":
        preparar(args.fecha)
    elif args.orden == "decision":
        decision(args.fecha)
    elif args.orden == "difundir":
        difundir(args.fecha)
    elif args.orden == "edicion":
        edicion(args.fecha, args.edicion)
    elif args.orden == "semana":
        import semana
        resumen_semana(args.semana or semana.semana_terminada())
    else:
        responder()


if __name__ == "__main__":
    main()
