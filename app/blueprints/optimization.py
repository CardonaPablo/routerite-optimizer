# app/blueprints/optimization.py - OPTIMIZATION ENDPOINTS

from flask import Blueprint, request, jsonify, current_app
import time
import hashlib
import json

from app.schemas.request_schemas import validate_optimization_request
from app.schemas.response_schemas import format_optimization_response
from app.utils.cache import get_cached_solution, cache_solution
from app.utils.rate_limiter import check_rate_limit
from app.utils.decorators import require_json, handle_errors
from app.schemas.compatibility_schemas import transform_external_to_internal

optimization_bp = Blueprint('optimization', __name__)

# Servicios (lazy initialization)
_optimizer_service = None


def get_optimizer_service():
    """Lazy initialization del optimizer service"""
    global _optimizer_service

    if _optimizer_service is None:
        from app.services.optimizer_service import OptimizerService
        from app.services.mapbox_service import MapboxService
        from app.services.scoring_service import ScoringService

        # Inicializar servicios
        mapbox_api_key = current_app.config.get('MAPBOX_API_KEY') or current_app.config.get('MAPBOX_ACCESS_TOKEN')
        mapbox_service = MapboxService(access_token=mapbox_api_key)
        scoring_service = ScoringService()
        _optimizer_service = OptimizerService(mapbox_service, scoring_service)

    return _optimizer_service


