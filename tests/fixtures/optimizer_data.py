"""
Fixtures de datos para testing del optimizador.

Proporciona conjuntos de datos pre-configurados para diferentes
escenarios de prueba, siguiendo las convenciones del proyecto.
"""

# ============================================================================
# DATOS SIMPLES - 3 Lugares
# ============================================================================

SIMPLE_3_PLACES_LOCATIONS = [
    {
        "id": 0,
        "name": "Hotel Centro",
        "location": {"lat": 20.6737, "lng": -103.3444},
        "latitude": 20.6737,
        "longitude": -103.3444,
        "cost": 0,
        "estimated_cost": 0,
        "score": 0,
        "duration_minutes": 0,
        "opening_time": "00:00",
        "closing_time": "23:59"
    },
    {
        "id": 1,
        "fsq_id": "place_1",
        "name": "Museo Cabañas",
        "location": {"lat": 20.6756, "lng": -103.3419},
        "latitude": 20.6756,
        "longitude": -103.3419,
        "score": 95,
        "cost": 70,
        "estimated_cost": 70,
        "duration_minutes": 120,
        "opening_time": "09:00",
        "closing_time": "18:00",
        "experience_type": "cultura"
    },
    {
        "id": 2,
        "fsq_id": "place_2",
        "name": "Mercado San Juan de Dios",
        "location": {"lat": 20.6767, "lng": -103.3437},
        "latitude": 20.6767,
        "longitude": -103.3437,
        "score": 85,
        "cost": 50,
        "estimated_cost": 50,
        "duration_minutes": 90,
        "opening_time": "08:00",
        "closing_time": "20:00",
        "experience_type": "gastronomia"
    },
    {
        "id": 3,
        "fsq_id": "place_3",
        "name": "Teatro Degollado",
        "location": {"lat": 20.6742, "lng": -103.3428},
        "latitude": 20.6742,
        "longitude": -103.3428,
        "score": 88,
        "cost": 100,
        "estimated_cost": 100,
        "duration_minutes": 60,
        "opening_time": "10:00",
        "closing_time": "19:00",
        "experience_type": "cultura"
    }
]

SIMPLE_3_PLACES_PREFERENCES = {
    "depot": 0,
    "start_time": "08:00",
    "end_time": "20:00",
    "max_visits": 3,
    "min_visits": 2,
    "budget": 500,
    "penalty_multiplier": 10000  # Alto para forzar que visite más lugares
}

SIMPLE_3_PLACES_TIME_MATRIX = [
    [0, 420, 300, 250],
    [420, 0, 540, 450],
    [300, 540, 0, 360],
    [250, 450, 360, 0]
]

# ============================================================================
# DATOS CON RESTRICCIÓN DE PRESUPUESTO
# ============================================================================

def get_budget_constraint_data():
    """Retorna datos para test de restricción de presupuesto."""
    locations = [
        {
            "id": 0,
            "name": "Hotel Centro",
            "location": {"lat": 20.6737, "lng": -103.3444},
            "latitude": 20.6737,
            "longitude": -103.3444,
            "cost": 0,
            "estimated_cost": 0,
            "score": 0,
            "duration_minutes": 0,
            "opening_time": "00:00",
            "closing_time": "23:59"
        }
    ]

    for i in range(1, 6):
        locations.append({
            "id": i,
            "fsq_id": f"place_{i}",
            "name": f"Lugar {i}",
            "location": {"lat": 20.67 + i*0.01, "lng": -103.34 + i*0.01},
            "latitude": 20.67 + i*0.01,
            "longitude": -103.34 + i*0.01,
            "score": 80 + i*2,
            "cost": 50 + i*30,
            "estimated_cost": 50 + i*30,
            "duration_minutes": 60,
            "opening_time": "09:00",
            "closing_time": "18:00",
            "experience_type": "cultura"
        })

    preferences = {
        "depot": 0,
        "start_time": "09:00",
        "end_time": "18:00",
        "max_visits": 5,
        "min_visits": 2,
        "budget": 200
    }

    return locations, preferences


# ============================================================================
# DATOS PARA TEST SIN SOLUCIÓN
# ============================================================================

def get_no_solution_tight_time_data():
    """Retorna datos con time window imposible."""
    locations = [
        {
            "id": 0,
            "name": "Hotel Centro",
            "location": {"lat": 20.6737, "lng": -103.3444},
            "latitude": 20.6737,
            "longitude": -103.3444,
            "cost": 0,
            "estimated_cost": 0,
            "score": 0,
            "duration_minutes": 0,
            "opening_time": "00:00",
            "closing_time": "23:59"
        }
    ]

    for i in range(1, 4):
        locations.append({
            "id": i,
            "fsq_id": f"place_{i}",
            "name": f"Lugar {i}",
            "location": {"lat": 20.67 + i*0.01, "lng": -103.34 + i*0.01},
            "latitude": 20.67 + i*0.01,
            "longitude": -103.34 + i*0.01,
            "score": 80,
            "cost": 50,
            "estimated_cost": 50,
            "duration_minutes": 120,  # 2 horas cada uno
            "opening_time": "10:00",
            "closing_time": "18:00",
            "experience_type": "cultura"
        })

    preferences = {
        "depot": 0,
        "start_time": "09:00",
        "end_time": "11:00",  # Solo 2 horas - imposible
        "max_visits": 3,
        "min_visits": 2,
        "budget": 500
    }

    return locations, preferences


def get_no_solution_low_budget_data():
    """Retorna datos con presupuesto insuficiente."""
    locations = [
        {
            "id": 0,
            "name": "Hotel Centro",
            "location": {"lat": 20.6737, "lng": -103.3444},
            "latitude": 20.6737,
            "longitude": -103.3444,
            "cost": 0,
            "estimated_cost": 0,
            "score": 0,
            "duration_minutes": 0,
            "opening_time": "00:00",
            "closing_time": "23:59"
        }
    ]

    for i in range(1, 4):
        locations.append({
            "id": i,
            "fsq_id": f"place_{i}",
            "name": f"Lugar Caro {i}",
            "location": {"lat": 20.67 + i*0.01, "lng": -103.34 + i*0.01},
            "latitude": 20.67 + i*0.01,
            "longitude": -103.34 + i*0.01,
            "score": 80,
            "cost": 200,
            "estimated_cost": 200,
            "duration_minutes": 60,
            "opening_time": "09:00",
            "closing_time": "18:00",
            "experience_type": "cultura"
        })

    preferences = {
        "depot": 0,
        "start_time": "09:00",
        "end_time": "18:00",
        "max_visits": 3,
        "min_visits": 2,
        "budget": 150  # Insuficiente
    }

    return locations, preferences


# ============================================================================
# UTILIDADES
# ============================================================================

def generate_simple_time_matrix(locations):
    """Genera matriz de tiempos basada en distancia euclidiana."""
    n = len(locations)
    matrix = [[0] * n for _ in range(n)]

    for i in range(n):
        for j in range(n):
            if i == j:
                matrix[i][j] = 0
            else:
                lat1 = locations[i].get("latitude", 0)
                lon1 = locations[i].get("longitude", 0)
                lat2 = locations[j].get("latitude", 0)
                lon2 = locations[j].get("longitude", 0)

                dist = ((lat2 - lat1)**2 + (lon2 - lon1)**2)**0.5
                time_seconds = int(dist * 111 * 1000 / 8.33)
                matrix[i][j] = max(180, time_seconds)

    return matrix
