import logging
from typing import Dict, List
import itertools
import numpy as np
from flask import current_app

from .mapbox_client import MapboxClient
from app.utils.mapbox_constants import DISTANCE_CORRECTION_FACTOR


class MapboxService:
    """Servicio para manejar operaciones de matriz de distancias con batching."""

    def __init__(self, access_token=None):
        """
        Inicializar el servicio de Mapbox.

        Args:
            access_token: Token de acceso a la API de Mapbox. Si es None, se usa el de configuración.
        """
        # Usar el token proporcionado o el de configuración
        token = access_token

        # Valores por defecto
        api_url = "https://api.mapbox.com"
        timeout = 10
        max_retries = 2

        # Obtener configuración de current_app si está disponible
        if current_app:
            if not token:
                token = current_app.config.get('MAPBOX_ACCESS_TOKEN')
            api_url = current_app.config.get('MAPBOX_API_URL', api_url)
            timeout = current_app.config.get('MAPBOX_TIMEOUT', timeout)
            max_retries = current_app.config.get('MAPBOX_MAX_RETRIES', max_retries)

        if not token:
            raise ValueError("No se proporcionó un token de acceso para Mapbox")

        self.client = MapboxClient(
            access_token=token,
            base_url=api_url,
            timeout=timeout
        )
        self.logger = logging.getLogger(__name__)
        self.max_retries = max_retries
        self.current_profile = 'driving'  # Default profile

    def get_full_distance_matrix(
        self, locations: List[Dict], profile: str = 'driving'
    ) -> Dict:
        """
        Obtiene la matriz de distancias completa con manejo automático de batching.

        Args:
            locations: Lista de ubicaciones (puede exceder 25)
            profile: Perfil de transporte ('driving', 'walking', 'cycling', 'driving-traffic')

        Returns:
            Dict con matrices de duración y distancia consolidadas

        Raises:
            ValueError: Si las ubicaciones son inválidas
        """
        # Guardar profile actual para uso en aproximaciones
        self.current_profile = profile

        # Verificar cache
        cached = matrix_cache.get(locations, profile)
        if cached:
            self.logger.debug("Using cached matrix")
            return cached

        # Validar entrada
        if not locations:
            raise ValueError("Locations list cannot be empty")

        if len(locations) < 2:
            # Matriz trivial para una sola ubicación
            self.logger.info("Single location provided, returning trivial matrix")
            return {
                'durations': [[0]],
                'distances': [[0]],
                'code': 'Ok',
                'sources': [locations[0]],
                'destinations': [locations[0]]
            }

        self.logger.info(f"Processing {len(locations)} locations")

        # Caso simple: sin necesidad de batching
        if len(locations) <= 25:
            result = self.client.get_distance_matrix(locations, profile)
            matrix_cache.set(locations, profile, result)
            return {
                **result,
                'metadata': {
                    'batches_count': 1,
                    'approximated_routes': result.get('metadata', {}).get('approximated_routes', 0),
                    'mapbox_null_routes': result.get('metadata', {}).get('approximated_routes', 0),
                    'total_approximations': result.get('metadata', {}).get('approximated_routes', 0),
                    'approximations_percentage': (
                        result.get('metadata', {}).get('approximated_routes', 0) /
                        (len(locations) * len(locations)) * 100
                    )
                }
            }

        # Caso complejo: necesitamos batching
        result = self._get_batched_distance_matrix(locations, profile)
        matrix_cache.set(locations, profile, result)
        return result

    def _get_batched_distance_matrix(
        self, locations: List[Dict], profile: str
    ) -> Dict:
        """
        Obtiene matriz completa haciendo múltiples requests con batching.

        Args:
            locations: Lista de ubicaciones
            profile: Perfil de transporte

        Returns:
            Dict con matrices consolidadas
        """
        # Crear lista de batches
        batches = []
        batch_size = 24  # 24 + origin = 25

        # Para matrices grandes, procesar en batches
        for start_idx in range(0, len(locations), batch_size):
            end_idx = min(start_idx + batch_size, len(locations))
            batch_locations = locations[start_idx:end_idx]

            # Para cada batch necesitamos el índice original de cada ubicación
            batch = {
                'locations': batch_locations,
                'indices': list(range(start_idx, end_idx))
            }
            batches.append(batch)

        self.logger.info(f"Created {len(batches)} batches")

        # Procesar cada batch
        batch_results = []
        total_null_routes = 0
        for idx, batch_info in enumerate(batches):
            self.logger.debug(f"Processing batch {idx+1}/{len(batches)}")
            try:
                result = self.client.get_distance_matrix(batch_info['locations'], profile)
                batch_results.append({
                    'result': result,
                    'indices': batch_info['indices']
                })
                total_null_routes += result.get('metadata', {}).get('approximated_routes', 0)
            except Exception as e:
                self.logger.error(f"Error processing batch {idx+1}: {e}")
                raise

        # Consolidar matrices
        return self._consolidate_matrices(
            batch_results,
            len(locations),
            locations,
            profile,
            total_null_routes
        )

    def _consolidate_matrices(
        self,
        batch_results: List[Dict],
        total_size: int,
        all_locations: List[Dict],
        profile: str,
        total_null_routes: int
    ) -> Dict:
        """
        Consolida resultados de múltiples batches en una matriz completa.

        Args:
            batch_results: Lista de resultados de batches con sus ubicaciones e índices
            total_size: Tamaño total de la matriz final
            all_locations: Lista completa de ubicaciones con lat/lng
            profile: Tipo de transporte ('driving', 'walking', 'cycling', 'driving-traffic')
            total_null_routes: Número total de rutas nulas detectadas

        Returns:
            Dict con matrices consolidadas y estadísticas
        """
        from app.utils.distance_utils import (
            calculate_haversine_distance,
            estimate_duration_from_distance
        )
        from app.utils.mapbox_constants import DISTANCE_CORRECTION_FACTOR

        # Inicializar matrices vacías
        durations = [[None for _ in range(total_size)] for _ in range(total_size)]
        distances = [[None for _ in range(total_size)] for _ in range(total_size)]

        # Llenar diagonal con ceros
        for i in range(total_size):
            durations[i][i] = 0
            distances[i][i] = 0

        # Copiar valores de los batches y contar valores null
        mapbox_null_count = total_null_routes
        missing_pairs_count = 0

        for batch_info in batch_results:
            batch_durations = batch_info['result']['durations']
            batch_distances = batch_info['result']['distances']
            batch_indices = batch_info['indices']

            for i, src_idx in enumerate(batch_indices):
                for j, dst_idx in enumerate(batch_indices):
                    duration_val = batch_durations[i][j]
                    distance_val = batch_distances[i][j]

                    durations[src_idx][dst_idx] = duration_val
                    distances[src_idx][dst_idx] = distance_val

        # Completar pares faltantes con aproximaciones
        for i in range(total_size):
            for j in range(total_size):
                if distances[i][j] is None:
                    # Calcular aproximación
                    loc_i = all_locations[i]
                    loc_j = all_locations[j]

                    euclidean = calculate_haversine_distance(
                        loc_i['lat'], loc_i['lng'],
                        loc_j['lat'], loc_j['lng']
                    )

                    # Factor de corrección para rutas reales
                    distances[i][j] = euclidean * DISTANCE_CORRECTION_FACTOR

                    # Estimar duración basada en el perfil
                    durations[i][j] = estimate_duration_from_distance(
                        distances[i][j],
                        profile
                    )

                    missing_pairs_count += 1

        # Log de estadísticas de aproximación
        total_cells = total_size * total_size
        total_approximations = missing_pairs_count + mapbox_null_count
        approx_percentage = (total_approximations / total_cells) * 100

        if approx_percentage > 10:
            self.logger.warning(
                f"High number of approximations: {approx_percentage:.1f}% "
                f"({missing_pairs_count} missing pairs, {mapbox_null_count} null routes)"
            )
        else:
            self.logger.info(
                f"Used approximation for {approx_percentage:.1f}% "
                f"({missing_pairs_count} missing pairs, {mapbox_null_count} null routes)"
            )

        return {
            'durations': durations,
            'distances': distances,
            'code': 'Ok',
            'sources': all_locations,
            'destinations': all_locations,
            'profile': profile,
            'metadata': {
                'missing_pairs_count': missing_pairs_count,
                'mapbox_null_routes': mapbox_null_count,
                'total_approximations': total_approximations,
                'approximations_percentage': approx_percentage,
                'batches_count': len(batch_results)
            }
        }

    def _validate_matrix(self, matrix: List[List[float]], size: int) -> None:
        """
        Valida que la matriz cumpla con todas las propiedades requeridas.

        Args:
            matrix: Matriz a validar (lista de listas de números flotantes)
            size: Tamaño esperado de la matriz

        Raises:
            ValueError: Si la matriz no cumple con las validaciones
        """
        # Validar dimensiones
        if len(matrix) != size:
            raise ValueError(
                f"Invalid matrix rows: expected {size}, got {len(matrix)}"
            )

        for i, row in enumerate(matrix):
            if len(row) != size:
                raise ValueError(
                    f"Invalid row length at index {i}: "
                    f"expected {size}, got {len(row)}"
                )

        # Convertir a numpy array para validaciones más eficientes
        matrix_np = np.array(matrix)

        # Verificar valores None
        if np.any(matrix_np == None):  # noqa: E711
            raise ValueError("Matrix contains None values")

        # Verificar no negativos
        if np.any(matrix_np < 0):
            raise ValueError("Matrix contains negative values")

        # Verificar diagonal
        if not np.allclose(np.diag(matrix_np), 0):
            raise ValueError("Matrix diagonal must be zero")

        # Verificar simetría aproximada (10% de tolerancia)
        tolerance = 0.10  # 10%
        max_diff = np.max(
            np.abs(matrix_np - matrix_np.T) /
            (matrix_np + matrix_np.T + np.eye(size))
        )
        if max_diff > tolerance:
            self.logger.warning(
                f"Matrix asymmetry detected: maximum relative difference is {max_diff:.2%}"
            )

    def close(self):
        """Libera los recursos del cliente."""
        self.client.close()