@optimization_bp.route('/optimize-itinerary', methods=['POST'])
@require_json
@handle_errors
def optimize_itinerary():
    """
    Optimiza un itinerario turístico

    POST /api/v1/optimization/optimize-itinerary

    Acepta dos formatos:

    1. Formato interno:
    {
        "origin": {
            "latitude": 20.6737,
            "longitude": -103.3444,
            "name": "Hotel Centro"
        },
        "candidates": [
            {
                "id": "place_1",
                "name": "Museo Cabañas",
                "latitude": 20.6756,
                "longitude": -103.3419,
                "score": 95,
                "cost": 70,
                "duration_minutes": 120,
                "opening_time": "09:00",
                "closing_time": "18:00",
                "experience_type": "cultura"
            }
        ],
        "preferences": {
            "start_time": "08:00",
            "end_time": "20:00",
            "max_places": 5,
            "budget_total": 500
        }
    }

    2. Formato externo:
    {
      "itinerary": { ... },
      "candidate_places": [ ... ],
      "metadata": { ... }
    }

    Returns:
        JSON con itinerario optimizado
    """
    start_time = time.time()

    # 1. Obtener datos
    original_data = request.get_json()

    # Detectar formato de datos (interno o externo)
    is_external_format = 'itinerary' in original_data and 'candidate_places' in original_data

    # Guardar metadata para uso posterior
    request_id = None
    itinerary_id = None

    if is_external_format:
        current_app.logger.info(
            f'External format optimization request received: '
            f'{len(original_data.get("candidate_places", []))} candidates'
        )
        try:
            # Convertir al formato interno si es necesario
            data = _convert_external_to_internal_format(original_data)

            # Guardar IDs importantes
            itinerary_id = original_data.get('itinerary', {}).get('id')
            request_id = original_data.get('metadata', {}).get('request_id')
        except Exception as e:
            current_app.logger.error(f'Error converting external format: {str(e)}', exc_info=True)
            return jsonify({
                'success': False,
                'error': 'Format conversion error',
                'message': f'Error al procesar formato externo: {str(e)}',
                'request_id': original_data.get('metadata', {}).get('request_id', ''),
                'itinerary_id': original_data.get('itinerary', {}).get('id', 0)
            }), 400
    else:
        current_app.logger.info(
            f'Internal format optimization request received: '
            f'{len(original_data.get("candidates", []))} candidates, '
            f'max_places={original_data.get("preferences", {}).get("max_places", "default")}'
        )
        data = original_data

    # 2. Validar request
    validated_data, errors = validate_optimization_request(data)
    if errors:
        current_app.logger.warning(f'Validation errors: {errors}')

        response = {
            'success': False,
            'error': 'Validation error',
            'details': errors
        }

        # Añadir IDs si es formato externo
        if is_external_format:
            if request_id:
                response['request_id'] = request_id
            if itinerary_id:
                response['itinerary_id'] = itinerary_id

        return jsonify(response), 400

    # 3. Verificar rate limit
    client_id = request.headers.get('X-Client-ID', request.remote_addr)
    if is_external_format and request_id:
        client_id = request_id  # Usar request_id como client_id si está disponible

    rate_limit_ok, rate_limit_msg = check_rate_limit(client_id)

    if not rate_limit_ok:
        current_app.logger.warning(f'Rate limit exceeded for client: {client_id}')

        response = {
            'success': False,
            'error': 'Rate limit exceeded',
            'message': rate_limit_msg
        }

        # Añadir IDs si es formato externo
        if is_external_format:
            if request_id:
                response['request_id'] = request_id
            if itinerary_id:
                response['itinerary_id'] = itinerary_id

        return jsonify(response), 429

    # 4. Generar cache key
    cache_prefix = "ext:" if is_external_format else ""
    cache_key = f"{cache_prefix}{_generate_cache_key(validated_data)}"

    # 5. Verificar cache
    cached_solution = get_cached_solution(cache_key)
    if cached_solution:
        current_app.logger.info(f'Cache hit for key: {cache_key[:16]}...')

        # Asegurar que se mantengan IDs originales en respuesta cacheada
        if is_external_format:
            if itinerary_id and 'itinerary_id' in cached_solution:
                cached_solution['itinerary_id'] = itinerary_id
            if request_id and 'request_id' in cached_solution:
                cached_solution['request_id'] = request_id

        # Agregar metadata de cache
        if 'metadata' not in cached_solution:
            cached_solution['metadata'] = {}

        cached_solution['metadata']['from_cache'] = True
        cached_solution['metadata']['computation_time_ms'] = 0

        return jsonify(cached_solution), 200

    # 6. Ejecutar optimización
    current_app.logger.info('No cache found, executing optimization...')

    try:
        optimizer = get_optimizer_service()
        print("Antes de optimizar, revcisar por qué no se está cargando el budget")
        result = optimizer.optimize_itinerary(locations=validated_data['candidates'], preferences=validated_data['preferences'])

        # 7. Formatear respuesta
        response = format_optimization_response(result)

        # 8. Adaptar respuesta según formato y agregar metadata
        if is_external_format:
            # Asegurar que se mantengan ID's originales
            if itinerary_id:
                response['itinerary_id'] = itinerary_id
            if request_id:
                response['request_id'] = request_id

        # Metadata común
        if 'metadata' not in response:
            response['metadata'] = {}

        computation_time = (time.time() - start_time) * 1000
        response['metadata']['computation_time_ms'] = computation_time
        response['metadata']['from_cache'] = False

        # Metadata adicional para formato externo
        if is_external_format:
            response['metadata']['generated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S.%fZ', time.gmtime())
            response['metadata']['processor'] = "flask-optimizer-v1.0"
            response['metadata']['optimization_model'] = "TSP-with-time-windows"

        # 9. Cachear si fue exitoso
        if response['success']:
            cache_solution(cache_key, response)
            current_app.logger.info(f'Solution cached with key: {cache_key[:16]}...')

        # 10. Log resultado
        current_app.logger.info(
            f'Optimization completed: '
            f'success={response["success"]}, '
            f'format={"external" if is_external_format else "internal"}, '
            f'time={computation_time:.2f}ms'
        )

        return jsonify(response), 200

    except TimeoutError:
        current_app.logger.error('Optimization timeout')

        response = {
            'success': False,
            'error': 'Optimization timeout',
            'message': 'La optimización tomó demasiado tiempo. Intenta reducir el número de lugares o ampliar las restricciones.'
        }

        # Añadir IDs si es formato externo
        if is_external_format:
            if request_id:
                response['request_id'] = request_id
            if itinerary_id:
                response['itinerary_id'] = itinerary_id

        return jsonify(response), 408

    except Exception as e:
        current_app.logger.error(f'Optimization error: {str(e)}', exc_info=True)

        error_message = str(e) if current_app.config.get('DEBUG', False) else 'Error al optimizar itinerario'

        response = {
            'success': False,
            'error': 'Internal server error',
            'message': error_message
        }

        # Añadir IDs si es formato externo
        if is_external_format:
            if request_id:
                response['request_id'] = request_id
            if itinerary_id:
                response['itinerary_id'] = itinerary_id

        return jsonify(response), 500


