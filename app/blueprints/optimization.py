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
        result = optimizer.optimize_itinerary(locations=validated_data['candidates'], preferences=validated_data['preferences'])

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

def _normalize_time_format(time_str):
    """
    Normaliza diferentes formatos de hora a HH:MM

    Args:
        time_str: String con hora en formato variable

    Returns:
        str: Hora en formato HH:MM o None si no se puede parsear
    """
    import re

    if not time_str or not isinstance(time_str, str):
        return None

    time_str = time_str.strip()

    # Caso 1: Formato HHMM (ej: "0100", "1430")
    if re.match(r'^\d{4}$', time_str):
        hours = time_str[:2]
        minutes = time_str[2:]
        return f"{hours}:{minutes}"

    # Caso 2: Formato +HHMM (siguiente día, ej: "+0100")
    if re.match(r'^\+\d{4}$', time_str):
        hours = time_str[1:3]
        minutes = time_str[3:]
        return f"{hours}:{minutes}"

    # Caso 3: Ya está en formato HH:MM
    if re.match(r'^([01]?\d|2[0-3]):([0-5]\d)$', time_str):
        # Asegurar formato de 2 dígitos
        parts = time_str.split(':')
        return f"{parts[0].zfill(2)}:{parts[1]}"

    # Caso 4: Formato con AM/PM (ej: "11:00 AM", "8:00 PM")
    am_pm_match = re.match(r'^(\d{1,2}):(\d{2})\s*(AM|PM)$', time_str, re.IGNORECASE)
    if am_pm_match:
        hours = int(am_pm_match.group(1))
        minutes = am_pm_match.group(2)
        period = am_pm_match.group(3).upper()

        # Convertir a formato 24 horas
        if period == 'PM' and hours != 12:
            hours += 12
        elif period == 'AM' and hours == 12:
            hours = 0

        return f"{hours:02d}:{minutes}"

    # Caso 5: Palabras especiales
    time_lower = time_str.lower()
    if 'midnight' in time_lower:
        return "00:00"
    if 'noon' in time_lower:
        return "12:00"

    return None


