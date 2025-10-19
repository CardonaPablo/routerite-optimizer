# app/utils/cache.py - CACHE UTILITIES (Sin Redis)

"""
Utilidades de cache simplificadas sin Redis.
Por ahora usa cache en memoria (dict), se puede migrar a Redis posteriormente.
"""

import time
from typing import Dict, Any, Optional

# Cache en memoria simple
_cache: Dict[str, Dict[str, Any]] = {}

# TTL por defecto (segundos)
DEFAULT_TTL = 3600


def get_cached_solution(cache_key: str) -> Optional[Dict[str, Any]]:
    """
    Obtiene una solución del cache

    Args:
        cache_key: Clave del cache

    Returns:
        Solución cacheada o None si no existe o expiró
    """
    if cache_key not in _cache:
        return None

    entry = _cache[cache_key]

    # Verificar si expiró
    if time.time() > entry['expires_at']:
        del _cache[cache_key]
        return None

    return entry['data']


def cache_solution(cache_key: str, solution: Dict[str, Any], ttl: int = DEFAULT_TTL) -> None:
    """
    Guarda una solución en el cache

    Args:
        cache_key: Clave del cache
        solution: Solución a cachear
        ttl: Tiempo de vida en segundos
    """
    _cache[cache_key] = {
        'data': solution,
        'expires_at': time.time() + ttl,
        'created_at': time.time()
    }

    # Limpiar cache viejo si hay demasiadas entradas
    _cleanup_cache()


def clear_cache() -> None:
    """Limpia todo el cache"""
    _cache.clear()


def _cleanup_cache() -> None:
    """
    Limpia entradas expiradas del cache
    Se ejecuta automáticamente cuando hay muchas entradas
    """
    # Solo limpiar si hay más de 1000 entradas
    if len(_cache) <= 1000:
        return

    current_time = time.time()
    expired_keys = [
        key for key, entry in _cache.items()
        if current_time > entry['expires_at']
    ]

    for key in expired_keys:
        del _cache[key]


def get_cache_stats() -> Dict[str, Any]:
    """
    Obtiene estadísticas del cache

    Returns:
        Dict con estadísticas
    """
    current_time = time.time()

    total_entries = len(_cache)
    expired_entries = sum(
        1 for entry in _cache.values()
        if current_time > entry['expires_at']
    )

    return {
        'total_entries': total_entries,
        'active_entries': total_entries - expired_entries,
        'expired_entries': expired_entries,
        'implementation': 'in-memory'
    }

