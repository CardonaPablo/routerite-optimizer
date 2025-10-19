# app/blueprints/status.py - STATUS ENDPOINTS

from flask import Blueprint, jsonify, current_app
from app.utils.cache import get_cache_stats
from app.utils.rate_limiter import get_rate_limit_stats

status_bp = Blueprint('status', __name__)


@status_bp.route('/cache-stats', methods=['GET'])
def cache_stats():
    """
    Estadísticas de cache

    GET /api/v1/status/cache-stats

    Returns:
        Estadísticas del cache en memoria
    """

    try:
        stats = get_cache_stats()

        return jsonify({
            'success': True,
            'cache': stats,
            'timestamp': __import__('time').time()
        }), 200

    except Exception as e:
        current_app.logger.error(f'Error getting cache stats: {e}')
        return jsonify({
            'success': False,
            'error': 'Error getting cache stats',
            'message': str(e)
        }), 500


@status_bp.route('/rate-limit-stats', methods=['GET'])
def rate_limit_stats():
    """
    Estadísticas de rate limiting

    GET /api/v1/status/rate-limit-stats

    Returns:
        Estadísticas del rate limiter
    """

    try:
        stats = get_rate_limit_stats()

        return jsonify({
            'success': True,
            'rate_limiter': stats,
            'timestamp': __import__('time').time()
        }), 200

    except Exception as e:
        current_app.logger.error(f'Error getting rate limit stats: {e}')
        return jsonify({
            'success': False,
            'error': 'Error getting rate limit stats',
            'message': str(e)
        }), 500


@status_bp.route('/metrics', methods=['GET'])
def metrics():
    """
    Métricas del servicio

    GET /api/v1/status/metrics

    Returns:
        Métricas de uso y performance
    """

    try:
        # Obtener estadísticas de cache y rate limiter
        cache_stats = get_cache_stats()
        rate_limit_stats = get_rate_limit_stats()

        metrics_data = {
            'service': {
                'name': current_app.config.get('APP_NAME', 'RouteRite Optimization Service'),
                'version': current_app.config.get('VERSION', '1.0.0'),
                'environment': current_app.config.get('ENV', 'development')
            },
            'cache': {
                'total_entries': cache_stats.get('total_entries', 0),
                'active_entries': cache_stats.get('active_entries', 0),
                'implementation': cache_stats.get('implementation', 'in-memory')
            },
            'rate_limiter': {
                'active_clients': rate_limit_stats.get('active_clients', 0),
                'total_requests_in_window': rate_limit_stats.get('total_requests_in_window', 0),
                'window_size_seconds': rate_limit_stats.get('window_size_seconds', 60),
                'implementation': rate_limit_stats.get('implementation', 'in-memory')
            },
            'performance': {
                'avg_computation_time_ms': 0,  # TODO: Implementar tracking
                'cache_hit_rate': 0,  # TODO: Implementar tracking
                'note': 'Performance metrics tracking not yet implemented'
            }
        }

        return jsonify({
            'success': True,
            'metrics': metrics_data,
            'timestamp': __import__('time').time()
        }), 200

    except Exception as e:
        current_app.logger.error(f'Error getting metrics: {e}')
        return jsonify({
            'success': False,
            'error': 'Error getting metrics',
            'message': str(e)
        }), 500


@status_bp.route('/config', methods=['GET'])
def config_info():
    """
    Información de configuración del servicio (sin datos sensibles)

    GET /api/v1/status/config

    Returns:
        Configuración pública del servicio
    """

    return jsonify({
        'success': True,
        'config': {
            'version': current_app.config.get('VERSION', '1.0.0'),
            'environment': current_app.config.get('ENV', 'development'),
            'debug': current_app.config.get('DEBUG', False),
            'optimization': {
                'solver_timeout_seconds': current_app.config.get('SOLVER_TIMEOUT_SECONDS', 30),
                'max_candidates': current_app.config.get('MAX_CANDIDATES', 50),
                'default_activities': current_app.config.get('DEFAULT_ACTIVITIES', 5),
                'min_activities': current_app.config.get('MIN_ACTIVITIES', 3),
                'max_activities': current_app.config.get('MAX_ACTIVITIES', 7)
            },
            'rate_limiting': {
                'enabled': current_app.config.get('RATE_LIMIT_ENABLED', True),
                'requests_per_minute': current_app.config.get('RATE_LIMIT_PER_MINUTE', 60)
            },
            'cache': {
                'ttl_seconds': current_app.config.get('CACHE_TTL', 3600),
                'implementation': 'in-memory'
            }
        },
        'timestamp': __import__('time').time()
    }), 200


@status_bp.route('/<job_id>', methods=['GET'])
def get_job_status(job_id):
    """
    Obtiene el estado de un job de optimización

    Args:
        job_id: ID del job

    Returns:
        JSON con estado del job
    """
    # Por ahora, placeholder para futura implementación de jobs asíncronos
    return jsonify({
        'success': False,
        'job_id': job_id,
        'status': 'not_implemented',
        'message': 'Async job tracking not yet implemented. Use synchronous optimization endpoint.'
    }), 501


@status_bp.route('/jobs', methods=['GET'])
def list_jobs():
    """
    Lista todos los jobs recientes

    Returns:
        JSON con lista de jobs
    """
    # Por ahora, placeholder para futura implementación de jobs asíncronos
    return jsonify({
        'success': False,
        'jobs': [],
        'message': 'Async job tracking not yet implemented. All optimizations are synchronous.'
    }), 501
