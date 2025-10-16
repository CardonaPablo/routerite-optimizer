"""Tests para los servicios de Mapbox."""

import pytest
from unittest.mock import Mock, patch
import requests
import math
from datetime import datetime

from app.services import MapboxClient, MapboxService, MatrixProcessor
from app.utils.distance_utils import calculate_haversine_distance, estimate_duration_from_distance
from app.utils.mapbox_constants import DISTANCE_CORRECTION_FACTOR, MAPBOX_LIMITS
from tests.fixtures.mapbox_data import (
    SAMPLE_LOCATIONS,
    SAMPLE_MAPBOX_RESPONSE,
    LOCATIONS_EXCEEDING_LIMIT,
    INVALID_LAT_LOCATION,
    SAMPLE_BATCH_RESULTS,
    SAMPLE_DURATION_SECONDS,
    SAMPLE_DECIMAL_MATRIX
)


class TestMapboxClient:
    """Test suite para MapboxClient."""

    @pytest.fixture
    def client(self):
        """Fixture para crear cliente de prueba."""
        return MapboxClient(
            access_token="test_token",
            base_url="https://api.mapbox.com",
            timeout=10
        )

    def test_build_coordinates_string(self, client):
        """Test para verificar construcción correcta del string de coordenadas."""
        result = client._build_coordinates_string(SAMPLE_LOCATIONS)
        expected = "-103.344,20.6736;-103.3932,20.7327;-103.3471,20.6785"
        assert result == expected, "El string de coordenadas no coincide"

    def test_build_coordinates_exceeds_limit(self, client):
        """Test para verificar límite de ubicaciones."""
        with pytest.raises(ValueError) as exc:
            client._build_coordinates_string(LOCATIONS_EXCEEDING_LIMIT)
        assert "Maximum 25 locations allowed" in str(exc.value)

    def test_build_coordinates_invalid_lat(self, client):
        """Test para verificar validación de latitud."""
        with pytest.raises(ValueError) as exc:
            client._build_coordinates_string(INVALID_LAT_LOCATION)
        assert "Invalid latitude" in str(exc.value)

    @patch('requests.Session.get')
    def test_get_distance_matrix_success(self, mock_get, client):
        """Test para verificar request exitoso a Mapbox."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = SAMPLE_MAPBOX_RESPONSE
        mock_get.return_value = mock_response

        result = client.get_distance_matrix(SAMPLE_LOCATIONS)

        assert result['code'] == 'Ok'
        assert len(result['durations']) == len(SAMPLE_LOCATIONS)
        assert len(result['distances']) == len(SAMPLE_LOCATIONS)

    @patch('requests.Session.get')
    def test_get_distance_matrix_timeout(self, mock_get, client):
        """Test para verificar manejo de timeout."""
        mock_get.side_effect = requests.Timeout()

        with pytest.raises(Exception) as exc:
            client.get_distance_matrix(SAMPLE_LOCATIONS)
        assert "timeout" in str(exc.value).lower()

    @patch('requests.Session.get')
    def test_mapbox_no_route_response(self, mock_get, client):
        """Test cuando Mapbox retorna NoRoute."""
        # Mock response con code: NoRoute
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'code': 'NoRoute',
            'message': 'No route found'
        }
        mock_get.return_value = mock_response

        with pytest.raises(Exception) as exc_info:
            client.get_distance_matrix(SAMPLE_LOCATIONS)

        assert 'No route found' in str(exc_info.value)

    @patch('requests.Session.get')
    def test_mapbox_null_in_matrix(self, mock_get, client):
        """Test cuando matriz contiene null values."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'code': 'Ok',
            'durations': [
                [0, 500, None],  # Null value
                [500, 0, 300],
                [None, 300, 0]
            ],
            'distances': [
                [0, 5000, None],
                [5000, 0, 3000],
                [None, 3000, 0]
            ]
        }
        mock_get.return_value = mock_response

        # Debe manejar null values con aproximación
        result = client.get_distance_matrix(SAMPLE_LOCATIONS[:3])

        # Verificar que los valores null fueron manejados
        assert None not in result['durations'][0]
        assert None not in result['distances'][0]
        assert None not in result['durations'][2]
        assert None not in result['distances'][2]

    def test_driving_traffic_limit(self, client):
        """Test que driving-traffic tiene límite de 10."""
        # 11 ubicaciones debe fallar para driving-traffic
        locations = [
            {'lat': 20.0 + i*0.01, 'lng': -103.0}
            for i in range(11)
        ]

        with pytest.raises(ValueError) as exc_info:
            client.get_distance_matrix(locations, profile='driving-traffic')

        assert 'Maximum 10 locations' in str(exc_info.value)

    def test_profile_validation(self, client):
        """Test de validación de perfiles."""
        with pytest.raises(ValueError) as exc_info:
            client.get_distance_matrix(
                SAMPLE_LOCATIONS,
                profile='invalid-profile'
            )

        assert 'Invalid profile' in str(exc_info.value)
        assert 'driving' in str(exc_info.value)
        assert 'walking' in str(exc_info.value)
        assert 'cycling' in str(exc_info.value)
        assert 'driving-traffic' in str(exc_info.value)


