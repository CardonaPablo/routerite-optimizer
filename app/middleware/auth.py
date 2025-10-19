# app/middleware/auth.py - AUTHENTICATION MIDDLEWARE

import logging
from flask import request, jsonify, current_app
from functools import wraps


def validate_api_key():
    """
    Middleware para validar la API key en los requests

    Returns:
        None si la autenticación es exitosa, o una respuesta de error
    """
    # Rutas que no requieren autenticación
    public_paths = [
        '/health',
        '/api/v1/health',
        '/api/v1/health/liveness',
        '/api/v1/health/readiness',
        '/'
    ]

    # Permitir acceso sin autenticación a rutas públicas
    if request.path in public_paths or request.path.startswith('/api/v1/health'):
        return None

    # Obtener API key de la configuración
    expected_key = current_app.config.get('API_KEY')

    # Si no hay API key configurada, permitir acceso (modo desarrollo)
    if not expected_key:
        if current_app.config.get('DEBUG', False):
            return None
        else:
            # En producción, API key es obligatoria
            current_app.logger.error('API_KEY not configured in production')
            return jsonify({
                'success': False,
                'error': 'Authentication Required',
                'message': 'API authentication is required but not configured'
            }), 503

    # Obtener API key del request
    provided_key = request.headers.get('X-API-Key')

    if not provided_key:
        current_app.logger.warning(
            f"Missing API key from IP: {request.remote_addr}, Path: {request.path}"
        )
        return jsonify({
            'success': False,
            'error': 'Unauthorized',
            'message': 'API key is missing. Include X-API-Key header.'
        }), 401

    # Validar API key
    if provided_key != expected_key:
        current_app.logger.warning(
            f"Invalid API key from IP: {request.remote_addr}, Path: {request.path}"
        )
        return jsonify({
            'success': False,
            'error': 'Forbidden',
            'message': 'Invalid API key'
        }), 403

    # Autenticación exitosa
    return None


def init_auth_middleware(app):
    """
    Inicializar middleware de autenticación

    Args:
        app: Instancia de Flask
    """

    @app.before_request
    def check_auth():
        return validate_api_key()

    app.logger.info('✅ Auth middleware registered')


def require_api_key(f):
    """
    Decorator para requerir API key en endpoints específicos

    Usage:
        @app.route('/protected')
        @require_api_key
        def protected_endpoint():
            return {'data': 'protected'}
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        result = validate_api_key()
        if result is not None:
            return result
        return f(*args, **kwargs)

    return decorated_function
