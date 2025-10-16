"""
Datos de ejemplo para tests y desarrollo del optimizador de rutas.
"""
import copy

# Sample Location
SAMPLE_ORIGIN = {
    "lat": 20.6736,
    "lng": -103.3440
}

# Sample Time Window
SAMPLE_TIME_WINDOW = {
    "start": "09:00",
    "end": "18:00",
    "total_minutes": 540
}

# Sample Budget
SAMPLE_BUDGET = {
    "total": 2500.0,  # Asegurado que es > 0
    "avg_per_activity": 300.0,
    "max_per_activity": 750.0
}

# Sample Candidate Places
SAMPLE_PLACE_1 = {
    "fsq_id": "4c1f85fd63750f47523cbb67",
    "name": "Zoológico Guadalajara",
    "location": {
        "lat": 20.73277,
        "lng": -103.393265
    },
    "category": {
        "id": "4bf58dd8d48988d17b941735",
        "name": "Zoo"
    },
    "rating": 8.8,
    "price_level": 2,
    "distance_from_origin": 8542,
    "score": 87.5,
    "estimated_cost": 300.0,
    "estimated_duration": 120,
    "photos": [
        "https://fastly.4sqi.net/img/general/example1.jpg",
        "https://fastly.4sqi.net/img/general/example2.jpg"
    ],
    "hours": {
        "display": "09:00 - 18:00",
        "is_open": True,
        "opening_time": "09:00",
        "closing_time": "18:00"
    },
    "description": "Zoológico con gran variedad de especies"
}

SAMPLE_PLACE_2 = {
    "fsq_id": "5d5c1c7c21b3d80007748e8a",
    "name": "Catedral de Guadalajara",
    "location": {
        "lat": 20.6782,
        "lng": -103.3458
    },
    "category": {
        "id": "4bf58dd8d48988d13d941735",
        "name": "Landmark"
    },
    "rating": 9.2,
    "price_level": 1,
    "distance_from_origin": 1200,
    "score": 92.0,
    "estimated_cost": 0.0,
    "estimated_duration": 45,
    "photos": [
        "https://fastly.4sqi.net/img/general/catedral1.jpg",
        "https://fastly.4sqi.net/img/general/catedral2.jpg"
    ],
    "hours": {
        "display": "07:00 - 20:00",
        "is_open": True,
        "opening_time": "07:00",
        "closing_time": "20:00"
    },
    "description": "Catedral metropolitana de Guadalajara"
}

SAMPLE_PLACE_3 = {
    "fsq_id": "4bc7086cf964a520d0c429e3",
    "name": "Restaurante La Tequila",
    "location": {
        "lat": 20.6836,
        "lng": -103.3840
    },
    "category": {
        "id": "4bf58dd8d48988d1c4941735",
        "name": "Restaurant"
    },
    "rating": 8.9,
    "price_level": 3,
    "distance_from_origin": 3500,
    "score": 85.0,
    "estimated_cost": 550.0,
    "estimated_duration": 90,
    "photos": [
        "https://fastly.4sqi.net/img/general/restaurant1.jpg"
    ],
    "hours": {
        "display": "13:00 - 23:00",
        "is_open": True,
        "opening_time": "13:00",
        "closing_time": "23:00"
    },
    "description": "Restaurante de comida tradicional mexicana"
}

SAMPLE_PLACE_4 = {
    "fsq_id": "5c9bed1d1b38810025372a8e",
    "name": "Museo Cabañas",
    "location": {
        "lat": 20.6767,
        "lng": -103.3358
    },
    "category": {
        "id": "4bf58dd8d48988d181941735",
        "name": "Museum"
    },
    "rating": 9.5,
    "price_level": 2,
    "distance_from_origin": 750,
    "score": 93.5,
    "estimated_cost": 180.0,
    "estimated_duration": 105,
    "photos": [
        "https://fastly.4sqi.net/img/general/museum1.jpg",
        "https://fastly.4sqi.net/img/general/museum2.jpg"
    ],
    "hours": {
        "display": "10:00 - 18:00",
        "is_open": True,
        "opening_time": "10:00",
        "closing_time": "18:00"
    },
    "description": "Patrimonio de la Humanidad con murales de Orozco"
}

SAMPLE_PLACE_5 = {
    "fsq_id": "57a4c663498e2b6ed35fb380",
    "name": "Mercado San Juan de Dios",
    "location": {
        "lat": 20.6742,
        "lng": -103.3456
    },
    "category": {
        "id": "4bf58dd8d48988d1fa941735",
        "name": "Market"
    },
    "rating": 8.6,
    "price_level": 1,
    "distance_from_origin": 950,
    "score": 82.0,
    "estimated_cost": 150.0,
    "estimated_duration": 75,
    "photos": [
        "https://fastly.4sqi.net/img/general/market1.jpg"
    ],
    "hours": {
        "display": "08:00 - 20:00",
        "is_open": True,
        "opening_time": "08:00",
        "closing_time": "20:00"
    },
    "description": "Mercado tradicional con artesanías y comida"
}

