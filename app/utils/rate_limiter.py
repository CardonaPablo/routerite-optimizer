# app/utils/rate_limiter.py - RATE LIMITING (Sin Redis)

"""
Rate limiter simplificado sin Redis.
Usa diccionario en memoria para tracking de requests.
"""

import time
from typing import Dict, Tuple
from flask import current_app

# Storage en memoria para rate limiting
_rate_limit_storage: Dict[str, list] = {}

# Ventana de tiempo (segundos)
WINDOW_SIZE = 60


def check_rate_limit(client_id: str) -> Tuple[bool, str]:
    """
    Verifica si el cliente ha excedido el rate limit
    
    Args:
        client_id: Identificador del cliente (IP, API key, etc)
        
    Returns:
        Tuple de (permitido: bool, mensaje: str)
    """
    # Verificar si rate limiting está habilitado
    if not current_app.config.get('RATE_LIMIT_ENABLED', True):
        return True, 'Rate limiting disabled'
    
    max_requests = current_app.config.get('RATE_LIMIT_PER_MINUTE', 60)
    current_time = time.time()
    
    # Obtener requests del cliente
    if client_id not in _rate_limit_storage:
        _rate_limit_storage[client_id] = []
    
    requests = _rate_limit_storage[client_id]
    
    # Limpiar requests antiguos (fuera de la ventana)
    cutoff_time = current_time - WINDOW_SIZE
    requests = [req_time for req_time in requests if req_time > cutoff_time]
    _rate_limit_storage[client_id] = requests
    
    # Verificar límite
    if len(requests) >= max_requests:
        return False, f'Rate limit exceeded: {max_requests} requests per minute'
    
    # Agregar request actual
    requests.append(current_time)
    
    return True, 'OK'


def reset_rate_limit(client_id: str) -> None:
    """
    Resetea el rate limit para un cliente
    
    Args:
        client_id: Identificador del cliente
    """
    if client_id in _rate_limit_storage:
        del _rate_limit_storage[client_id]


def get_rate_limit_stats() -> Dict:
    """
    Obtiene estadísticas del rate limiter
    
    Returns:
        Dict con estadísticas
    """
    current_time = time.time()
    cutoff_time = current_time - WINDOW_SIZE
    
    active_clients = 0
    total_requests = 0
    
    for client_id, requests in _rate_limit_storage.items():
        # Contar solo requests activos
        active_requests = [r for r in requests if r > cutoff_time]
        if active_requests:
            active_clients += 1
            total_requests += len(active_requests)
    
    return {
        'active_clients': active_clients,
        'total_requests_in_window': total_requests,
        'window_size_seconds': WINDOW_SIZE,
        'implementation': 'in-memory'
    }


def cleanup_rate_limit_storage() -> None:
    """
    Limpia el storage de rate limiting
    Elimina entradas viejas para evitar memory leaks
    """
    current_time = time.time()
    cutoff_time = current_time - WINDOW_SIZE
    
    # Limpiar clientes sin requests recientes
    clients_to_remove = []
    
    for client_id, requests in _rate_limit_storage.items():
        # Limpiar requests antiguos
        active_requests = [r for r in requests if r > cutoff_time]
        
        if active_requests:
            _rate_limit_storage[client_id] = active_requests
        else:
            clients_to_remove.append(client_id)
    
    # Eliminar clientes inactivos
    for client_id in clients_to_remove:
        del _rate_limit_storage[client_id]
# app/schemas/__init__.py

"""
Schemas para validación de requests y responses
"""

from app.schemas.request_schemas import validate_optimization_request
from app.schemas.response_schemas import format_optimization_response

__all__ = ['validate_optimization_request', 'format_optimization_response']