@optimization_bp.route('/optimize', methods=['POST'])
@require_json
@handle_errors
def optimize_external_format():
    """
    Endpoint de compatibilidad para formato externo (TypeScript interface)

    POST /api/v1/optimization/optimize

    Acepta el formato:
    {
      "itinerary": { ... },
      "candidate_places": [ ... ],
      "metadata": { ... }
    }

    Y lo convierte al formato interno antes de procesarlo
    """
    start_time = time.time()

    # 1. Obtener datos en formato externo
    external_data = request.get_json()

    current_app.logger.info(
        f'External format optimization request received: '
        f'{len(external_data.get("candidate_places", []))} candidates'
    )

    try:
        # 2. Convertir al formato interno
        internal_data = _convert_external_to_internal_format(external_data)

        # 3. Validar datos internos
        validated_data, errors = validate_optimization_request(internal_data)
        if errors:
            current_app.logger.warning(f'Validation errors after conversion: {errors}')
            return jsonify({
                'success': False,
                'error': 'Validation error',
                'details': errors
            }), 400

        # 4. Verificar rate limit
        client_id = request.headers.get('X-Client-ID', external_data.get('metadata', {}).get('request_id', request.remote_addr))
        rate_limit_ok, rate_limit_msg = check_rate_limit(client_id)

        if not rate_limit_ok:
            current_app.logger.warning(f'Rate limit exceeded for client: {client_id}')
            return jsonify({
                'success': False,
                'error': 'Rate limit exceeded',
                'message': rate_limit_msg
            }), 429

        # 5. Generar cache key
        cache_key = f"ext:{_generate_cache_key(validated_data)}"

        # 6. Verificar cache
        cached_solution = get_cached_solution(cache_key)
        if cached_solution:
            current_app.logger.info(f'Cache hit for key: {cache_key[:16]}...')

            # Guardar el ID del itinerario y request_id originales
            itinerary_id = external_data.get('itinerary', {}).get('id')
            request_id = external_data.get('metadata', {}).get('request_id')

            # Asegurar que se mantengan en la respuesta cacheada
            if itinerary_id and 'itinerary_id' in cached_solution:
                cached_solution['itinerary_id'] = itinerary_id
            if request_id and 'request_id' in cached_solution:
                cached_solution['request_id'] = request_id

            # Agregar metadata de cache
            if 'metadata' not in cached_solution:
                cached_solution['metadata'] = {}

            cached_solution['metadata']['from_cache'] = True
            cached_solution['metadata']['computation_time_ms'] = 0

            return jsonify(cached_solution), 200

        # 7. Ejecutar optimización
        current_app.logger.info('No cache found, executing optimization...')

        optimizer = get_optimizer_service()
        result = optimizer.optimize_itinerary(validated_data)

        # 8. Formatear respuesta
        response = format_optimization_response(result)

        # 9. Adaptar respuesta al formato externo esperado
        itinerary_id = external_data.get('itinerary', {}).get('id')
        request_id = external_data.get('metadata', {}).get('request_id')

        # Asegurar que se mantengan ID's originales
        if itinerary_id:
            response['itinerary_id'] = itinerary_id
        if request_id:
            response['request_id'] = request_id

        # 10. Agregar metadata
        if 'metadata' not in response:
            response['metadata'] = {}

        computation_time = (time.time() - start_time) * 1000
        response['metadata']['computation_time_ms'] = computation_time
        response['metadata']['from_cache'] = False
        response['metadata']['generated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S.%fZ', time.gmtime())
        response['metadata']['processor'] = "flask-optimizer-v1.0"
        response['metadata']['optimization_model'] = "TSP-with-time-windows"

        # 11. Cachear si fue exitoso
        if response['success']:
            cache_solution(cache_key, response)
            current_app.logger.info(f'Solution cached with key: {cache_key[:16]}...')

        # 12. Log resultado
        current_app.logger.info(
            f'External format optimization completed: '
            f'success={response["success"]}, '
            f'time={computation_time:.2f}ms'
        )

        return jsonify(response), 200

    except Exception as e:
        current_app.logger.error(f'External format optimization error: {str(e)}', exc_info=True)

        error_message = str(e) if current_app.config.get('DEBUG', False) else 'Error al optimizar itinerario'

        return jsonify({
            'success': False,
            'error': 'Internal server error',
            'message': error_message,
            'request_id': external_data.get('metadata', {}).get('request_id', ''),
            'itinerary_id': external_data.get('itinerary', {}).get('id', 0)
        }), 500