# Lista de lugares de ejemplo para facilitar su uso
SAMPLE_PLACES = [SAMPLE_PLACE_1, SAMPLE_PLACE_2, SAMPLE_PLACE_3, SAMPLE_PLACE_4, SAMPLE_PLACE_5]

SAMPLE_PAYLOAD = {
        "itinerary": {
            "id": 123,
            "date": "2025-11-15",
            "origin": SAMPLE_ORIGIN,
            "time_window": SAMPLE_TIME_WINDOW,
            "budget": SAMPLE_BUDGET,
            "constraints": {
                "activities": {
                    "min": 3,
                    "max": 7,
                    "target": 5
                },
                "travel": {
                    "max_travel_time_between": 30,
                    "total_travel_time_budget": 135
                }
            },
            "preferences": {
                "experience_type_ids": ["4bf58dd8d48988d17b941735", "4bf58dd8d48988d181941735"],
                "prioritize_quality": True,
                "balance_categories": True
            }
        },
        "candidate_places": SAMPLE_PLACES,
        "metadata": {
            "request_id": "550e8400-e29b-41d4-a716-446655440000",
            "destination": "Guadalajara",
            "travelers_count": 2,
            "timestamp": "2025-10-15T14:30:00Z"
        }
    }

# Sample Optimized Activity
SAMPLE_ACTIVITY = {
    "sequence": 1,
    "place": {
        "fsq_id": "4c1f85fd63750f47523cbb67",
        "name": "Zoológico Guadalajara",
        "location": {
            "lat": 20.73277,
            "lng": -103.393265
        },
        "category": {
            "id": "4bf58dd8d48988d17b941735",
            "name": "Zoo"
        },
        "rating": 8.8,
        "price_level": 2,
        "photos": [
            "https://fastly.4sqi.net/img/general/example1.jpg",
            "https://fastly.4sqi.net/img/general/example2.jpg"
        ],
        "description": "Zoológico con gran variedad de especies",
        "hours": {
            "display": "09:00 - 18:00",
            "is_open": True,
            "opening_time": "09:00",
            "closing_time": "18:00"
        }
    },
    "timing": {
        "arrival_time": "09:15",
        "departure_time": "11:15",
        "visit_duration_minutes": 120,
        "travel_time_from_previous": 15,
        "travel_distance_from_previous": 8542
    },
    "cost": {
        "estimated": 300.0,
        "currency": "MXN"
    },
    "score": 87.5,
    "notes": [
        "Lugar altamente recomendado",
        "Horario: 09:00 - 18:00"
    ]
}


# Sample Complete Payload
def get_sample_payload():
    """Retorna payload completo de ejemplo"""
    return copy.deepcopy(SAMPLE_PAYLOAD)

