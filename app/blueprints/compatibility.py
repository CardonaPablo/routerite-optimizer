# app/blueprints/compatibility.py - ENDPOINT DE COMPATIBILIDAD

"""
Blueprint para mantener compatibilidad con servicios externos.
Acepta el formato legacy y lo transforma al formato interno.
"""

from flask import Blueprint, request, jsonify, current_app
import time

from app.schemas.compatibility_schemas import (
    transform_external_to_internal,
    transform_internal_to_external
)
from app.schemas.request_schemas import validate_optimization_request
from app.utils.cache import get_cached_solution, cache_solution
from app.utils.rate_limiter import check_rate_limit
from app.utils.decorators import require_json, handle_errors

compatibility_bp = Blueprint('compatibility', __name__)

# Servicios (lazy initialization)
_optimizer_service = None


def get_optimizer_service():
    """Lazy initialization del optimizer service"""
    global _optimizer_service

    if _optimizer_service is None:
        from app.services.optimizer_service import OptimizerService
        from app.services.mapbox_service import MapboxService
        from app.services.scoring_service import ScoringService

        mapbox_api_key = current_app.config.get('MAPBOX_API_KEY') or current_app.config.get('MAPBOX_ACCESS_TOKEN')
        mapbox_service = MapboxService(mapbox_api_key)
        scoring_service = ScoringService()
        _optimizer_service = OptimizerService(mapbox_service, scoring_service)

    return _optimizer_service


@compatibility_bp.route('/optimize', methods=['POST'])
@require_json
@handle_errors
def optimize_legacy():
    """
    Endpoint de compatibilidad con formato legacy/externo

    POST /api/v1/compat/optimize

    Acepta:
    {
        "itinerary": {...},
        "candidate_places": [...],
        "metadata": {...}
    }

    Retorna formato externo esperado con optimized_activities
    """

    start_time = time.time()

    # 1. Obtener datos en formato externo
    external_data = request.get_json()

    current_app.logger.info(
        f'Legacy optimization request received: '
        f'request_id={external_data.get("metadata", {}).get("request_id", "unknown")}'
    )

    # 2. Transformar a formato interno
    try:
        internal_data = transform_external_to_internal(external_data)

        # Guardar metadata original para la respuesta
        original_metadata = internal_data.pop('_metadata', {})
        original_metadata['candidates_count'] = len(internal_data.get('candidates', []))
        original_metadata['budget_total'] = internal_data['preferences'].get('budget_total', 0)

    except Exception as e:
        current_app.logger.error(f'Error transforming payload: {e}')
        return jsonify({
            'success': False,
            'request_id': external_data.get('metadata', {}).get('request_id', ''),
            'itinerary_id': external_data.get('itinerary', {}).get('id', 0),
            'error': 'Payload transformation error',
            'message': str(e)
        }), 400

    # 3. Validar datos transformados
    validated_data, errors = validate_optimization_request(internal_data)
    if errors:
        current_app.logger.warning(f'Validation errors: {errors}')
        return jsonify({
            'success': False,
            'request_id': original_metadata.get('request_id', ''),
            'itinerary_id': original_metadata.get('itinerary_id', 0),
            'error': 'Validation error',
            'details': errors
        }), 400

    # 4. Verificar rate limit
    client_id = request.headers.get('X-Client-ID', request.remote_addr)
    rate_limit_ok, rate_limit_msg = check_rate_limit(client_id)

    if not rate_limit_ok:
        current_app.logger.warning(f'Rate limit exceeded for client: {client_id}')
        return jsonify({
            'success': False,
            'request_id': original_metadata.get('request_id', ''),
            'error': 'Rate limit exceeded',
            'message': rate_limit_msg
        }), 429

    # 5. Ejecutar optimización
    current_app.logger.info('Executing optimization...')

    try:
        optimizer = get_optimizer_service()
        result = optimizer.optimize_itinerary(validated_data)

        # 6. Transformar respuesta a formato externo
        from app.schemas.response_schemas import format_optimization_response
        internal_response = format_optimization_response(result)

        # Agregar tiempo de cómputo
        computation_time = (time.time() - start_time) * 1000
        internal_response['metadata']['computation_time_ms'] = computation_time

        # Transformar a formato externo
        external_response = transform_internal_to_external(
            internal_response,
            original_metadata
        )

        # 7. Log resultado
        current_app.logger.info(
            f'Legacy optimization completed: '
            f'request_id={original_metadata.get("request_id")}, '
            f'success={external_response["success"]}, '
            f'activities={external_response.get("summary", {}).get("activities_count", 0)}, '
            f'time={computation_time:.2f}ms'
        )

        return jsonify(external_response), 200

    except TimeoutError:
        current_app.logger.error('Optimization timeout')
        return jsonify({
            'success': False,
            'request_id': original_metadata.get('request_id', ''),
            'itinerary_id': original_metadata.get('itinerary_id', 0),
            'error': 'Optimization timeout',
            'message': 'La optimización tomó demasiado tiempo'
        }), 408

    except Exception as e:
        current_app.logger.error(f'Optimization error: {str(e)}', exc_info=True)

        error_message = str(e) if current_app.config.get('DEBUG', False) else 'Error al optimizar itinerario'

        return jsonify({
            'success': False,
            'request_id': original_metadata.get('request_id', ''),
            'itinerary_id': original_metadata.get('itinerary_id', 0),
            'error': 'Internal server error',
            'message': error_message
        }), 500
