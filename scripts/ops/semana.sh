#!/usr/bin/env bash
# catodo.semana en ops: los sábados a las 9:00, escribe el resumen de la semana que acaba de
# terminar (src/semana.py, una pasada de claude -p con la memoria de los episodios), regenera
# la web con su página (/semana/AAAA-Www.html) y deja el commit, que ops empuja a main
# (commandGitPush). Deja un aviso con el enlace; con redes activas, «Difundir en redes» lo
# publica en Bluesky, Threads y Facebook (lo atiende scripts/ops/responder.sh). Todo en
# src/ops.py, que es quien lee el token de Claude (solo se puede leer una vez).
source "$(dirname "$0")/lib.sh"

SEMANA_ARG=()
if [ -n "${CATODO_SEMANA:-}" ]; then SEMANA_ARG=(--semana "$CATODO_SEMANA"); fi
echo "== Resumen de la semana ${CATODO_SEMANA:-(la última)} ($(date))"
exec "$PY" src/ops.py semana "${SEMANA_ARG[@]}"
