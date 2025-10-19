#!/usr/bin/env python
"""
RouteRite Optimizer - Punto de entrada principal
Este archivo inicia el servidor Flask del microservicio de optimización
"""
import os

if __name__ == '__main__':
    from app import create_app

    # Obtener entorno de ejecución
    env = os.getenv('FLASK_ENV', 'development')

    # Crear instancia de la aplicación
    app = create_app(env)

    # Puerto desde variable de entorno o configuración
    port = int(os.getenv('PORT', app.config.get('PORT', 8000)))
    host = os.getenv('HOST', app.config.get('HOST', '0.0.0.0'))

    # Log de inicio
    app.logger.info(f'Starting server on {host}:{port}')

    # Correr app
    # OPCIÓN 1: Sin reloader (sin duplicados, pero necesitas reiniciar manualmente)
    # OPCIÓN 2: Con reloader (duplicados en logs de inicio, pero recarga automática)

    # Descomenta la opción que prefieras:

    # OPCIÓN 1: Sin auto-reload (recomendado para evitar duplicados)
    app.run(
        host=host,
        port=port,
        debug=app.config.get('DEBUG', False),
        use_reloader=False  # ← Deshabilita el reloader
    )

    # OPCIÓN 2: Con auto-reload (logs duplicados al inicio, pero recarga automática)
    # app.run(
    #     host=host,
    #     port=port,
    #     debug=app.config.get('DEBUG', False),
    #     use_reloader=True
    # )
