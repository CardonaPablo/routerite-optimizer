# ...existing code...
# main.py - compatibilidad con buildpacks que esperan `main:app`

from wsgi import app

# Expose 'app' variable for buildpacks and local tools