def _parse_hours_from_display(display_str):
    """
    Parsea el campo 'display' de Foursquare para extraer horas de apertura/cierre

    Args:
        display_str: String con formato de display de Foursquare

    Returns:
        tuple: (opening_time, closing_time, is_24h) en formato HH:MM + flag 24h
    """
    import re

    if not display_str or not isinstance(display_str, str):
        return None, None, False

    display_lower = display_str.lower()

    # Caso 1: "24 Hours" o "24 hrs"
    if '24 hour' in display_lower or '24 hr' in display_lower:
        return "00:00", "23:59", True

    # Caso 2: Buscar rangos de hora (ej: "11:00 AM–8:00 PM")
    # Pattern para capturar horarios con AM/PM
    pattern = r'(\d{1,2}):(\d{2})\s*(AM|PM)\s*[–-]\s*(\d{1,2}):(\d{2})\s*(AM|PM)'
    match = re.search(pattern, display_str, re.IGNORECASE)

    if match:
        # Hora de apertura
        open_hour = int(match.group(1))
        open_min = match.group(2)
        open_period = match.group(3).upper()

        if open_period == 'PM' and open_hour != 12:
            open_hour += 12
        elif open_period == 'AM' and open_hour == 12:
            open_hour = 0

        opening = f"{open_hour:02d}:{open_min}"

        # Hora de cierre
        close_hour = int(match.group(4))
        close_min = match.group(5)
        close_period = match.group(6).upper()

        if close_period == 'PM' and close_hour != 12:
            close_hour += 12
        elif close_period == 'AM' and close_hour == 12:
            close_hour = 0

        closing = f"{close_hour:02d}:{close_min}"

        return opening, closing, False

    # Caso 3: Pattern con "Midnight" como hora de cierre
    pattern_midnight = r'(\d{1,2}):(\d{2})\s*(AM|PM)\s*[–-]\s*Midnight'
    match_midnight = re.search(pattern_midnight, display_str, re.IGNORECASE)

    if match_midnight:
        open_hour = int(match_midnight.group(1))
        open_min = match_midnight.group(2)
        open_period = match_midnight.group(3).upper()

        if open_period == 'PM' and open_hour != 12:
            open_hour += 12
        elif open_period == 'AM' and open_hour == 12:
            open_hour = 0

        opening = f"{open_hour:02d}:{open_min}"
        closing = "23:59"  # Usar 23:59 en lugar de 00:00 para evitar validación de closing<=opening

        return opening, closing, False

    return None, None, False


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
        'max_visits': itinerary.get('constraints', {}).get('activities', {}).get('max', 5),
        'min_visits': itinerary.get('constraints', {}).get('activities', {}).get('min', 3),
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

        # Añadir horarios con normalización robusta
        hours = place.get('hours', {})
        opening_time = None
        closing_time = None
        is_24h = False

        # Estrategia 1: Intentar normalizar opening_time/closing_time si existen
        if hours.get('opening_time'):
            opening_time = _normalize_time_format(hours.get('opening_time'))

        if hours.get('closing_time'):
            closing_raw = hours.get('closing_time')
            # Detectar si es formato +HHMM (siguiente día)
            if isinstance(closing_raw, str) and closing_raw.startswith('+'):
                closing_time = _normalize_time_format(closing_raw)
                # Si opening y closing son iguales después de normalizar, es 24h
                if opening_time and closing_time == opening_time:
                    is_24h = True
            else:
                closing_time = _normalize_time_format(closing_raw)

        # Estrategia 2: Si no funcionó, intentar parsear el campo display
        if not opening_time or not closing_time:
            display_str = hours.get('display', '')
            parsed_opening, parsed_closing, parsed_is_24h = _parse_hours_from_display(display_str)

            if not opening_time and parsed_opening:
                opening_time = parsed_opening
            if not closing_time and parsed_closing:
                closing_time = parsed_closing
            if parsed_is_24h:
                is_24h = True

        # Estrategia 3: Si aún no hay horarios válidos, usar defaults (08:00 - 20:00)
        if not opening_time:
            opening_time = "08:00"
        if not closing_time:
            closing_time = "20:00"

        # Caso especial: Si es 24 horas, ajustar para que sea válido
        if is_24h or (opening_time == closing_time and hours.get('display', '').lower().find('24 hour') != -1):
            opening_time = "00:00"
            closing_time = "23:59"

        # Caso especial: Si closing < opening, es un lugar que cierra después de medianoche
        # Ajustar closing_time para que sea válido (23:59 como máximo del día)
        if closing_time <= opening_time and not is_24h:
            # Esto indica que cruza medianoche, mantener como está pero marcar
            # El solver debería manejar esto correctamente
            pass

        candidate['opening_time'] = opening_time
        candidate['closing_time'] = closing_time

        transformed_candidates.append(candidate)

    formatted = {
        'origin': origin,
        'candidates': transformed_candidates,
        'preferences': preferences,
        '_metadata': external_data.get('metadata', {})  # Guardar metadata original para referencia
    }

    return formatted


def _normalize_payload_time_format(data):
    """
    Normaliza los formatos de tiempo en el payload de HH:MM:SS a HH:MM.

    Args:
        data: Dict con el payload original

    Returns:
        Dict: Payload con tiempos normalizados
    """
    if 'itinerary' in data and 'time_window' in data['itinerary']:
        time_window = data['itinerary']['time_window']

        # Normalizar start
        if 'start' in time_window and isinstance(time_window['start'], str):
            # Convertir HH:MM:SS a HH:MM
            time_window['start'] = time_window['start'][:5] if len(time_window['start']) > 5 else time_window['start']

        # Normalizar end
        if 'end' in time_window and isinstance(time_window['end'], str):
            # Convertir HH:MM:SS a HH:MM
            time_window['end'] = time_window['end'][:5] if len(time_window['end']) > 5 else time_window['end']

    return data


# ============================================================================
# ENDPOINT: OPTIMIZE ACTIVITIES
# ============================================================================

# Servicios para optimización de actividades (lazy initialization)
_activity_optimizer_service = None


def get_activity_optimizer_service():
    """Lazy initialization del activity optimizer service"""
    global _activity_optimizer_service

    if _activity_optimizer_service is None:
        from app.services.activity_optimizer_service import ActivityOptimizerService
        from app.services.mapbox_service import MapboxService

        # Inicializar servicios
        mapbox_api_key = current_app.config.get('MAPBOX_API_KEY') or current_app.config.get('MAPBOX_ACCESS_TOKEN')
        mapbox_service = MapboxService(access_token=mapbox_api_key)
        _activity_optimizer_service = ActivityOptimizerService(mapbox_service)

    return _activity_optimizer_service


