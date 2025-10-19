#!/usr/bin/env python3
"""
Tests para el SolutionExtractor - Fase 6.3
Valida la extracción y validación de soluciones del solver
"""
import os
import sys

# Configurar path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.services.routing.solution_extractor import SolutionExtractor


class MockManager:
    """Manager mock para testing sin OR-Tools"""
    def __init__(self, num_nodes):
        self.num_nodes = num_nodes

    def IndexToNode(self, index):
        return index

    def NodeToIndex(self, node):
        return node


class MockRouting:
    """Routing mock para testing sin OR-Tools"""
    def __init__(self, route):
        self.route = route
        self.current_index = 0

    def Start(self, vehicle):
        return 0

    def IsEnd(self, index):
        return index >= len(self.route)

    def NextVar(self, index):
        return MockVar(index + 1 if index + 1 < len(self.route) else index)

    def GetDimensionOrDie(self, name):
        raise Exception("Dimension not found")


class MockVar:
    """Variable mock para simular NextVar"""
    def __init__(self, value):
        self._value = value


class MockSolution:
    """Solution mock para testing"""
    def __init__(self, route):
        self.route = route

    def Value(self, var):
        if isinstance(var, MockVar):
            return var._value
        return 0


def create_test_data():
    """Crear datos de prueba para una ruta conocida"""

    # Ruta conocida: Depot -> Lugar 1 -> Lugar 2 -> Depot
    # Índices: [0, 1, 2, 0]

    locations = [
        {
            "id": 0,
            "name": "Depot",
            "cost": 0,
            "duration_minutes": 0,
            "score": 0,
            "opening_time": "08:00",
            "closing_time": "20:00",
            "latitude": 20.0,
            "longitude": -103.0
        },
        {
            "id": 1,
            "fsq_id": "place_001",
            "name": "Museo de Arte",
            "cost": 50,
            "duration_minutes": 90,
            "score": 85,
            "opening_time": "09:00",
            "closing_time": "18:00",
            "latitude": 20.1,
            "longitude": -103.1
        },
        {
            "id": 2,
            "fsq_id": "place_002",
            "name": "Parque Central",
            "cost": 30,
            "duration_minutes": 60,
            "score": 75,
            "opening_time": "08:00",
            "closing_time": "19:00",
            "latitude": 20.2,
            "longitude": -103.2
        }
    ]

    # Matriz de tiempos (en segundos)
    # Depot -> Museo: 10 min, Museo -> Parque: 15 min, Parque -> Depot: 12 min
    time_matrix = [
        [0, 600, 720],     # Desde Depot
        [600, 0, 900],     # Desde Museo
        [720, 900, 0]      # Desde Parque
    ]

    preferences = {
        "depot": 0,
        "budget": 150,
        "start_time": "09:00",
        "end_time": "18:00",
        "min_visits": 1,
        "max_visits": 3,
        "debug": True
    }

    return locations, time_matrix, preferences


def test_extract_route():
    """Test 1: Extraer secuencia de nodos de la ruta"""
    print("\n" + "="*60)
    print("TEST 1: Extracción de Ruta")
    print("="*60)

    locations, time_matrix, preferences = create_test_data()

    # Crear mocks
    route = [0, 1, 2, 0]
    manager = MockManager(len(locations))
    routing = MockRouting(route)
    solution = MockSolution(route)

    # Crear extractor
    extractor = SolutionExtractor(
        manager, routing, solution,
        locations, time_matrix, preferences
    )

    # Extraer ruta
    extracted_route = extractor._extract_route()

    print(f"\nRuta esperada: {route}")
    print(f"Ruta extraída: {extracted_route}")

    success = extracted_route == route
    print(f"\n{'✅ PASS' if success else '❌ FAIL'}: Ruta extraída correctamente")

    return success


