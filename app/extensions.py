# app/extensions.py - EXTENSIONES DE FLASK (Sin Redis)

"""
Extensiones de Flask
Redis ha sido removido - se usa cache en memoria en su lugar
"""

from flask import current_app


def init_extensions(app):
    """
    Inicializa extensiones de Flask

    Args:
        app: Instancia de Flask

    Returns:
        app: La misma instancia de Flask
    """

    app.logger.info('✅ Extensions initialized (no external dependencies)')

    return app
