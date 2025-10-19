# Compatibility Layer - Testing

"""
Script para probar la capa de compatibilidad con el formato externo
"""

import json
from pprint import pprint

# Payload de ejemplo en formato externo (TypeScript)
external_payload = {
    "itinerary": {
        "id": 123,
        "date": "2025-10-16",
        "origin": {
            "lat": 20.6737,
            "lng": -103.3444
        },
        "time_window": {
            "start": "08:00",
            "end": "20:00",
            "total_minutes": 720
        },
        "budget": {
            "total": 500,
            "avg_per_activity": 100,
            "max_per_activity": 200
        },
        "constraints": {
            "activities": {
                "min": 3,
                "max": 5,
                "target": 5
            },
            "travel": {
                "max_travel_time_between": 30,
                "total_travel_time_budget": 120
            }
        },
        "preferences": {
            "experience_type_ids": ["cultura", "gastronomia"],
            "prioritize_quality": True,
            "balance_categories": True
        }
    },
    "candidate_places": [
        {
            "fsq_id": "place_1",
            "name": "Museo Cabañas",
            "location": {"lat": 20.6756, "lng": -103.3419},
            "category": {"id": "cultura", "name": "Cultural"},
            "rating": 8.5,
            "price_level": 2,
            "distance_from_origin": 500,
            "score": 95,
            "estimated_cost": 70,
            "estimated_duration": 120,
            "photos": ["https://example.com/photo1.jpg"],
            "hours": {
                "display": "09:00 - 18:00",
                "is_open": True,
                "opening_time": "09:00",
                "closing_time": "18:00"
            },
            "description": "Museo histórico con obras de José Clemente Orozco"
        },
        {
            "fsq_id": "place_2",
            "name": "Teatro Degollado",
            "location": {"lat": 20.6764, "lng": -103.3456},
            "category": {"id": "cultura", "name": "Cultural"},
            "rating": 8.2,
            "price_level": 3,
            "distance_from_origin": 650,
            "score": 88,
            "estimated_cost": 0,
            "estimated_duration": 90,
            "photos": ["https://example.com/photo2.jpg"],
            "hours": {
                "display": "10:00 - 20:00",
                "is_open": True,
                "opening_time": "10:00",
                "closing_time": "20:00"
            },
            "description": "Histórico teatro neoclásico"
        },
        {
            "fsq_id": "place_3",
            "name": "Mercado Libertad",
            "location": {"lat": 20.6767, "lng": -103.3437},
            "category": {"id": "gastronomia", "name": "Gastronomía"},
            "rating": 7.9,
            "price_level": 1,
            "distance_from_origin": 700,
            "score": 85,
            "estimated_cost": 150,
            "estimated_duration": 90,
            "photos": ["https://example.com/photo3.jpg"],
            "hours": {
                "display": "07:00 - 21:00",
                "is_open": True,
                "opening_time": "07:00",
                "closing_time": "21:00"
            },
            "description": "Mercado tradicional con gran variedad de productos"
        }
    ],
    "metadata": {
        "request_id": "req_test_12345",
        "destination": "Guadalajara",
        "travelers_count": 2,
        "timestamp": "2025-10-16T10:00:00Z"
    }
}

