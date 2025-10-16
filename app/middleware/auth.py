import logging
from flask import request, jsonify, current_app

def validate_api_key():
    """Middleware para validar la API key en los requests."""
    if request.path == '/health':
        return None  # Permitir sin autenticación

    provided_key = request.headers.get('X-API-Key')
    expected_key = current_app.config['APP_CONFIG'].API_KEY
    print(f"Provided key: {provided_key}, Expected key: {expected_key}")

    if not provided_key or provided_key != expected_key:
        logger = logging.getLogger(__name__)
        logger.warning(f"Authentication failed from IP: {request.remote_addr}, Path: {request.path}")
        return jsonify({
            "success": False,
            "error": {
                "code": "UNAUTHORIZED",
                "message": "API key inválida o faltante"
            }
        }), 401

    return None  # Autenticación exitosa

def init_auth_middleware(app):
    """Inicializar middleware de autenticación."""
    @app.before_request
    def check_auth():
        return validate_api_key()

    logger = logging.getLogger(__name__)
    logger.info("Auth middleware registered")

