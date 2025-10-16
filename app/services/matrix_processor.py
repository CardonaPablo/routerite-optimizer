from typing import Dict, List
from datetime import datetime


class MatrixProcessor:
    """Clase para procesar matrices obtenidas de Mapbox."""

    @staticmethod
    def normalize_to_minutes(durations_seconds: List[List[float]]) -> List[List[float]]:
        """
        Convertir durations de segundos a minutos.

        Args:
            durations_seconds: Matriz de duraciones en segundos

        Returns:
            Matriz de duraciones en minutos
        """
        return [
            [seconds / 60 for seconds in row]
            for row in durations_seconds
        ]

    @staticmethod
    def round_matrix(matrix: List[List[float]], decimals: int = 2) -> List[List[float]]:
        """
        Redondear valores de la matriz.

        Args:
            matrix: Matriz a redondear
            decimals: Número de decimales

        Returns:
            Matriz con valores redondeados
        """
        return [
            [round(value, decimals) for value in row]
            for row in matrix
        ]

    @staticmethod
    def create_distance_matrix_dict(
        locations: List[Dict],
        durations_seconds: List[List[float]],
        distances_meters: List[List[float]],
        profile: str = 'driving'
    ) -> Dict:
        """
        Crear diccionario estructurado con toda la información.

        Args:
            locations: Lista de ubicaciones
            durations_seconds: Matriz de duraciones en segundos
            distances_meters: Matriz de distancias en metros
            profile: Perfil de transporte usado

        Returns:
            Diccionario con toda la información estructurada
        """
        # Normalizar duraciones a minutos
        durations_minutes = MatrixProcessor.normalize_to_minutes(durations_seconds)

        # Redondear valores
        durations_minutes = MatrixProcessor.round_matrix(durations_minutes, 2)
        distances_meters = MatrixProcessor.round_matrix(distances_meters, 0)

        # Enriquecer locations con índice
        indexed_locations = [
            {**loc, 'index': idx}
            for idx, loc in enumerate(locations)
        ]

        return {
            'size': len(locations),
            'locations': indexed_locations,
            'durations_minutes': durations_minutes,
            'distances_meters': distances_meters,
            'profile': profile,
            'generated_at': datetime.utcnow().isoformat() + 'Z'
        }
