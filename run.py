#!/usr/bin/env python
"""
RouteRite Optimizer - Punto de entrada principal
Este archivo inicia el servidor Flask del microservicio de optimización
"""
import os
import logging
from app import create_app
from app.config import get_config

# Obtener entorno de ejecución
env = os.getenv('FLASK_ENV', 'development')

# Crear instancia de la aplicación
app = create_app(env)

# Obtener configuración
config = app.config['APP_CONFIG']

if __name__ == '__main__':
    # Obtener logger
    logger = logging.getLogger('flask-optimizer')

    # Log de inicio
    logger.info(
        "Starting Flask Optimizer Service",
        extra={
            'host': config.HOST,
            'port': config.PORT,
            'debug': config.DEBUG,
            'environment': config.ENV
        }
    )

    # Iniciar servidor
    app.run(
        host=config.HOST,
        port=config.PORT,
        debug=config.DEBUG
    )