@optimization_bp.route('/validate', methods=['POST'])
@require_json
@handle_errors
def validate_request():
    """
    Valida parámetros de optimización sin ejecutar

    POST /api/v1/optimization/validate

    Útil para validar datos antes de enviar la request completa
    """

    data = request.get_json()

    validated_data, errors = validate_optimization_request(data)

    if errors:
        return jsonify({
            'valid': False,
            'errors': errors
        }), 200

    return jsonify({
        'valid': True,
        'message': 'Request is valid',
        'summary': {
            'num_candidates': len(validated_data['candidates']),
            'max_places': validated_data['preferences']['max_places'],
            'budget': validated_data['preferences'].get('budget_total', 'unlimited')
        }
    }), 200


# ===== Helper Functions =====

def _generate_cache_key(data):
    """
    Genera una cache key única basada en los parámetros

    Args:
        data: Dict con datos de la request

    Returns:
        str: Cache key (hash MD5)
    """

    # Crear dict con datos relevantes para cache
    cache_data = {
        'origin': data['origin'],
        'candidate_ids': sorted([c['id'] for c in data['candidates']]),
        'preferences': data['preferences']
    }

    # Serializar y hashear
    cache_str = json.dumps(cache_data, sort_keys=True)
    cache_hash = hashlib.md5(cache_str.encode()).hexdigest()

    return f'optimization:{cache_hash}'


def _convert_external_to_internal_format(external_data):
    """
    Convierte el formato externo (TypeScript interface) al formato interno esperado por el optimizador

    Args:
        external_data: Dict con datos en formato externo

    Returns:
        Dict: Datos en formato interno
    """
    itinerary = external_data.get('itinerary', {})
    candidates = external_data.get('candidate_places', [])

    # Construir origen
    origin = {
        'latitude': itinerary.get('origin', {}).get('lat'),
        'longitude': itinerary.get('origin', {}).get('lng'),
        'name': 'Origin'
    }

    # Construir preferencias
    preferences = {
        'start_time': itinerary.get('time_window', {}).get('start', '').split(':')[0:2] and ':'.join(itinerary.get('time_window', {}).get('start', '').split(':')[0:2]),
        'end_time': itinerary.get('time_window', {}).get('end', '').split(':')[0:2] and ':'.join(itinerary.get('time_window', {}).get('end', '').split(':')[0:2]),
        'max_places': itinerary.get('constraints', {}).get('activities', {}).get('target', 5),
        'min_places': itinerary.get('constraints', {}).get('activities', {}).get('min', 3),
        'max_travel_time': itinerary.get('constraints', {}).get('travel', {}).get('max_travel_time_between', 30),
        'budget_total': itinerary.get('budget', {}).get('total', 0),
        'budget_per_place': itinerary.get('budget', {}).get('max_per_activity', 0),
        'experience_types': itinerary.get('preferences', {}).get('experience_type_ids', [])
    }

    # Construir lugares candidatos
    transformed_candidates = []
    for place in candidates:
        candidate = {
            'id': place.get('fsq_place_id') or place.get('fsq_id'),
            'name': place.get('name', ''),
            'latitude': place.get('location', {}).get('lat'),
            'longitude': place.get('location', {}).get('lng'),
            'score': place.get('score', 0),
            'cost': place.get('estimated_cost', 0),
            'duration_minutes': place.get('estimated_duration', 60),
            'distance': place.get('distance_from_origin', 0),
            'experience_type': place.get('category', {}).get('id', ''),
            'category': place.get('category', {}).get('name', ''),
            'rating': place.get('rating', 0)
        }

        # Añadir horarios si están disponibles
        hours = place.get('hours', {})
        if hours.get('is_open') and 'opening_time' in hours:
            candidate['opening_time'] = hours.get('opening_time')
            candidate['closing_time'] = hours.get('closing_time')

        transformed_candidates.append(candidate)

    formatted = {
        'origin': origin,
        'candidates': transformed_candidates,
        'preferences': preferences,
        '_metadata': external_data.get('metadata', {})  # Guardar metadata original para referencia
    }

    return formatted
