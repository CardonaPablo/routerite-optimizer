"""
Constantes utilizadas en el sistema de optimización de rutas.
Estos valores son utilizados por el optimizador y los algoritmos de puntuación.
"""

# Pesos para el sistema de puntuación de lugares
SCORING_WEIGHTS = {
    'RATING': 35,
    'CATEGORY_RELEVANCE': 25,
    'PROXIMITY': 20,
    'POPULARITY': 10,
    'PRICE_MATCH': 10
}

# Duración estimada de visita en minutos por categoría
VISIT_DURATIONS = {
    'restaurant': 75,
    'cafe': 60,
    'museum': 105,
    'gallery': 90,
    'park': 60,
    'zoo': 120,
    'aquarium': 120,
    'shopping': 90,
    'market': 75,
    'entertainment': 150,
    'theater': 135,
    'beach': 120,
    'monument': 45,
    'viewpoint': 45,
    'bar': 90,
    'nightclub': 120,
    'default': 75
}

# Estimación de costos en MXN por nivel de precio
COST_ESTIMATES = {
    'restaurant': {1: 150, 2: 300, 3: 550, 4: 1000},
    'cafe': {1: 100, 2: 200, 3: 400, 4: 700},
    'museum': {1: 80, 2: 180, 3: 350, 4: 600},
    'zoo': {1: 100, 2: 200, 3: 400, 4: 700},
    'park': {1: 0, 2: 50, 3: 100, 4: 200},
    'entertainment': {1: 200, 2: 400, 3: 800, 4: 1500},
    'default': {1: 100, 2: 250, 3: 450, 4: 800}
}

# Configuración del solucionador
SOLVER_CONFIG = {
    'max_time_seconds': 60,
    'num_search_workers': 4,
    'log_search_progress': False
}

# Códigos de error del optimizador
ERROR_CODES = {
    'NO_FEASIBLE_SOLUTION': 'NO_FEASIBLE_SOLUTION',
    'INSUFFICIENT_TIME': 'INSUFFICIENT_TIME',
    'INSUFFICIENT_BUDGET': 'INSUFFICIENT_BUDGET',
    'NOT_ENOUGH_PLACES': 'NOT_ENOUGH_PLACES',
    'ALL_PLACES_TOO_FAR': 'ALL_PLACES_TOO_FAR',
    'SOLVER_TIMEOUT': 'SOLVER_TIMEOUT',
    'INVALID_PARAMETERS': 'INVALID_PARAMETERS'
}

# Códigos de estado HTTP
HTTP_STATUS = {
    'OK': 200,
    'BAD_REQUEST': 400,
    'UNAUTHORIZED': 401,
    'NOT_FOUND': 404,
    'UNPROCESSABLE': 422,
    'INTERNAL_ERROR': 500,
    'SERVICE_UNAVAILABLE': 503
}
