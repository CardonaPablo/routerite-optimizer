"""Servicios de la aplicación."""

from .mapbox_client import MapboxClient
from .mapbox_service import MapboxService
from .matrix_processor import MatrixProcessor
from .scoring_service import ScoringService  # NUEVO


def create_mapbox_service(config) -> MapboxService:
    """
    Crear instancia de MapboxService.

    Args:
        config: Configuración con credenciales y parámetros de Mapbox

    Returns:
        Instancia configurada de MapboxService
    """
    return MapboxService(config)


def create_scoring_service(config=None) -> ScoringService:  # NUEVO
    """Crear instancia de ScoringService."""
    return ScoringService(config)


__all__ = [
    'MapboxClient',
    'MapboxService',
    'MatrixProcessor',
    'ScoringService',  # NUEVO
    'create_mapbox_service',
    'create_scoring_service',  # NUEVO
]
