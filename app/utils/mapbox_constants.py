"""Constantes para servicios de mapbox."""

# Límites de Mapbox Matrix API
MAPBOX_LIMITS = {
    'driving': {'max_locations': 25, 'rate_limit_per_minute': 60},
    'walking': {'max_locations': 25, 'rate_limit_per_minute': 60},
    'cycling': {'max_locations': 25, 'rate_limit_per_minute': 60},
    'driving-traffic': {'max_locations': 10, 'rate_limit_per_minute': 30}
}

# Perfiles válidos
VALID_MAPBOX_PROFILES = ['driving', 'walking', 'cycling', 'driving-traffic']

# Factor de corrección para distancias euclidianas
DISTANCE_CORRECTION_FACTOR = 1.3  # Para convertir distancia lineal a distancia real
