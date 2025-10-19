# app/middleware/cors.py - CORS MIDDLEWARE

"""
Middleware para configuración de CORS
Ya está configurado en app/__init__.py usando flask-cors
Este archivo es para referencia y configuraciones adicionales
"""

from flask_cors import CORS


def init_cors(app):
    """
    Inicializa CORS con configuración personalizada

    Args:
        app: Instancia de Flask
    """

    # Configuración de CORS
    cors_config = {
        'origins': app.config.get('ALLOWED_ORIGINS', ['*']),
        'methods': ['GET', 'POST', 'OPTIONS'],
        'allow_headers': [
            'Content-Type',
            'Authorization',
            'X-API-Key',
            'X-Request-ID',
            'X-Client-ID'
        ],
        'expose_headers': [
            'X-Process-Time',
            'X-Request-ID'
        ],
        'supports_credentials': False,
        'max_age': 3600
    }

    # Aplicar CORS a todas las rutas /api/*
    CORS(app, resources={r"/api/*": cors_config})

    app.logger.info('✅ CORS configured successfully')

    return app
# app/middleware/error_handlers.py - ERROR HANDLERS MEJORADOS

from flask import jsonify, current_app, request
from werkzeug.exceptions import HTTPException
import traceback


def register_error_handlers(app):
    """
    Registra manejadores de errores globales

    Args:
        app: Instancia de Flask
    """

    @app.errorhandler(400)
    def bad_request(error):
        """Bad Request"""
        return jsonify({
            'success': False,
            'error': 'Bad Request',
            'message': str(error.description) if hasattr(error, 'description') else 'Invalid request',
            'status_code': 400
        }), 400

    @app.errorhandler(401)
    def unauthorized(error):
        """Unauthorized"""
        return jsonify({
            'success': False,
            'error': 'Unauthorized',
            'message': 'Authentication required',
            'status_code': 401
        }), 401

    @app.errorhandler(403)
    def forbidden(error):
        """Forbidden"""
        return jsonify({
            'success': False,
            'error': 'Forbidden',
            'message': 'You do not have permission to access this resource',
            'status_code': 403
        }), 403

    @app.errorhandler(404)
    def not_found(error):
        """Not Found"""
        return jsonify({
            'success': False,
            'error': 'Not Found',
            'message': 'The requested resource was not found',
            'path': request.path,
            'status_code': 404
        }), 404

    @app.errorhandler(405)
    def method_not_allowed(error):
        """Method Not Allowed"""
        return jsonify({
            'success': False,
            'error': 'Method Not Allowed',
            'message': f'The method {request.method} is not allowed for this endpoint',
            'allowed_methods': error.valid_methods if hasattr(error, 'valid_methods') else None,
            'status_code': 405
        }), 405

    @app.errorhandler(408)
    def request_timeout(error):
        """Request Timeout"""
        return jsonify({
            'success': False,
            'error': 'Request Timeout',
            'message': 'The request took too long to process',
            'status_code': 408
        }), 408

    @app.errorhandler(415)
    def unsupported_media_type(error):
        """Unsupported Media Type"""
        return jsonify({
            'success': False,
            'error': 'Unsupported Media Type',
            'message': 'Content-Type must be application/json',
            'status_code': 415
        }), 415

    @app.errorhandler(422)
    def unprocessable_entity(error):
        """Unprocessable Entity"""
        return jsonify({
            'success': False,
            'error': 'Unprocessable Entity',
            'message': str(error.description) if hasattr(error, 'description') else 'Validation failed',
            'status_code': 422
        }), 422

    @app.errorhandler(429)
    def rate_limit_exceeded(error):
        """Rate Limit Exceeded"""
        return jsonify({
            'success': False,
            'error': 'Rate Limit Exceeded',
            'message': 'Too many requests. Please try again later.',
            'status_code': 429
        }), 429

    @app.errorhandler(500)
    def internal_server_error(error):
        """Internal Server Error"""
        app.logger.error(f'Internal Server Error: {error}', exc_info=True)

        # En producción, no mostrar detalles del error
        if app.config.get('DEBUG', False):
            return jsonify({
                'success': False,
                'error': 'Internal Server Error',
                'message': str(error),
                'type': type(error).__name__,
                'traceback': traceback.format_exc().split('\n'),
                'status_code': 500
            }), 500
        else:
            return jsonify({
                'success': False,
                'error': 'Internal Server Error',
                'message': 'An unexpected error occurred',
                'status_code': 500
            }), 500

    @app.errorhandler(501)
    def not_implemented(error):
        """Not Implemented"""
        return jsonify({
            'success': False,
            'error': 'Not Implemented',
            'message': 'This feature is not yet implemented',
            'status_code': 501
        }), 501

    @app.errorhandler(503)
    def service_unavailable(error):
        """Service Unavailable"""
        return jsonify({
            'success': False,
            'error': 'Service Unavailable',
            'message': 'The service is temporarily unavailable',
            'status_code': 503
        }), 503

    @app.errorhandler(HTTPException)
    def handle_http_exception(error):
        """Manejador genérico para HTTPException"""
        return jsonify({
            'success': False,
            'error': error.name,
            'message': error.description,
            'status_code': error.code
        }), error.code

    @app.errorhandler(ValueError)
    def handle_value_error(error):
        """Manejador para ValueError (errores de validación)"""
        app.logger.warning(f'ValueError: {error}')
        return jsonify({
            'success': False,
            'error': 'Validation Error',
            'message': str(error),
            'status_code': 400
        }), 400

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        """Manejador para errores no esperados"""
        app.logger.error(f'Unexpected error: {error}', exc_info=True)

        if app.config.get('DEBUG', False):
            return jsonify({
                'success': False,
                'error': 'Unexpected Error',
                'message': str(error),
                'type': type(error).__name__,
                'traceback': traceback.format_exc().split('\n'),
                'status_code': 500
            }), 500
        else:
            return jsonify({
                'success': False,
                'error': 'Internal Server Error',
                'message': 'An unexpected error occurred',
                'status_code': 500
            }), 500

    app.logger.info('✅ Error handlers registered successfully')

