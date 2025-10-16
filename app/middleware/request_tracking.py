import logging
import uuid
from flask import request, g

def add_request_id():
    """Agregar o extraer request ID y almacenarlo en el contexto global."""
    request_id = request.headers.get('X-Request-ID') or str(uuid.uuid4())
    g.request_id = request_id
    logger = logging.getLogger(__name__)
    logger.debug(f"Request {request.method} {request.path} - ID: {request_id}")
    return None


def add_request_id_to_response(response):
    """Agregar el request ID a los headers de la respuesta."""
    if hasattr(g, 'request_id'):
        response.headers['X-Request-ID'] = g.request_id
    return response


def get_request_id() -> str:
    """Obtener request ID del contexto actual."""
    from flask import g
    return getattr(g, 'request_id', 'unknown')


def init_request_tracking(app):
    """Inicializar middleware de tracking de request ID."""
    @app.before_request
    def track_request():
        return add_request_id()

    @app.after_request
    def add_id_header(response):
        return add_request_id_to_response(response)

    logger = logging.getLogger(__name__)
    logger.info("Request tracking middleware registered")
import logging
from flask import request, jsonify, current_app

def validate_api_key():
    """Middleware para validar la API key en los requests."""
    if request.path == '/health':
        return None  # Permitir sin autenticación

    provided_key = request.headers.get('X-API-Key')
    expected_key = current_app.config['APP_CONFIG'].API_KEY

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

