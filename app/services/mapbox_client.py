import logging
import time
from typing import Dict, List

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

from app.utils.mapbox_constants import MAPBOX_LIMITS, VALID_MAPBOX_PROFILES
from .rate_limiter import mapbox_rate_limiter


class MapboxClient:
    """Cliente para interactuar con Mapbox Distance Matrix API."""

    def __init__(self, access_token: str, base_url: str, timeout: int):
        """
        Inicializar el cliente de Mapbox.

        Args:
            access_token: Token de acceso de Mapbox
            base_url: URL base de la API
            timeout: Timeout en segundos para las peticiones
        """
        if not access_token:
            raise ValueError("Mapbox access token is required")

        self.access_token = access_token
        self.base_url = base_url
        self.timeout = timeout
        self.session = requests.Session()
        self.logger = logging.getLogger(__name__)

        # Configurar estrategia de retry
        retry_strategy = Retry(
            total=3,
            status_forcelist=[429, 500, 502, 503, 504],
            backoff_factor=1,
            allowed_methods=["GET", "POST"]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

        # Log de inicialización
        self.logger.info(
            f"Mapbox client initialized with token {access_token[:10]}..."
        )

    def _build_coordinates_string(self, locations: List[Dict]) -> str:
        """
        Construye el string de coordenadas para la API de Mapbox.

        Args:
            locations: Lista de ubicaciones con 'lat' y 'lng'

        Returns:
            String formateado de coordenadas

        Raises:
            ValueError: Si la lista está vacía, excede el límite o tiene coordenadas inválidas
        """
        if not locations:
            raise ValueError("Locations list cannot be empty")

        # Verificar límite global de Mapbox
        if len(locations) > 25:
            raise ValueError(f"Maximum 25 locations allowed, got {len(locations)}")

        coords = []
        for loc in locations:
            lat = loc['lat']
            lng = loc['lng']

            # Validar rangos
            if not (-90 <= lat <= 90):
                raise ValueError(f"Invalid latitude: {lat}")
            if not (-180 <= lng <= 180):
                raise ValueError(f"Invalid longitude: {lng}")

            # Mapbox usa lng,lat (orden invertido)
            coords.append(f"{lng},{lat}")

        return ";".join(coords)

    @mapbox_rate_limiter
    def get_distance_matrix(
        self, locations: List[Dict], profile: str = 'driving'
    ) -> Dict:
        """
        Obtener matriz de distancias desde Mapbox.

        Args:
            locations: Lista de ubicaciones
            profile: Perfil de transporte ('driving', 'walking', 'cycling', 'driving-traffic')

        Returns:
            Dict con matrices de duración y distancia

        Raises:
            ValueError: Si el perfil es inválido o se excede el límite de ubicaciones
            Exception: Si hay errores de API o validación
        """
        # Validar profile
        if profile not in VALID_MAPBOX_PROFILES:
            raise ValueError(
                f"Invalid profile: {profile}. "
                f"Valid profiles: {', '.join(VALID_MAPBOX_PROFILES)}"
            )

        # Verificar límite según profile
        max_locations = MAPBOX_LIMITS[profile]['max_locations']
        if len(locations) > max_locations:
            raise ValueError(
                f"Maximum {max_locations} locations allowed for profile '{profile}', "
                f"got {len(locations)}"
            )

        try:
            # Obtener request_id para logging
            try:
                from app.middleware.request_tracking import get_request_id
                request_id = get_request_id()
            except RuntimeError:
                request_id = 'test'

            try:
                from app.utils.logger import (
                    log_mapbox_request,
                    log_mapbox_response,
                    log_mapbox_error
                )
                log_mapbox_request(len(locations), profile, request_id)
            except Exception:
                pass

            start_time = time.time()
            coordinates = self._build_coordinates_string(locations)
            url = f"{self.base_url}/directions-matrix/v1/mapbox/{profile}/{coordinates}"

            params = {
                'access_token': self.access_token,
                'sources': 'all',
                'destinations': 'all',
                'annotations': 'duration,distance'
            }

            response = self.session.get(url, params=params, timeout=self.timeout)
            duration = time.time() - start_time

            try:
                log_mapbox_response(duration, response.status_code, request_id)
            except Exception:
                pass

            # Manejar códigos de estado HTTP
            if response.status_code == 401:
                raise Exception("Invalid Mapbox access token")
            elif response.status_code == 429:
                raise Exception("Mapbox rate limit exceeded")
            elif response.status_code >= 500:
                raise Exception("Mapbox service unavailable")

            response.raise_for_status()
            data = response.json()

            # Verificar code de respuesta
            if 'code' not in data:
                raise Exception("Invalid response from Mapbox: missing 'code' field")

            if data['code'] == 'NoRoute':
                raise Exception(
                    "No route found between coordinates. Check for impossible routes "
                    "(e.g., routes over oceans) or incorrect coordinates."
                )

            if data['code'] != 'Ok':
                error_msg = data.get('message', 'Unknown error')
                raise Exception(f"Mapbox API error: {data['code']} - {error_msg}")

            # Verificar que tiene las claves esperadas
            required_keys = ['durations', 'distances']
            missing_keys = [key for key in required_keys if key not in data]
            if missing_keys:
                raise Exception(f"Invalid response: missing keys {missing_keys}")

            # Procesar valores null usando aproximaciones
            durations = data['durations']
            distances = data['distances']

            for i in range(len(locations)):
                for j in range(len(locations)):
                    if durations[i][j] is None or distances[i][j] is None:
                        # Calcular aproximación
                        from app.utils.distance_utils import (
                            calculate_haversine_distance,
                            estimate_duration_from_distance
                        )
                        from app.utils.mapbox_constants import DISTANCE_CORRECTION_FACTOR

                        euclidean = calculate_haversine_distance(
                            locations[i]['lat'], locations[i]['lng'],
                            locations[j]['lat'], locations[j]['lng']
                        )

                        distances[i][j] = euclidean * DISTANCE_CORRECTION_FACTOR
                        durations[i][j] = estimate_duration_from_distance(
                            distances[i][j],
                            profile
                        )

            return {
                'durations': durations,
                'distances': distances,
                'code': data['code'],
                'sources': data.get('sources', []),
                'destinations': data.get('destinations', []),
                'profile': profile,
                'metadata': {
                    'approximated_routes': sum(
                        1 for i, row in enumerate(data['durations'])
                        for j, val in enumerate(row)
                        if val is None or data['distances'][i][j] is None
                    )
                }
            }

        except requests.Timeout:
            error_msg = "Mapbox service timeout"
            try:
                log_mapbox_error(error_msg, request_id)
            except Exception:
                pass
            raise Exception(error_msg)
        except Exception as e:
            error_msg = f"Mapbox service error: {str(e)}"
            try:
                log_mapbox_error(error_msg, request_id)
            except Exception:
                pass
            raise

    def close(self):
        """Cierra la sesión HTTP."""
        self.session.close()
        self.logger.debug("Mapbox client session closed")
