from flask import jsonify, make_response
from app.middleware.request_tracking import get_request_id

def format_success_response(data, status_code=200):
    """Formatea una respuesta exitosa de forma consistente."""
    if hasattr(data, 'model_dump'):
        data = data.model_dump()
    if 'success' not in data:
        data['success'] = True
    if 'request_id' not in data:
        data['request_id'] = get_request_id()
    return jsonify(data), status_code

def format_json_response(response):
    """After request hook para asegurar headers JSON y cache."""
    if response.content_type.startswith('application/json'):
        response.headers['Content-Type'] = 'application/json'
    # Cache-Control: no-cache para evitar cacheo de resultados
    if 200 <= response.status_code < 300:
        response.headers['Cache-Control'] = 'no-cache'
    return response