def test_calculate_schedule():
    """Test 2: Calcular horarios de llegada/salida"""
    print("\n" + "="*60)
    print("TEST 2: Cálculo de Horarios")
    print("="*60)

    locations, time_matrix, preferences = create_test_data()

    route = [0, 1, 2, 0]
    manager = MockManager(len(locations))
    routing = MockRouting(route)
    solution = MockSolution(route)

    extractor = SolutionExtractor(
        manager, routing, solution,
        locations, time_matrix, preferences
    )

    # Calcular schedule
    schedule = extractor._calculate_schedule(route)

    print(f"\nSchedule generado con {len(schedule)} paradas:")
    print()
    for stop in schedule:
        print(f"  {stop['index']}. {stop['name']}")
        print(f"     Llegada: {stop['arrival_time']}, Salida: {stop['departure_time']}")
        print(f"     Tiempo en lugar: {stop['time_at_location']} min")
        print(f"     Tiempo de viaje: {stop['travel_time_from_previous']} min")
        print(f"     Score: {stop['score']}, Costo: ${stop['cost']}")
        print()

    # Validaciones
    checks = []

    # Check 1: Número correcto de paradas
    checks.append(("4 paradas en total", len(schedule) == 4))

    # Check 2: Primera parada es depot
    checks.append(("Primera parada es depot", schedule[0]['is_depot']))

    # Check 3: Última parada es depot
    checks.append(("Última parada es depot", schedule[-1]['is_depot']))

    # Check 4: Horarios son strings válidos
    checks.append(("Formato de tiempo válido",
                   all(':' in stop['arrival_time'] for stop in schedule)))

    print("\nValidaciones:")
    all_passed = True
    for desc, result in checks:
        status = "✅" if result else "❌"
        print(f"  {status} {desc}")
        all_passed = all_passed and result

    print(f"\n{'✅ PASS' if all_passed else '❌ FAIL'}: Schedule calculado correctamente")

    return all_passed


def test_calculate_metrics():
    """Test 3: Calcular métricas de la solución"""
    print("\n" + "="*60)
    print("TEST 3: Cálculo de Métricas")
    print("="*60)

    locations, time_matrix, preferences = create_test_data()

    route = [0, 1, 2, 0]
    manager = MockManager(len(locations))
    routing = MockRouting(route)
    solution = MockSolution(route)

    extractor = SolutionExtractor(
        manager, routing, solution,
        locations, time_matrix, preferences
    )

    # Generar schedule y calcular métricas
    schedule = extractor._calculate_schedule(route)
    metrics = extractor._calculate_metrics(schedule)

    print("\nMétricas calculadas:")
    print(f"  Lugares visitados: {metrics['places_visited']}")
    print(f"  Lugares no visitados: {metrics['places_dropped']}")
    print(f"  Score total: {metrics['total_score']}")
    print(f"  Costo total: ${metrics['total_cost']}")
    print(f"  Tiempo de viaje: {metrics['total_travel_time']} min")
    print(f"  Tiempo en lugares: {metrics['total_visit_time']} min")
    print(f"  Tiempo total: {metrics['total_time']} min")
    print(f"  Eficiencia: {metrics['efficiency']} (score/costo)")

    # Validaciones
    checks = []

    # Se visitan 2 lugares (sin contar depot)
    checks.append(("2 lugares visitados", metrics['places_visited'] == 2))

    # Score = 85 + 75 = 160
    checks.append(("Score correcto (160)", metrics['total_score'] == 160))

    # Costo = 50 + 30 = 80
    checks.append(("Costo correcto (80)", metrics['total_cost'] == 80))

    # Tiempo en lugares = 90 + 60 = 150
    checks.append(("Tiempo de visita correcto (150)", metrics['total_visit_time'] == 150))

    # Eficiencia > 0
    checks.append(("Eficiencia calculada", metrics['efficiency'] > 0))

    print("\nValidaciones:")
    all_passed = True
    for desc, result in checks:
        status = "✅" if result else "❌"
        print(f"  {status} {desc}")
        all_passed = all_passed and result

    print(f"\n{'✅ PASS' if all_passed else '❌ FAIL'}: Métricas calculadas correctamente")

    return all_passed


def test_validate_solution():
    """Test 4: Validar restricciones de la solución"""
    print("\n" + "="*60)
    print("TEST 4: Validación de Solución")
    print("="*60)

    locations, time_matrix, preferences = create_test_data()

    route = [0, 1, 2, 0]
    manager = MockManager(len(locations))
    routing = MockRouting(route)
    solution = MockSolution(route)

    extractor = SolutionExtractor(
        manager, routing, solution,
        locations, time_matrix, preferences
    )

    # Generar datos completos
    schedule = extractor._calculate_schedule(route)
    metrics = extractor._calculate_metrics(schedule)
    validation = extractor._validate_solution(schedule, metrics)

    print("\nResultado de validación:")
    print(f"  Estado: {'✅ VÁLIDA' if validation['is_valid'] else '❌ INVÁLIDA'}")
    print(f"\nChecks realizados:")

    for check_name, check_result in validation['checks'].items():
        status = "✅" if check_result['valid'] else "❌"
        print(f"  {status} {check_name}")
        if not check_result['valid']:
            print(f"      Detalles: {check_result}")

    if validation['violations']:
        print(f"\n⚠️ Violaciones encontradas:")
        for v in validation['violations']:
            print(f"  - {v}")

    if validation['warnings']:
        print(f"\n⚠️ Advertencias:")
        for w in validation['warnings']:
            print(f"  - {w}")

    # La solución debe ser válida (presupuesto: 80 <= 150, visitas: 2 entre 1 y 3)
    success = validation['is_valid']

    print(f"\n{'✅ PASS' if success else '❌ FAIL'}: Validación ejecutada correctamente")

    return success


