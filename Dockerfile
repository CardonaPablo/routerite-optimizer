# Dockerfile para RouteRite Optimization Service
# Copia el código y el .env en la imagen para que no sea necesario pasar envs en `docker run`.

FROM python:3.10-slim

# Prevent Python from writing pyc files and buffer stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Instalar dependencias del sistema necesarias para algunas librerías
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       build-essential \
       gcc \
       g++ \
       ca-certificates \
       curl \
    && rm -rf /var/lib/apt/lists/*

# Copiar requirements primero para aprovechar cache de Docker
COPY requirements.txt ./

# Instalar dependencias Python
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir gunicorn==20.1.0

# Copiar el resto del código (incluye .env si existe en la raíz del proyecto)
COPY . .
COPY .env.production .env

# Copiar y preparar entrypoint script
RUN chmod +x /app/entrypoint.sh || true

# Crear usuario no-root y cambiar a él
RUN useradd -m appuser || true
USER appuser

# Puerto por defecto (coincide con app.config PORT)
EXPOSE 8000 8080

# Comando por defecto: delegamos a entrypoint.sh para respetar $PORT en runtime
ENTRYPOINT ["/app/entrypoint.sh"]
