#!/bin/sh
# Bucle del servicio programador (T166; research R7, R16, R19).
# Ejecuta cada tarea inscrita en tareas.env cuando le toca según su frecuencia, una tras otra y
# nunca dos a la vez (como máximo 2 conexiones a PostgreSQL). Sin tareas inscritas no hace nada.
# Formato de cada línea: nombre|frecuencia_en_segundos|comando
TAREAS="${TAREAS_PROGRAMADOR:-/programador/tareas.env}"
ESTADO="${TMPDIR:-/tmp}/programador"
mkdir -p "$ESTADO"
echo "programador: tareas de $TAREAS"
while true; do
  if [ -f "$TAREAS" ]; then
    while IFS='|' read -r nombre frecuencia comando; do
      case "$nombre" in ''|\#*) continue ;; esac
      ahora=$(date +%s)
      ultima=$(cat "$ESTADO/$nombre" 2>/dev/null || echo 0)
      if [ $((ahora - ultima)) -ge "$frecuencia" ]; then
        echo "$ahora" > "$ESTADO/$nombre"
        echo "programador: $(date -u +%Y-%m-%dT%H:%M:%SZ) inicia $nombre"
        sh -c "$comando" </dev/null || echo "programador: $nombre terminó con error"
      fi
    done < "$TAREAS"
  fi
  sleep "${PROGRAMADOR_PAUSA:-60}"
done
