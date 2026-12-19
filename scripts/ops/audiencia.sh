#!/usr/bin/env bash
# catodo.audiencia en ops: «La semana en cifras» (src/audiencia.py --ops), aparte del
# episodio para que el histórico se guarde aunque un lunes no haya episodio.
#
# Todos los días a las 8:00 guarda en R2 la semana anterior (metricas/AAAA-Www.json) y abre
# un aviso: el lunes, la semana pasada entera; los demás días, cómo va la semana en curso.
# Con «Ejecutar ahora» en la página del trabajo, cuando se quiera y desde el móvil: la
# salida trae la semana en curso y la pasada, sin repetir el aviso del día (la fecha del
# último aviso queda en el HOME del trabajo). Si no puede guardar, sale con error y ops avisa.
source "$(dirname "$0")/lib.sh"

echo "== La semana en cifras ($(date))" >&2
exec "$PY" src/audiencia.py --ops
