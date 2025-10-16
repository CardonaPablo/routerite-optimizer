"""Cache para matrices de distancia."""

from typing import Optional, Dict, List
import hashlib
import json


class MatrixCache:
    """Simple in-memory cache para matrices."""

    def __init__(self):
        self._cache: Dict[str, Dict] = {}

    def _generate_key(self, locations: List[Dict], profile: str) -> str:
        """
        Generar key único para cache.

        Args:
            locations: Lista de ubicaciones
            profile: Perfil de transporte

        Returns:
            Hash MD5 de la combinación de ubicaciones y perfil
        """
        # Crear string con coordenadas ordenadas
        coords_str = json.dumps(
            sorted([(loc['lat'], loc['lng']) for loc in locations]),
            sort_keys=True
        )
        key_str = f"{coords_str}:{profile}"
        return hashlib.md5(key_str.encode()).hexdigest()

    def get(self, locations: List[Dict], profile: str) -> Optional[Dict]:
        """
        Obtener de cache.

        Args:
            locations: Lista de ubicaciones
            profile: Perfil de transporte

        Returns:
            Datos cacheados o None si no existe
        """
        key = self._generate_key(locations, profile)
        return self._cache.get(key)

    def set(self, locations: List[Dict], profile: str, data: Dict):
        """
        Guardar en cache.

        Args:
            locations: Lista de ubicaciones
            profile: Perfil de transporte
            data: Datos a cachear
        """
        key = self._generate_key(locations, profile)
        self._cache[key] = data

    def clear(self):
        """Limpiar cache."""
        self._cache.clear()


# Instancia global (simple, para fase inicial)
matrix_cache = MatrixCache()
