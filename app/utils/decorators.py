# app/utils/decorators.py - CUSTOM DECORATORS

from functools import wraps
from flask import request, jsonify, current_app


def require_json(f):
    """
    Decorator que requiere que el request tenga Content-Type: application/json
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not request.is_json:
            return jsonify({
                'success': False,
                'error': 'Invalid Content-Type',
                'message': 'Request must be application/json'
            }), 415

        if not request.get_json():
            return jsonify({
                'success': False,
                'error': 'Empty request body',
                'message': 'Request body cannot be empty'
            }), 400

        return f(*args, **kwargs)

    return decorated_function


def handle_errors(f):
    """
    Decorator que captura y maneja excepciones de forma centralizada
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except ValueError as e:
            current_app.logger.warning(f'Validation error: {str(e)}')
            return jsonify({
                'success': False,
                'error': 'Validation error',
                'message': str(e)
            }), 400
        except TimeoutError as e:
            current_app.logger.error(f'Timeout error: {str(e)}')
            return jsonify({
                'success': False,
                'error': 'Timeout',
                'message': 'The operation took too long to complete'
            }), 408
        except Exception as e:
            current_app.logger.error(f'Unexpected error: {str(e)}', exc_info=True)

            # En producción, no mostrar detalles del error
            if current_app.config.get('DEBUG', False):
                message = str(e)
            else:
                message = 'An internal error occurred'

            return jsonify({
                'success': False,
                'error': 'Internal server error',
                'message': message
            }), 500

    return decorated_function


def require_api_key(f):
    """
    Decorator que requiere API key en el header
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        api_key = request.headers.get('X-API-Key')

        if not api_key:
            return jsonify({
                'success': False,
                'error': 'Missing API key',
                'message': 'X-API-Key header is required'
            }), 401

        # Validar API key
        valid_api_key = current_app.config.get('API_KEY')

        if valid_api_key and api_key != valid_api_key:
            return jsonify({
                'success': False,
                'error': 'Invalid API key',
                'message': 'The provided API key is not valid'
            }), 403

        return f(*args, **kwargs)

    return decorated_function

