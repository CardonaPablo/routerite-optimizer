#!/usr/bin/env python3
"""
Script para probar la integración del solver con nuestra infraestructura de clases
usando las lecciones aprendidas de los tests exitosos
"""
import os
import sys
from datetime import datetime, timedelta

# Configurar path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.services.routing.model_builder import RoutingModelBuilder
from app.services.routing.solver_engine import RoutingSolverEngine

def create_test_data():
    """Crear datos de prueba realistas para una matriz 5x5"""

    # Crear 5 ubicaciones (1 depot + 4 lugares)
    locations = [
        {
            "id": 0,
            "name": "Depot",
            "cost": 0,
            "duration_minutes": 0,
            "score": 0,
            "opening_time": "08:00",
            "closing_time": "20:00"
        },
        {
            "id": 1,
            "name": "High Score Place",
            "cost": 30,
            "duration_minutes": 90,
            "score": 95,
            "experience_type": "culture",
            "opening_time": "09:00",
            "closing_time": "18:00"
        },
        {
            "id": 2,
            "name": "Medium Score Place",
            "cost": 20,
            "duration_minutes": 60,
            "score": 75,
            "experience_type": "nature",
            "opening_time": "08:00",
            "closing_time": "19:00"
        },
        {
            "id": 3,
            "name": "Low Score Place",
            "cost": 15,
            "duration_minutes": 45,
            "score": 50,
            "experience_type": "culture",
            "opening_time": "10:00",
            "closing_time": "17:00"
        },
        {
            "id": 4,
            "name": "Very Low Score Place",
            "cost": 10,
            "duration_minutes": 30,
            "score": 25,
            "experience_type": "general",
            "opening_time": "09:00",
            "closing_time": "18:00"
        }
    ]

    # Matriz de distancias 5x5 realista (en metros)
    distance_matrix = [
        [0, 1000, 1500, 800, 2000],    # Desde Depot
        [1000, 0, 500, 1200, 1800],    # Desde High Score
        [1500, 500, 0, 900, 1300],     # Desde Medium Score
        [800, 1200, 900, 0, 1600],     # Desde Low Score
        [2000, 1800, 1300, 1600, 0]    # Desde Very Low Score
    ]

    # Matriz de tiempos 5x5 (en segundos)
    time_matrix = [
        [0, 300, 450, 240, 600],      # Desde Depot
        [300, 0, 150, 360, 540],      # Desde High Score
        [450, 150, 0, 270, 390],      # Desde Medium Score
        [240, 360, 270, 0, 480],      # Desde Low Score
        [600, 540, 390, 480, 0]       # Desde Very Low Score
    ]

    # Preferencias realistas
    preferences = {
        "num_vehicles": 1,
        "depot": 0,
        "budget": 100,
        "start_time": "09:00",
        "end_time": "18:00",
        "time_limit_seconds": 30,
        "debug": True,
        "experience_weights": {
            "culture": 1.0,
            "nature": 0.7,
            "general": 0.3
        },
        "min_visits": 2,
        "max_visits": 3,
        "penalty_multiplier": 1000
    }

    return locations, distance_matrix, time_matrix, preferences

def test_solver_with_5x5():
    """Probar el solver con una matriz 5x5"""
    print("\n=== TEST SOLVER CON MATRIZ 5x5 ===")

    # Obtener datos de prueba
    locations, distance_matrix, time_matrix, preferences = create_test_data()

    try:
        # Construir el modelo
        print("\nConstruyendo modelo...")
        builder = RoutingModelBuilder(locations, distance_matrix, time_matrix, preferences)
        print(f"\nModelo construido con {builder.num_locations} ubicaciones")
        manager, routing, cb_index = builder.build()

        print("\nConfigurando solver...")
        solver = RoutingSolverEngine(manager, routing, locations, preferences)

        print("\nResolviendo problema...")
        solution = solver.configure_and_solve()

        if solution:
            status = routing.status()
            print(f"\nStatus del solver: {status}")

            if status == 1:  # ROUTING_SUCCESS
                print("\n✅ Solución encontrada")

                # Mostrar ruta
                index = routing.Start(0)
                route = []
                total_score = 0
                total_cost = 0
                total_time = 0

                while not routing.IsEnd(index):
                    node = manager.IndexToNode(index)
                    route.append(node)
                    if node != 0:  # No es depot
                        total_score += locations[node]["score"]
                        total_cost += locations[node]["cost"]
                        total_time += locations[node]["duration_minutes"]
                    previous_index = index
                    index = solution.Value(routing.NextVar(index))

                route.append(manager.IndexToNode(index))

                print("\nDetalles de la solución:")
                print(f"Ruta: {route}")
                print(f"Lugares visitados: {len(route) - 2}")  # -2 por depot inicio y fin
                print(f"Score total: {total_score}")
                print(f"Costo total: ${total_cost}")
                print(f"Tiempo total en lugares: {total_time} minutos")

                # Verificar restricciones
                if preferences["min_visits"] <= len(route) - 2 <= preferences["max_visits"]:
                    print("\n✅ Cumple con restricciones de número de visitas")
                else:
                    print("\n❌ No cumple con restricciones de número de visitas")

                if total_cost <= preferences["budget"]:
                    print("✅ Cumple con restricción de presupuesto")
                else:
                    print("❌ Excede el presupuesto")

                return True
            else:
                print(f"\n❌ Status incorrecto: {status}")
                return False
        else:
            print("\n❌ No se encontró solución")
            return False

    except Exception as e:
        print(f"\n❌ Error en el test: {e}")
        return False

def main():
    """Ejecutar prueba de integración"""
    print("\n🔧 PRUEBA DE INTEGRACIÓN DEL SOLVER")
    print("=" * 60)

    result = test_solver_with_5x5()

    print("\n📊 RESULTADO FINAL")
    print("=" * 60)
    status = "✅ PASS" if result else "❌ FAIL"
    print(f"Test de Integración 5x5{('.' * 40)}{status}")
    print("=" * 60)

    return result

if __name__ == '__main__':
    main()
