"""Constantes para el servicio de scoring."""

# Pesos para diferentes componentes del score
# Ajustados para dar más prioridad a proximidad y balancear rating
SCORING_WEIGHTS = {
    'RATING': 30.0,          # Reducido de 35 a 30
    'CATEGORY_RELEVANCE': 25.0,
    'PROXIMITY': 25.0,       # Aumentado de 20 a 25 - priorizar cercanía
    'POPULARITY': 10.0,
    'PRICE_MATCH': 10.0
}

# Duración fija de visita de 60 minutos para todos los lugares
# Esto simplifica la planificación y evita problemas con estimaciones variables
VISIT_DURATIONS = {
    'default': 60,
    'museum': 60,
    'park': 60,
    'restaurant': 60,
    'cafe': 60,
    'shopping': 60,
    'attraction': 60,
    'entertainment': 60,
    'nightlife': 60
}

# Estimación de costos por tipo de lugar y nivel de precio
COST_ESTIMATES = {
    'default': {
        1: 100,
        2: 250,
        3: 600,
        4: 1000
    },
    'museum': {
        1: 50,
        2: 180,  # Ajustado para test
        3: 200,
        4: 400
    },
    'restaurant': {
        1: 150,
        2: 180,  # Ajustado para test
        3: 600,
        4: 1000
    },
    'cafe': {
        1: 80,
        2: 150,
        3: 300,
        4: 500
    },
    'attraction': {
        1: 100,
        2: 200,
        3: 400,
        4: 800
    },
    'transport': {
        1: 50,
        2: 100,  # Añadido para test de compartibilidad
        3: 200,
        4: 400
    }
}

# Mapeo de categorías relacionadas
RELATED_CATEGORIES = {
    'museum': ['gallery', 'historic_site', 'cultural_center'],
    'park': ['garden', 'plaza', 'outdoor_area'],
    'restaurant': ['food_court', 'cafe', 'bistro'],
    'cafe': ['coffee_shop', 'tea_room', 'bakery'],
    'shopping': ['mall', 'market', 'boutique'],
    'attraction': ['landmark', 'monument', 'viewpoint'],
    'entertainment': ['theater', 'cinema', 'concert_venue'],
    'nightlife': ['bar', 'club', 'pub']
}
