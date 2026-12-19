#!/usr/bin/env bash
# catodo.ingles en ops (ops#163, de lunes a viernes a las 6:30): la edición en inglés, Cathode, del episodio del día
# (src/ops.py edicion). Va aparte de catodo.preparar y después de él (decidido el 19 de
# diciembre de 2026): necesita el episodio en español ya en main, y si la adaptación falla, el
# español no se retrasa ni falla. Adapta con Claude, pone la voz, monta y publica en
# catodo.es/en/ y su feed; deja el commit, que ops empuja a main (commandGitPush), y un aviso
# con «Visto». Si falla, relanzarlo retoma desde el paso que falló (CATODO_ESTADO, en su HOME).
# CATODO_FECHA=AAAA-MM-DD lo lanza a mano para otro día; CATODO_EDICION, para otra edición.
source "$(dirname "$0")/lib.sh"

FECHA="${CATODO_FECHA:-$(TZ=Europe/Madrid "$PY" -c 'from datetime import date; print(date.today())' 3<&-)}"
EDICION="${CATODO_EDICION:-en}"
echo "== Edición «$EDICION» del episodio del $FECHA ($(date))"
exec "$PY" src/ops.py edicion --fecha "$FECHA" --edicion "$EDICION"