# Sample Success Response
def get_sample_success_response():
    """Retorna respuesta de éxito completa"""
    # Definir actividades optimizadas
    activities = [
        {
            "sequence": 1,
            "place": SAMPLE_PLACE_4,  # Museo Cabañas
            "timing": {
                "arrival_time": "09:15",
                "departure_time": "11:00",
                "visit_duration_minutes": 105,
                "travel_time_from_previous": 15,
                "travel_distance_from_previous": 750
            },
            "cost": {
                "estimated": 180.0,
                "currency": "MXN"
            },
            "score": 93.5,
            "notes": ["Patrimonio de la Humanidad"]
        },
        {
            "sequence": 2,
            "place": SAMPLE_PLACE_2,  # Catedral
            "timing": {
                "arrival_time": "11:15",
                "departure_time": "12:00",
                "visit_duration_minutes": 45,
                "travel_time_from_previous": 15,
                "travel_distance_from_previous": 650
            },
            "cost": {
                "estimated": 0.0,
                "currency": "MXN"
            },
            "score": 92.0,
            "notes": []
        },
        {
            "sequence": 3,
            "place": SAMPLE_PLACE_5,  # Mercado
            "timing": {
                "arrival_time": "12:15",
                "departure_time": "13:30",
                "visit_duration_minutes": 75,
                "travel_time_from_previous": 15,
                "travel_distance_from_previous": 300
            },
            "cost": {
                "estimated": 150.0,
                "currency": "MXN"
            },
            "score": 82.0,
            "notes": ["Ideal para souvenirs"]
        },
        {
            "sequence": 4,
            "place": SAMPLE_PLACE_3,  # Restaurante
            "timing": {
                "arrival_time": "14:00",
                "departure_time": "15:30",
                "visit_duration_minutes": 90,
                "travel_time_from_previous": 30,
                "travel_distance_from_previous": 3200
            },
            "cost": {
                "estimated": 550.0,
                "currency": "MXN"
            },
            "score": 85.0,
            "notes": ["Reservación recomendada"]
        },
        {
            "sequence": 5,
            "place": SAMPLE_PLACE_1,  # Zoo
            "timing": {
                "arrival_time": "16:00",
                "departure_time": "18:00",
                "visit_duration_minutes": 120,
                "travel_time_from_previous": 30,
                "travel_distance_from_previous": 5000
            },
            "cost": {
                "estimated": 300.0,
                "currency": "MXN"
            },
            "score": 87.5,
            "notes": ["Cierra a las 18:00"]
        }
    ]
    sample_success_response = {
        "success": True,
        "request_id": "550e8400-e29b-41d4-a716-446655440000",
        "itinerary_id": 123,
        "optimized_activities": activities,
        "summary": {
            "activities_count": 5,
            "time_stats": {
                "first_arrival": "09:15",
                "last_departure": "18:00",
                "total_duration_minutes": 525,  # 8h 45m
                "total_visit_time_minutes": 435,  # 7h 15m
                "total_travel_time_minutes": 90,  # 1h 30m
                "time_utilization": 0.97  # 525/540
            },
            "budget_stats": {
                "total_estimated_cost": 1180.0,
                "budget_available": 1500.0,
                "budget_remaining": 320.0,
                "budget_utilization": 0.79,
                "currency": "MXN"
            },
            "quality_stats": {
                "average_score": 88.0,
                "average_rating": 8.96,
                "categories_distribution": {
                    "Museum": 1,
                    "Landmark": 1,
                    "Market": 1,
                    "Restaurant": 1,
                    "Zoo": 1
                }
            }
        },
        "optimization_info": {
            "solution_status": "OPTIMAL",
            "objective_value": 1234.56,
            "solve_time_seconds": 0.85,
            "candidates_provided": 5,
            "candidates_selected": 5,
            "selection_ratio": 1.0,
            "algorithm": "CP-SAT"
        },
        "metadata": {
            "generated_at": "2025-10-15T14:35:42.123Z",
            "processor": "flask-optimizer-v1.0",
            "optimization_model": "TSP-with-time-windows"
        }
    }
    return copy.deepcopy(sample_success_response)

# Sample Error Response
def get_sample_error_response():
    """Retorna respuesta de error completa"""
    sample_error_response = {
        "success": False,
        "request_id": "550e8400-e29b-41d4-a716-446655440000",
        "itinerary_id": 123,
        "error": {
            "code": "INSUFFICIENT_TIME",
            "message": "No es posible crear un itinerario con el tiempo disponible",
            "diagnosis": {
                "primary_issue": "INSUFFICIENT_TIME",
                "details": "La ventana de tiempo disponible (540 minutos) es insuficiente para visitar al menos 3 lugares con sus tiempos mínimos de visita y traslado.",
                "constraints_violated": [
                    "min_activities",
                    "visit_duration"
                ]
            },
            "suggestions": [
                {
                    "action": "extend_time_window",
                    "description": "Ampliar la ventana de tiempo disponible",
                    "example": "Considerar un horario de 08:00 a 18:00 (10 horas)",
                    "impact": "Permitiría incluir más actividades o duraciones más extensas",
                    "reason": "La ventana actual es demasiado corta para las actividades solicitadas"
                },
                {
                    "action": "reduce_min_activities",
                    "description": "Reducir el número mínimo de actividades",
                    "example": "Cambiar de 3 a 2 actividades mínimas",
                    "impact": "Permitiría crear un itinerario menos denso pero factible",
                    "reason": "Con las restricciones actuales, no hay suficiente tiempo"
                }
            ],
            "alternative_options": {
                "relaxed_solution_available": True,
                "retry_recommended": False,
                "fallback_mode": "manual_selection"
            }
        },
        "solver_stats": {
            "solution_status": "INFEASIBLE",
            "solve_time_seconds": 0.35,
            "candidates_evaluated": 5,
            "feasibility_checks_performed": 24
        },
        "metadata": {
            "generated_at": "2025-10-15T14:32:18.456Z",
            "processor": "flask-optimizer-v1.0",
            "optimization_model": "TSP-with-time-windows"
        }
    }
    return copy.deepcopy(sample_error_response)
