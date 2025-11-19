"""WSGI entrypoint para Gunicorn
Expone la variable `app` que Gunicorn puede importar como `wsgi:app`
"""
import os

from app import create_app

# Leer entorno (coincide con el comportamiento de run.py)
env = os.getenv('FLASK_ENV', 'production')

# Crear la app
app = create_app(env)