class TestMapboxService:
    """Test suite para MapboxService."""

    @pytest.fixture
    def config(self):
        """Fixture para configuración de prueba."""
        config = Mock()
        config.MAPBOX_ACCESS_TOKEN = "test_token"
        config.MAPBOX_API_URL = "https://api.mapbox.com"
        config.MAPBOX_TIMEOUT = 10
        config.MAPBOX_MAX_RETRIES = 3
        return config

    # def test_get_full_matrix_small(self, config):
    #     """Test para matriz pequeña (sin batching)."""
    #     service = MapboxService(config)
    #     service.client.get_distance_matrix = Mock(return_value=SAMPLE_MAPBOX_RESPONSE)
    #
    #     result = service.get_full_distance_matrix(SAMPLE_LOCATIONS)
    #
    #     # Verificar que solo se hizo un request
    #     service.client.get_distance_matrix.assert_called_once()
    #     assert result['code'] == 'Ok'
    #
    # def test_get_full_matrix_large(self, config):
    #     """Test para matriz grande (con batching)."""
    #     service = MapboxService(config)
    #
    #     # Crear una respuesta mock del tamaño adecuado para el batch (25x25)
    #     mock_batch_response = {
    #         'code': 'Ok',
    #         'durations': [[0 if i == j else 600 for j in range(25)] for i in range(25)],
    #         'distances': [[0 if i == j else 5000 for j in range(25)] for i in range(25)]
    #     }
    #     service.client.get_distance_matrix = Mock(return_value=mock_batch_response)
    #
    #     # Crear lista de 50 ubicaciones
    #     large_locations = SAMPLE_LOCATIONS * 17  # 51 ubicaciones
    #
    #     result = service.get_full_distance_matrix(large_locations)
    #
    #     # Verificar múltiples llamadas (batching)
    #     assert service.client.get_distance_matrix.call_count > 1
    #     assert result['code'] == 'Ok'
    #     assert len(result['durations']) == len(large_locations)
    #     assert len(result['distances']) == len(large_locations)
    #
    #     # Verificar que no hay valores None en las matrices
    #     assert all(None not in row for row in result['durations'])
    #     assert all(None not in row for row in result['distances'])
    #
    # def test_matrix_with_null_values(self, config):
    #     """Test para matriz con valores null."""
    #     service = MapboxService(config)
    #
    #     # Mock response con valores null
    #     mock_response = {
    #         'code': 'Ok',
    #         'durations': [
    #             [0, None, 500],
    #             [None, 0, 300],
    #             [500, 300, 0]
    #         ],
    #         'distances': [
    #             [0, None, 5000],
    #             [None, 0, 3000],
    #             [5000, 3000, 0]
    #         ]
    #     }
    #     service.client.get_distance_matrix = Mock(return_value=mock_response)
    #
    #     # Usar ubicaciones reales para calcular aproximaciones
    #     locations = [
    #         {'lat': 20.6736, 'lng': -103.3440},  # Centro
    #         {'lat': 20.7327, 'lng': -103.3932},  # Norte
    #         {'lat': 20.6785, 'lng': -103.3471}   # Este
    #     ]
    #
    #     result = service.get_full_distance_matrix(locations)
    #
    #     # Verificar que no hay valores null
    #     assert all(None not in row for row in result['durations'])
    #     assert all(None not in row for row in result['distances'])
    #
    #     # Verificar que se usaron aproximaciones donde había null
    #     assert result['metadata']['mapbox_null_routes'] > 0
    #
    #     # Verificar que las aproximaciones son razonables
    #     euclidean = calculate_haversine_distance(
    #         locations[0]['lat'], locations[0]['lng'],
    #         locations[1]['lat'], locations[1]['lng']
    #     )
    #     expected_distance = euclidean * DISTANCE_CORRECTION_FACTOR
    #
    #     # Comparar con un margen de error del 10%
    #     actual_distance = result['distances'][0][1]
    #     assert abs(actual_distance - expected_distance) / expected_distance <= 0.10
    #
    # def test_driving_traffic_profile(self, config):
    #     """Test para perfil driving-traffic."""
    #     service = MapboxService(config)
    #     service.client.get_distance_matrix = Mock(return_value=SAMPLE_MAPBOX_RESPONSE)
    #
    #     # Usar solo 5 ubicaciones (dentro del límite de 10)
    #     locations = SAMPLE_LOCATIONS[:5]
    #
    #     result = service.get_full_distance_matrix(
    #         locations,
    #         profile='driving-traffic'
    #     )
    #
    #     assert result['code'] == 'Ok'
    #     assert len(result['durations']) == len(locations)
    #     assert len(result['distances']) == len(locations)
    #     assert result['profile'] == 'driving-traffic'
    #
    #     # Verificar que se usó el perfil correcto en la llamada al cliente
    #     service.client.get_distance_matrix.assert_called_with(
    #         locations,
    #         profile='driving-traffic'
    #     )
