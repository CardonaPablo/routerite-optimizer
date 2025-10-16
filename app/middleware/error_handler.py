import logging
from flask import jsonify, current_app, request
from app.middleware.request_tracking import get_request_id

def format_error_response(error, status_code):
    if isinstance(error, Exception):
        message = str(error)
    else:
        message = error
    code_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        404: "NOT_FOUND",
        422: "UNPROCESSABLE_ENTITY",
        500: "INTERNAL_SERVER_ERROR",
        503: "SERVICE_UNAVAILABLE"
    }
    code = code_map.get(status_code, "UNKNOWN_ERROR")
    response = {
        "success": False,
        "error": {
            "code": code,
            "message": message,
            "request_id": get_request_id()
        }
    }
    return jsonify(response), status_code

def handle_400_error(error):
    logger = logging.getLogger(__name__)
    logger.warning(f"Bad request: {error}", extra={'request_id': get_request_id()})
    return format_error_response(error, 400)

def handle_401_error(error):
    logger = logging.getLogger(__name__)
    logger.warning(f"Unauthorized: {error}", extra={'request_id': get_request_id()})
    return format_error_response("No autorizado", 401)

def handle_404_error(error):
    logger = logging.getLogger(__name__)
    logger.info(f"Not found: {error}", extra={'request_id': get_request_id()})
    return format_error_response("Recurso no encontrado", 404)

def handle_405_error(error):
    logger = logging.getLogger(__name__)
    logger.warning(f"Method not allowed: {error}", extra={'request_id': get_request_id()})
    return format_error_response("Método no permitido", 405)

def handle_422_error(error):
    logger = logging.getLogger(__name__)
    logger.info(f"No feasible solution found: {error}", extra={'request_id': get_request_id()})
    # Si el error tiene estructura OptimizationErrorResponse, usarla
    if hasattr(error, 'description') and isinstance(error.description, dict):
        response = error.description
        response['error']['request_id'] = get_request_id()
        return jsonify(response), 422
    return format_error_response("No hay solución factible", 422)

def handle_500_error(error):
    import traceback
    logger = logging.getLogger(__name__)
    logger.error(
        "Internal server error",
        extra={
            'request_id': get_request_id(),
            'error': str(error),
            'traceback': traceback.format_exc(),
            'method': request.method,
            'path': request.path,
            'ip': request.remote_addr
        }
    )
    if current_app.config.get('DEBUG', False):
        message = str(error)
    else:
        message = "Error interno del servidor"
    return format_error_response(message, 500)

def handle_503_error(error):
    logger = logging.getLogger(__name__)
    logger.error(f"Service unavailable: {error}", extra={'request_id': get_request_id()})
    return format_error_response("Servicio temporalmente no disponible", 503)

def handle_validation_error(error):
    from pydantic import ValidationError
    logger = logging.getLogger(__name__)
    logger.warning(
        "Validation error",
        extra={
            'request_id': get_request_id(),
            'errors': error.errors() if hasattr(error, 'errors') else str(error)
        }
    )
    formatted_errors = []
    if hasattr(error, 'errors'):
        for err in error.errors():
            formatted_errors.append({
                'field': '.'.join(str(x) for x in err['loc']),
                'message': err['msg'],
                'type': err['type']
            })
    response = {
        'success': False,
        'error': {
            'code': 'VALIDATION_ERROR',
            'message': 'Error en validación de datos',
            'details': formatted_errors,
            'request_id': get_request_id()
        }
    }
    return jsonify(response), 400

def handle_generic_exception(error):
    import traceback
    logger = logging.getLogger(__name__)
    logger.error(
        "Unhandled exception",
        extra={
            'request_id': get_request_id(),
            'error': str(error),
            'traceback': traceback.format_exc(),
            'method': request.method,
            'path': request.path,
            'ip': request.remote_addr
        }
    )
    # No exponer detalles internos
    if current_app.config.get('DEBUG', False):
        message = str(error)
    else:
        message = "Error interno del servidor"
    return format_error_response(message, 500)

def init_error_handlers(app):
    app.register_error_handler(400, handle_400_error)
    app.register_error_handler(401, handle_401_error)
    app.register_error_handler(404, handle_404_error)
    app.register_error_handler(405, handle_405_error)
    app.register_error_handler(422, handle_422_error)
    app.register_error_handler(500, handle_500_error)
    app.register_error_handler(503, handle_503_error)
    try:
        from pydantic import ValidationError
        app.register_error_handler(ValidationError, handle_validation_error)
    except ImportError:
        pass
    app.register_error_handler(Exception, handle_generic_exception)
    logger = logging.getLogger(__name__)
    logger.info("Error handlers registered")