# app/schemas/compatibility_schemas.py - SCHEMAS DE COMPATIBILIDAD

"""
Schemas y transformers para mantener compatibilidad con otros servicios.

Este módulo convierte entre el formato estándar de RouteRite y el formato
usado por servicios legacy/externos.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime


def transform_external_to_internal(external_payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transforma payload externo al formato interno de RouteRite

    Args:
        external_payload: Payload en formato externo (con itinerary, candidate_places, etc)

    Returns:
        Dict en formato interno (con origin, candidates, preferences)
    """
    itinerary = external_payload.get('itinerary', {})
    candidate_places = external_payload.get('candidate_places', [])
    metadata = external_payload.get('metadata', {})

    # Extraer origin
    origin_coords = itinerary.get('origin', {})
    origin = {
        'latitude': origin_coords.get('lat'),
        'longitude': origin_coords.get('lng'),
        'name': metadata.get('destination', 'Origin')
    }

    # Transformar candidate_places a candidates
    candidates = []
    print("Candidate places: ",  candidate_places)
    for place in candidate_places:
        location = place.get('location', {})
        candidate = {
            'id': str(place.get('fsq_id', place.get('id', ''))),
            'name': place.get('name', ''),
            'latitude': location.get('lat'),
            'longitude': location.get('lng'),
            'score': int(place.get('score', 50)),
            'cost': float(place.get('estimated_cost', 0)),
            'duration_minutes': int(place.get('visit_duration_minutes', 60)),
            'opening_time': place.get('opening_time', '00:00'),
            'closing_time': place.get('closing_time', '23:59'),
            'experience_type': place.get('experience_type', 'general')
        }
        candidates.append(candidate)

    # Extraer preferences
    time_window = itinerary.get('time_window', {})
    budget = itinerary.get('budget', {})
    constraints = itinerary.get('constraints', {})
    prefs = itinerary.get('preferences', {})

    activities_constraint = constraints.get('activities', {})

    preferences = {
        'start_time': time_window.get('start', '08:00'),
        'end_time': time_window.get('end', '20:00'),
        'max_places': activities_constraint.get('max', 5),
        'budget_total': budget.get('total', float('inf')),
        'experience_weights': {}  # Se puede derivar de experience_type_ids si es necesario
    }

    # Formato interno
    internal_payload = {
        'origin': origin,
        'candidates': candidates,
        'preferences': preferences,
        '_metadata': {  # Metadata interna para tracking
            'request_id': metadata.get('request_id'),
            'itinerary_id': itinerary.get('id'),
            'destination': metadata.get('destination'),
            'travelers_count': metadata.get('travelers_count', 1)
        }
    }

    return internal_payload


