#!/bin/bash
set -euo pipefail

# Si existe .env en /app, exportar sus variables SOLO si no están ya definidas
# Esto permite que variables inyectadas en tiempo de ejecución (ej. PORT) tengan precedence
if [ -f "/app/.env" ]; then
  # Leer .env línea por línea, ignorar comentarios y líneas vacías
  while IFS= read -r line || [ -n "$line" ]; do
    # Trim spaces
    line="$(echo "$line" | sed -e 's/^\s*//' -e 's/\s*$//')"
    # Ignorar comentarios y líneas vacías
    if [ -z "$line" ] || [[ "$line" == \#* ]]; then
      continue
    fi
    # Obtener clave y valor
    if [[ "$line" == *"="* ]]; then
      key="${line%%=*}"
      value="${line#*=}"
      # Trim spaces around key and value
      key="$(echo "$key" | sed -e 's/^\s*//' -e 's/\s*$//')"
      value="$(echo "$value" | sed -e 's/^\s*//' -e 's/\s*$//')"

      # Si la variable NO está definida en el entorno, exportarla
      if [ -z "${!key+x}" ]; then
        export "$key"="$value"
      fi
    fi
  done < /app/.env
fi

# Puerto por defecto si la plataforma no suministra $PORT
PORT="${PORT:-8000}"

# Timeout para workers (por defecto 180 segundos = 3 minutos)
# Aumenta esto si tus optimizaciones tardan más
GUNICORN_TIMEOUT="${GUNICORN_TIMEOUT:-180}"

echo "Starting gunicorn on 0.0.0.0:${PORT} with timeout ${GUNICORN_TIMEOUT}s"
exec gunicorn --bind 0.0.0.0:"${PORT}" \
  --timeout "${GUNICORN_TIMEOUT}" \
  --workers 2 \
  --threads 4 \
  --log-level info \
  wsgi:app
