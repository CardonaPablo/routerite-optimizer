import math


def calculate_haversine_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """
    Calcular distancia usando fórmula de Haversine.

    Args:
        lat1: Latitud del punto 1
        lng1: Longitud del punto 1
        lat2: Latitud del punto 2
        lng2: Longitud del punto 2

    Returns:
        Distancia en metros
    """
    # Radio de la Tierra en metros
    R = 6371000

    # Convertir grados a radianes
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lng = math.radians(lng2 - lng1)

    # Fórmula de Haversine
    a = (math.sin(delta_lat / 2) ** 2 +
         math.cos(lat1_rad) * math.cos(lat2_rad) *
         math.sin(delta_lng / 2) ** 2)

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    distance = R * c

    return distance


def estimate_duration_from_distance(distance_meters: float, profile: str = 'driving') -> float:
    """
    Estimar duración basada en distancia.

    Args:
        distance_meters: Distancia en metros
        profile: Perfil de transporte ('driving', 'walking', 'cycling')

    Returns:
        Duración en segundos
    """
    # Velocidades promedio en km/h
    speeds = {
        'driving': 50,
        'walking': 5,
        'cycling': 15
    }

    speed_kmh = speeds.get(profile, 50)
    speed_mps = speed_kmh * 1000 / 3600  # Convertir a metros por segundo

    duration_seconds = distance_meters / speed_mps

    return duration_seconds