def transform_internal_to_external(internal_response: Dict[str, Any],
                                   original_metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transforma respuesta interna al formato externo esperado

    Args:
        internal_response: Respuesta en formato interno de RouteRite
        original_metadata: Metadata del request original

    Returns:
        Dict en formato externo esperado
    """

    if not internal_response.get('success'):
        # Respuesta de error
        return {
            'success': False,
            'request_id': original_metadata.get('request_id', ''),
            'itinerary_id': original_metadata.get('itinerary_id', 0),
            'error': internal_response.get('error', 'Unknown error'),
            'message': internal_response.get('message', ''),
            'metadata': {
                'generated_at': datetime.utcnow().isoformat() + 'Z',
                'processor': 'RouteRite Optimizer',
                'optimization_model': 'OR-Tools VRP'
            }
        }

    # Transformar itinerario a optimized_activities
    itinerary = internal_response.get('itinerary', [])
    optimized_activities = []

    for i, stop in enumerate(itinerary):
        # Saltar el depot (origen/fin)
        if stop.get('place_id') == '0' or stop.get('is_depot'):
            continue

        activity = {
            'position': len(optimized_activities) + 1,
            'fsq_id': stop.get('place_id'),
            'name': stop.get('name'),
            'location': {
                'lat': stop['location']['latitude'],
                'lng': stop['location']['longitude']
            },
            'timing': {
                'arrival_time': stop.get('arrival_time'),
                'departure_time': stop.get('departure_time'),
                'visit_duration_minutes': stop.get('duration_minutes', 0)
            },
            'cost': {
                'estimated_cost': stop.get('cost', 0),
                'currency': 'MXN'
            },
            'quality': {
                'score': stop.get('score', 0),
                'rating': stop.get('score', 0) / 20.0,  # Convertir 0-100 a 0-5
                'experience_type': stop.get('experience_type', 'general')
            },
            'travel_from_previous': stop.get('travel_from_previous', {})
        }
        optimized_activities.append(activity)

    # Extraer métricas
    metrics = internal_response.get('metrics', {})
    metadata_internal = internal_response.get('metadata', {})

    # Construir summary
    total_cost = metrics.get('total_cost', 0)
    budget_total = original_metadata.get('budget_total', 0)

    summary = {
        'activities_count': metrics.get('places_visited', 0),
        'time_stats': {
            'first_arrival': optimized_activities[0]['timing']['arrival_time'] if optimized_activities else '00:00',
            'last_departure': optimized_activities[-1]['timing']['departure_time'] if optimized_activities else '00:00',
            'total_duration_minutes': metrics.get('total_duration_minutes', 0),
            'total_visit_time_minutes': metrics.get('total_visit_time_minutes', 0),
            'total_travel_time_minutes': metrics.get('total_travel_time_minutes', 0),
            'time_utilization': _calculate_time_utilization(metrics)
        },
        'budget_stats': {
            'total_estimated_cost': total_cost,
            'budget_available': budget_total,
            'budget_remaining': max(0, budget_total - total_cost),
            'budget_utilization': (total_cost / budget_total * 100) if budget_total > 0 else 0,
            'currency': 'MXN'
        },
        'quality_stats': {
            'average_score': metrics.get('average_score', 0),
            'average_rating': metrics.get('average_score', 0) / 20.0,  # 0-100 a 0-5
            'categories_distribution': metrics.get('experience_diversity', {})
        }
    }

    # Construir optimization_info
    optimization_info = {
        'solution_status': metadata_internal.get('solver_status', 'UNKNOWN'),
        'objective_value': metrics.get('total_score', 0),
        'solve_time_seconds': metadata_internal.get('computation_time_ms', 0) / 1000.0,
        'candidates_provided': original_metadata.get('candidates_count', 0),
        'candidates_selected': metrics.get('places_visited', 0),
        'selection_ratio': _calculate_selection_ratio(metrics, original_metadata),
        'algorithm': 'OR-Tools VRP with Time Windows'
    }

    # Respuesta exitosa en formato externo
    external_response = {
        'success': True,
        'request_id': original_metadata.get('request_id', ''),
        'itinerary_id': original_metadata.get('itinerary_id', 0),
        'optimized_activities': optimized_activities,
        'summary': summary,
        'optimization_info': optimization_info,
        'metadata': {
            'generated_at': datetime.utcnow().isoformat() + 'Z',
            'processor': 'RouteRite Optimizer',
            'optimization_model': 'OR-Tools VRP'
        }
    }

    return external_response


def _calculate_time_utilization(metrics: Dict[str, Any]) -> float:
    """Calcula utilización del tiempo (visitas vs total)"""
    total_time = metrics.get('total_duration_minutes', 0)
    visit_time = metrics.get('total_visit_time_minutes', 0)

    if total_time == 0:
        return 0.0

    return round((visit_time / total_time) * 100, 2)


def _calculate_selection_ratio(metrics: Dict[str, Any], metadata: Dict[str, Any]) -> float:
    """Calcula ratio de selección (seleccionados / candidatos)"""
    selected = metrics.get('places_visited', 0)
    provided = metadata.get('candidates_count', 0)

    if provided == 0:
        return 0.0

    return round((selected / provided) * 100, 2)

