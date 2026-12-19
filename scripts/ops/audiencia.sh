#!/usr/bin/env bash
# catodo.audiencia en ops: «La semana en cifras» (src/audiencia.py --ops), aparte del
# episodio para que el histórico se guarde aunque un lunes no haya episodio.
#
# Los lunes a las 8:00 guarda en R2 la semana anterior (metricas/AAAA-Www.json) y abre un
# aviso con el informe. Con «Ejecutar ahora» en la página del trabajo, cualquier día y
# desde el móvil: la salida trae la semana en curso y la pasada (que vuelve a guardar,
# más completa), sin otro aviso. Si no puede guardar, sale con error y ops avisa.
source "$(dirname "$0")/lib.sh"

echo "== La semana en cifras ($(date))" >&2
exec "$PY" src/audiencia.py --ops