def test_full_extraction():
    """Test 5: Extracción completa de solución"""
    print("\n" + "="*60)
    print("TEST 5: Extracción Completa")
    print("="*60)

    locations, time_matrix, preferences = create_test_data()

    route = [0, 1, 2, 0]
    manager = MockManager(len(locations))
    routing = MockRouting(route)
    solution = MockSolution(route)

    extractor = SolutionExtractor(
        manager, routing, solution,
        locations, time_matrix, preferences
    )

    # Extracción completa
    result = extractor.extract()

    if result:
        print("\n✅ Extracción exitosa")
        print(f"\nStatus: {result['status']}")
        print(f"\nRuta con {len(result['route'])} paradas")
        print(f"\nMétricas clave:")
        print(f"  - Lugares visitados: {result['metrics']['places_visited']}")
        print(f"  - Score total: {result['metrics']['total_score']}")
        print(f"  - Costo total: ${result['metrics']['total_cost']}")
        print(f"  - Tiempo total: {result['metrics']['total_time']} min")
        print(f"\nValidación: {'✅ Válida' if result['validation']['is_valid'] else '❌ Inválida'}")

        # Validar estructura del resultado
        checks = []
        checks.append(("Tiene 'route'", 'route' in result))
        checks.append(("Tiene 'metrics'", 'metrics' in result))
        checks.append(("Tiene 'validation'", 'validation' in result))
        checks.append(("Tiene 'status'", 'status' in result))
        checks.append(("Status es 'success'", result['status'] == 'success'))

        print("\nValidaciones de estructura:")
        all_passed = True
        for desc, result_check in checks:
            status = "✅" if result_check else "❌"
            print(f"  {status} {desc}")
            all_passed = all_passed and result_check

        print(f"\n{'✅ PASS' if all_passed else '❌ FAIL'}: Extracción completa funcionando")
        return all_passed
    else:
        print("\n❌ FAIL: No se pudo extraer la solución")
        return False


def test_invalid_budget():
    """Test 6: Validación con presupuesto excedido"""
    print("\n" + "="*60)
    print("TEST 6: Validación con Presupuesto Excedido")
    print("="*60)

    locations, time_matrix, preferences = create_test_data()

    # Reducir presupuesto para que sea insuficiente
    preferences['budget'] = 50  # Costo real es 80

    route = [0, 1, 2, 0]
    manager = MockManager(len(locations))
    routing = MockRouting(route)
    solution = MockSolution(route)

    extractor = SolutionExtractor(
        manager, routing, solution,
        locations, time_matrix, preferences
    )

    result = extractor.extract()

    if result:
        print(f"\nPresupuesto límite: ${preferences['budget']}")
        print(f"Costo real: ${result['metrics']['total_cost']}")
        print(f"Validación: {'✅ Válida' if result['validation']['is_valid'] else '❌ Inválida'}")

        # Debe ser inválida
        success = not result['validation']['is_valid']

        if result['validation']['violations']:
            print(f"\nViolaciones detectadas:")
            for v in result['validation']['violations']:
                print(f"  - {v}")

        print(f"\n{'✅ PASS' if success else '❌ FAIL'}: Violación de presupuesto detectada correctamente")
        return success
    else:
        print("\n❌ FAIL: No se pudo extraer la solución")
        return False


def main():
    """Ejecutar todos los tests"""
    print("\n" + "="*60)
    print("🧪 TESTS DE SOLUTION EXTRACTOR - FASE 6.3")
    print("="*60)

    tests = [
        ("Extracción de Ruta", test_extract_route),
        ("Cálculo de Horarios", test_calculate_schedule),
        ("Cálculo de Métricas", test_calculate_metrics),
        ("Validación de Solución", test_validate_solution),
        ("Extracción Completa", test_full_extraction),
        ("Validación con Presupuesto Excedido", test_invalid_budget),
    ]

    results = []

    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"\n❌ ERROR en {test_name}: {e}")
            results.append((test_name, False))

    # Resumen final
    print("\n" + "="*60)
    print("📊 RESUMEN DE TESTS")
    print("="*60)

    passed = sum(1 for _, r in results if r)
    total = len(results)

    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {test_name}")

    print("="*60)
    print(f"Total: {passed}/{total} tests pasados")

    if passed == total:
        print("\n🎉 ¡Todos los tests pasaron! SolutionExtractor está completo.")
    else:
        print(f"\n⚠️ {total - passed} test(s) fallaron. Revisar implementación.")

    print("="*60)

    return passed == total


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)

