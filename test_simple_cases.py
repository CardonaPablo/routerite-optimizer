#!/usr/bin/env python3
"""
Script para probar casos EXTREMADAMENTE SIMPLES
Objetivo: Verificar que la implementación funciona con problemas que definitivamente se pueden resolver
"""
from ortools.constraint_solver import routing_enums_pb2
from ortools.constraint_solver import pywrapcp

def test_trivial_case():
    """
    Caso TRIVIAL: Solo depot (no otros lugares)
    Esto SIEMPRE debe resolverse
    """
    print("\n=== TEST CASO TRIVIAL: Solo Depot ===")

    # Data Model
    data = {}
    data['distance_matrix'] = [[0]]  # Solo depot
    data['num_vehicles'] = 1
    data['depot'] = 0
    data['penalties'] = [0]  # No penalties para el depot
    data['min_visits'] = 0
    data['max_visits'] = 0

    # Crear Routing Index Manager
    manager = pywrapcp.RoutingIndexManager(
        len(data['distance_matrix']),
        data['num_vehicles'],
        data['depot']
    )

    # Crear Routing Model
    routing = pywrapcp.RoutingModel(manager)

    # Callback de distancia
    def distance_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return data['distance_matrix'][from_node][to_node]

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    # Parámetros de búsqueda
    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC)

    # Resolver
    solution = routing.SolveWithParameters(search_parameters)

    if solution:
        status = routing.status()
        print(f"✅ Caso trivial resuelto - Status: {status}")
        return True
    else:
        print(f"❌ Caso trivial falló - Status: {routing.status()}")
        return False

def test_depot_plus_one():
    """
    Caso SIMPLE: Depot + 1 lugar con penalización baja
    """
    print("\n=== TEST CASO SIMPLE: Depot + 1 Lugar ===")

    # Data Model
    data = {}
    data['distance_matrix'] = [
        [0, 1, 2],
        [1, 0, 3],
        [2, 3, 0]
    ]
    data['num_vehicles'] = 1
    data['depot'] = 0
    data['penalties'] = [0, 0, 100]  # Alta penalización para forzar visita
    data['min_visits'] = 1  # Forzar una visita
    data['max_visits'] = 3

    # Crear Routing Index Manager
    manager = pywrapcp.RoutingIndexManager(
        len(data['distance_matrix']),
        data['num_vehicles'],
        data['depot']
    )

    # Crear Routing Model
    routing = pywrapcp.RoutingModel(manager)

    # Callback de distancia
    def distance_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return data['distance_matrix'][from_node][to_node]

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    # Agregar disjunciones para nodos opcionales
    for node in range(1, len(data['distance_matrix'])):
        penalty = data['penalties'][node]
        routing.AddDisjunction([manager.NodeToIndex(node)], penalty)

    # Agregar dimensión de visitas
    dimension_name = 'Visits'
    routing.AddConstantDimension(
        1,  # increment by 1 for each location visited
        len(data['distance_matrix']),  # maximum value
        True,  # start cumul to zero
        dimension_name)

    visit_dimension = routing.GetDimensionOrDie(dimension_name)
    end_index = routing.End(0)
    visit_dimension.SetCumulVarRange(
        end_index,
        data['min_visits'],
        data['max_visits']
    )

    # Parámetros de búsqueda
    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC)

    # Resolver
    solution = routing.SolveWithParameters(search_parameters)

    if solution:
        status = routing.status()
        print(f"✅ Caso simple resuelto - Status: {status}")

        # Verificar que se realizó la visita requerida
        visits_dimension = routing.GetDimensionOrDie('Visits')
        visits = solution.Value(visits_dimension.CumulVar(end_index))
        print(f"Visitas realizadas: {visits}")
        return visits >= data['min_visits']
    else:
        print(f"❌ Caso simple falló - Status: {routing.status()}")
        return False

def test_multiple_optional_nodes():
    """
    Caso COMPLETO: Depot + múltiples lugares con diferentes penalizaciones
    """
    print("\n=== TEST CASO COMPLETO: Depot + Múltiples Lugares ===")

    # Data Model
    data = {}
    data['distance_matrix'] = [
        [0, 1, 2, 3],  # Distancias desde el depot
        [1, 0, 1, 2],  # Distancias desde el nodo 1
        [2, 1, 0, 1],  # Distancias desde el nodo 2
        [3, 2, 1, 0],  # Distancias desde el nodo 3
    ]
    data['num_vehicles'] = 1
    data['depot'] = 0
    data['penalties'] = [0, 1, 50, 100]  # Penalizaciones diferenciadas
    data['min_visits'] = 2
    data['max_visits'] = 2

    # Crear Routing Index Manager
    manager = pywrapcp.RoutingIndexManager(
        len(data['distance_matrix']),
        data['num_vehicles'],
        data['depot']
    )

    # Crear Routing Model
    routing = pywrapcp.RoutingModel(manager)

    # Callback de distancia
    def distance_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return data['distance_matrix'][from_node][to_node]

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    # Agregar disjunciones para nodos opcionales
    for node in range(1, len(data['distance_matrix'])):
        penalty = data['penalties'][node]
        routing.AddDisjunction([manager.NodeToIndex(node)], penalty)

    # Agregar dimensión de visitas
    dimension_name = 'Visits'
    routing.AddConstantDimension(
        1,  # increment by 1 for each location visited
        len(data['distance_matrix']),  # maximum value
        True,  # start cumul to zero
        dimension_name)

    visit_dimension = routing.GetDimensionOrDie(dimension_name)
    end_index = routing.End(0)
    visit_dimension.SetCumulVarRange(
        end_index,
        data['min_visits'],
        data['max_visits']
    )

    # Parámetros de búsqueda
    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC)
    search_parameters.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH)
    search_parameters.time_limit.FromSeconds(2)

    # Resolver
    solution = routing.SolveWithParameters(search_parameters)

    if solution:
        status = routing.status()
        print(f"✅ Caso completo resuelto - Status: {status}")

        # Verificar visitas y mostrar ruta
        visits_dimension = routing.GetDimensionOrDie('Visits')
        visits = solution.Value(visits_dimension.CumulVar(end_index))
        print(f"Visitas realizadas: {visits}")

        # Mostrar ruta
        index = routing.Start(0)
        route = []
        while not routing.IsEnd(index):
            route.append(manager.IndexToNode(index))
            index = solution.Value(routing.NextVar(index))
        route.append(manager.IndexToNode(index))
        print(f"Ruta: {route}")

        return visits >= data['min_visits']
    else:
        print(f"❌ Caso completo falló - Status: {routing.status()}")
        return False

def main():
    """Ejecutar todos los casos de prueba"""
    results = []

    print("\n🔍 PRUEBAS DE CASOS SIMPLES")
    print("=" * 50)

    # Test 1: Caso Trivial
    results.append(("Caso Trivial", test_trivial_case()))

    # Test 2: Depot + 1 Lugar
    results.append(("Depot + 1 Lugar", test_depot_plus_one()))

    # Test 3: Múltiples Lugares
    results.append(("Múltiples Lugares", test_multiple_optional_nodes()))

    # Resumen
    print("\n📊 RESUMEN DE PRUEBAS")
    print("=" * 50)
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{name:.<30} {status}")
    print("=" * 50)

    # Verificar si todas las pruebas pasaron
    all_passed = all(result for _, result in results)
    if all_passed:
        print("✨ Todas las pruebas pasaron exitosamente")
    else:
        print("❌ Algunas pruebas fallaron")

    return all_passed

if __name__ == '__main__':
    main()