# Respuesta de ejemplo para prueba
example_response = {
    "success": True,
    "request_id": "req_test_12345",
    "itinerary_id": 123,
    "optimized_activities": [
        {
            "sequence": 1,
            "place": {
                "fsq_id": "place_1",
                "name": "Museo Cabañas",
                "location": {"lat": 20.6756, "lng": -103.3419},
                "category": {"id": "cultura", "name": "Cultural"},
                "rating": 8.5,
                "price_level": 2,
                "photos": ["https://example.com/photo1.jpg"],
                "description": "Museo histórico con obras de José Clemente Orozco"
            },
            "timing": {
                "arrival_time": "09:30",
                "departure_time": "11:30",
                "visit_duration_minutes": 120,
                "travel_time_from_previous": 15,
                "travel_distance_from_previous": 500
            },
            "cost": {
                "estimated": 70,
                "currency": "MXN"
            },
            "score": 95,
            "notes": ["Recomendado visitar primero para aprovechar la luz natural"]
        },
        {
            "sequence": 2,
            "place": {
                "fsq_id": "place_3",
                "name": "Mercado Libertad",
                "location": {"lat": 20.6767, "lng": -103.3437},
                "category": {"id": "gastronomia", "name": "Gastronomía"},
                "rating": 7.9,
                "price_level": 1,
                "photos": ["https://example.com/photo3.jpg"],
                "description": "Mercado tradicional con gran variedad de productos"
            },
            "timing": {
                "arrival_time": "11:45",
                "departure_time": "13:15",
                "visit_duration_minutes": 90,
                "travel_time_from_previous": 10,
                "travel_distance_from_previous": 350
            },
            "cost": {
                "estimated": 150,
                "currency": "MXN"
            },
            "score": 85,
            "notes": ["Ideal para almuerzo", "Regatear precios"]
        }
    ],
    "summary": {
        "activities_count": 2,
        "time_stats": {
            "first_arrival": "09:30",
            "last_departure": "13:15",
            "total_duration_minutes": 225,
            "total_visit_time_minutes": 210,
            "total_travel_time_minutes": 25,
            "time_utilization": 0.31
        },
        "budget_stats": {
            "total_estimated_cost": 220,
            "budget_available": 500,
            "budget_remaining": 280,
            "budget_utilization": 0.44,
            "currency": "MXN"
        },
        "quality_stats": {
            "average_score": 90,
            "average_rating": 8.2,
            "categories_distribution": {
                "cultura": 1,
                "gastronomia": 1
            }
        }
    },
    "optimization_info": {
        "solution_status": "OPTIMAL",
        "objective_value": 1872.5,
        "solve_time_seconds": 0.42,
        "candidates_provided": 3,
        "candidates_selected": 2,
        "selection_ratio": 0.67,
        "algorithm": "CP-SAT"
    },
    "metadata": {
        "generated_at": "2025-10-16T10:05:32Z",
        "processor": "flask-optimizer-v1.0",
        "optimization_model": "TSP-with-time-windows"
    }
}

# Test de transformación
if __name__ == '__main__':
    from app.schemas.compatibility_schemas import transform_external_to_internal, transform_internal_to_external_response
    from app.models.payload import OptimizationPayload
    from app.models.response import OptimizationResponse
    from pydantic import ValidationError
    import json

    print("=" * 70)
    print("TESTING COMPATIBILITY LAYER")
    print("=" * 70)

    print("\n1. Transformando payload externo a interno...")
    try:
        # Transformar el formato externo al interno
        internal_payload = transform_external_to_internal(external_payload)
        print("✅ Transformación exitosa")

        # Validar con Pydantic
        print("\n2. Validando estructura con modelo OptimizationPayload...")
        try:
            validated_payload = OptimizationPayload(**internal_payload)
            print("✅ Validación exitosa")
            print(f"\n- Itinerary ID: {validated_payload.itinerary.id}")
            print(f"- Fecha: {validated_payload.itinerary.date}")
            print(f"- Candidates: {len(validated_payload.candidate_places)} lugares")
            print(f"- Request ID: {validated_payload.get_request_id()}")
        except ValidationError as e:
            print(f"❌ Error de validación: {e}")

    except Exception as e:
        print(f"❌ Error en transformación: {e}")
        import traceback
        traceback.print_exc()

    print("\n3. Probando respuesta de optimización...")
    try:
        # Validar respuesta
        print("Validando estructura de la respuesta con modelo OptimizationResponse...")
        try:
            # Convertir a modelo de respuesta para validación
            # En un caso real, esto vendría del optimizador
            validated_response = OptimizationResponse(**example_response)

            # Convertir de vuelta al formato de respuesta externa
            external_response = transform_internal_to_external_response(validated_response.model_dump())
            print("✅ Validación y transformación de respuesta exitosa")

            # Mostrar algunos datos para verificar
            print(f"\n- Request ID: {external_response['request_id']}")
            print(f"- Itinerary ID: {external_response['itinerary_id']}")
            print(f"- Actividades: {len(external_response['optimized_activities'])}")
            print(f"- Score promedio: {external_response['summary']['quality_stats']['average_score']}")

        except ValidationError as e:
            print(f"❌ Error de validación de respuesta: {e}")
    except Exception as e:
        print(f"❌ Error en prueba de respuesta: {e}")
        import traceback
        traceback.print_exc()

    print("\n" + "=" * 70)
    print("\n💡 Para probar con curl:")
    print("\ncurl -X POST http://localhost:8000/api/v1/optimize \\")
    print("  -H 'Content-Type: application/json' \\")
    print("  -H 'X-API-Key: your-key-here' \\")
    print("  -d @test_external_payload.json")

    # Guardar payload y respuesta de prueba
    with open('test_external_payload.json', 'w') as f:
        json.dump(external_payload, f, indent=2)

    with open('test_external_response.json', 'w') as f:
        json.dump(example_response, f, indent=2)

    print("\n✅ Payload de prueba guardado en: test_external_payload.json")
    print("✅ Respuesta de prueba guardada en: test_external_response.json")
    print("=" * 70)
