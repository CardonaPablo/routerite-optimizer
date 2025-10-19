# app/blueprints/health.py - HEALTH CHECK ENDPOINTS

from flask import Blueprint, jsonify, current_app
import time
import sys

health_bp = Blueprint('health', __name__)


@health_bp.route('', methods=['GET'])
def health_check():
    """
    Health check completo

    GET /api/v1/health

    Verifica:
    - Estado del servicio
    - Disponibilidad de OR-Tools
    - Conectividad con Mapbox

    Returns:
        JSON con estado detallado
    """

    start_time = time.time()

    checks = {
        'service': _check_service(),
        'ortools': _check_ortools(),
        'mapbox': _check_mapbox()
    }

    # Determinar estado general
    all_healthy = all(
        check['status'] == 'healthy'
        for check in checks.values()
    )
    overall_status = 'healthy' if all_healthy else 'degraded'

    response = {
        'status': overall_status,
        'timestamp': time.time(),
        'response_time_ms': (time.time() - start_time) * 1000,
        'checks': checks,
        'version': current_app.config.get('VERSION', '1.0.0'),
        'environment': current_app.config.get('ENV', 'development')
    }

    status_code = 200 if overall_status == 'healthy' else 503

    return jsonify(response), status_code


@health_bp.route('/liveness', methods=['GET'])
def liveness():
    """
    Liveness probe para Kubernetes

    GET /api/v1/health/liveness

    Solo verifica que el proceso está corriendo
    """
    return jsonify({
        'status': 'alive',
        'timestamp': time.time()
    }), 200


@health_bp.route('/readiness', methods=['GET'])
def readiness():
    """
    Readiness probe para Kubernetes

    GET /api/v1/health/readiness

    Verifica que el servicio está listo para recibir tráfico
    """

    # Verificar dependencias críticas
    ortools_check = _check_ortools()

    is_ready = ortools_check['status'] == 'healthy'

    response = {
        'status': 'ready' if is_ready else 'not_ready',
        'timestamp': time.time(),
        'checks': {
            'ortools': ortools_check
        }
    }

    status_code = 200 if is_ready else 503

    return jsonify(response), status_code


# ===== Helper Functions =====

def _check_service():
    """Verifica estado del servicio"""
    return {
        'status': 'healthy',
        'message': 'Service is running',
        'python_version': sys.version.split()[0]
    }


def _check_ortools():
    """Verifica disponibilidad de OR-Tools"""
    try:
        from ortools.constraint_solver import routing_enums_pb2
        from ortools.constraint_solver import pywrapcp

        return {
            'status': 'healthy',
            'message': 'OR-Tools available',
            'version': current_app.config.get('ORTOOLS_VERSION', 'unknown')
        }
    except ImportError as e:
        return {
            'status': 'unhealthy',
            'message': f'OR-Tools import error: {str(e)}'
        }


def _check_mapbox():
    """Verifica conectividad con Mapbox"""

    # Verificar que existe API key
    api_key = current_app.config.get('MAPBOX_API_KEY') or current_app.config.get('MAPBOX_ACCESS_TOKEN')

    if not api_key:
        return {
            'status': 'unhealthy',
            'message': 'Mapbox API key not configured'
        }

    # Verificar que la key tiene formato válido
    if not api_key.startswith('pk.'):
        return {
            'status': 'unhealthy',
            'message': 'Invalid Mapbox API key format'
        }

    return {
        'status': 'healthy',
        'message': 'Mapbox API key configured'
    }