@optimization_bp.route('/optimize-activities', methods=['POST'])
@require_json
@handle_errors
def optimize_activities():
    """
    Optimiza el orden y horarios de actividades existentes en un itinerario.

    POST /api/v1/optimization/optimize-activities

    Request body debe cumplir con ActivityOptimizationPayload:
    {
        "itinerary": {
            "id": 123,
            "date": "2025-10-25",
            "origin": {"lat": 20.6597, "lng": -103.3496},
            "time_window": {
                "start": "09:00",
                "end": "18:00",
                "total_minutes": 540
            },
            "budget": {
                "total": 1500.0,
                "avg_per_activity": 300.0
            }
        },
        "activities": [
            {
                "id": 1,
                "name": "Actividad 1",
                "description": "Descripción",
                "location": {"lat": 20.73, "lng": -103.39},
                "category": {"id": "cat1", "name": "Categoría 1"},
                "estimated_duration": 120,
                "estimated_cost": 300.0,
                "rating": 8.8,
                "current_sequence": 1,
                "place_data": {
                    "fsq_id": "...",
                    "hours": {
                        "display": "09:00 - 18:00",
                        "is_open": true,
                        "opening_time": "09:00",
                        "closing_time": "18:00"
                    }
                }
            }
        ],
        "options": {
            "preserve_order": false,
            "minimize_travel_time": true,
            "balance_timing": true
        },
        "metadata": {
            "request_id": "req_123456",
            "timestamp": "2025-10-25T09:00:00Z"
        }
    }

    Returns:
        ActivityOptimizationSuccessResponse o ActivityOptimizationErrorResponse
    """
    start_time = time.time()

    # 1. Obtener datos
    data = request.get_json()
    print(f"Payload: {data.get('itinerary')}")
    print(f"Payload: {data.get('activities')}")

    # 1.1 Normalizar formato de tiempo (HH:MM:SS -> HH:MM)
    data = _normalize_payload_time_format(data)

    # 2. Validar usando Pydantic
    try:
        from app.models.activity_payload import ActivityOptimizationPayload

        payload = ActivityOptimizationPayload(**data)

        current_app.logger.info(f"📋 Optimizando actividades para itinerario {payload.itinerary.id}")
        current_app.logger.info(f"   Request ID: {payload.metadata.request_id}")
        current_app.logger.info(f"   Actividades: {len(payload.activities)}")

    except Exception as e:
        current_app.logger.error(f"Error de validación: {e}")
        return jsonify({
            'success': False,
            'request_id': data.get('metadata', {}).get('request_id', 'unknown'),
            'itinerary_id': data.get('itinerary', {}).get('id', 0),
            'error': {
                'code': 'VALIDATION_ERROR',
                'message': 'Error en la validación de datos',
                'details': str(e),
                'suggestions': [
                    'Verificar que todos los campos requeridos estén presentes',
                    'Verificar que los tipos de datos sean correctos',
                    'Consultar la documentación de la API'
                ]
            }
        }), 400

    # 3. Ejecutar optimización
    try:
        service = get_activity_optimizer_service()
        result = service.optimize_activities(payload)

        # Calcular tiempo de procesamiento
        processing_time = time.time() - start_time

        # Agregar tiempo de procesamiento a metadata
        if 'metadata' in result:
            result['metadata']['processing_time_seconds'] = round(processing_time, 3)

        # Determinar status code basado en resultado
        status_code = 200 if result.get('success') else 400

        current_app.logger.info(
            f"✅ Optimización completada en {processing_time:.2f}s - "
            f"Success: {result.get('success')}"
        )

        return jsonify(result), status_code

    except Exception as e:
        current_app.logger.error(f"❌ Error en optimización: {e}", exc_info=True)

        return jsonify({
            'success': False,
            'request_id': payload.metadata.request_id,
            'itinerary_id': payload.itinerary.id,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': 'Error interno en el procesamiento',
                'details': str(e),
                'suggestions': ['Contactar al soporte técnico']
            }
        }), 500
