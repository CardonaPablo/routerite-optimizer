#!/usr/bin/env python3
"""
Script para probar casos MINIMALISTAS paso a paso
Objetivo: Encontrar exactamente dónde se rompe el solver
"""
from ortools.constraint_solver import routing_enums_pb2
from ortools.constraint_solver import pywrapcp

def test_raw_ortools_minimal():
    """
    Test con OR-Tools puro, sin dimensiones adicionales
    """
    print("\n=== TEST RAW OR-TOOLS MINIMAL ===")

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

    # Parámetros de búsqueda
    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC)

    # Resolver
    solution = routing.SolveWithParameters(search_parameters)

    if solution:
        status = routing.status()
        print(f"Status raw OR-Tools: {status}")
        if status == 1:
            print("✅ OR-Tools RAW funciona correctamente")
            return True
        else:
            print(f"❌ OR-Tools RAW devuelve status incorrecto: {status}")
            return False
    else:
        print("❌ OR-Tools RAW no devuelve solución")
        return False

def test_with_visits_dimension():
    """
    Test agregando dimensión de visitas
    """
    print("\n=== TEST CON DIMENSIÓN DE VISITAS ===")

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
        print(f"Status con dimensión de visitas: {status}")
        if status == 1:
            visits_dimension = routing.GetDimensionOrDie('Visits')
            visits = solution.Value(visits_dimension.CumulVar(end_index))
            print(f"Visitas realizadas: {visits}")
            return visits >= data['min_visits']
        else:
            print(f"❌ Status incorrecto con dimensión de visitas: {status}")
            return False
    else:
        print("❌ No se encontró solución con dimensión de visitas")
        return False

def test_with_time_dimension():
    """
    Test agregando dimensión de tiempo
    """
    print("\n=== TEST CON DIMENSIÓN DE TIEMPO ===")

    # Data Model
    data = {}
    data['distance_matrix'] = [
        [0, 1, 2],
        [1, 0, 3],
        [2, 3, 0]
    ]
    data['time_matrix'] = [
        [0, 10, 20],  # 10 minutos de viaje
        [10, 0, 30],
        [20, 30, 0]
    ]
    data['num_vehicles'] = 1
    data['depot'] = 0
    data['penalties'] = [0, 100, 30]
    data['min_visits'] = 1
    data['max_visits'] = 3
    data['time_windows'] = [
        (0, 100),   # Depot: 0-100 minutos
        (0, 100),
        (0, 100) # Nodo 1: 0-100 minutos
    ]

    # Crear Routing Index Manager
    manager = pywrapcp.RoutingIndexManager(
        len(data['distance_matrix']),
        data['num_vehicles'],
        data['depot']
    )

    # Crear Routing Model
    routing = pywrapcp.RoutingModel(manager)

    # Callbacks
    def distance_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return data['distance_matrix'][from_node][to_node]

    def time_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return data['time_matrix'][from_node][to_node]

    # Registrar callbacks
    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    time_callback_index = routing.RegisterTransitCallback(time_callback)

    # Agregar disjunciones para nodos opcionales
    for node in range(1, len(data['distance_matrix'])):
        penalty = data['penalties'][node]
        routing.AddDisjunction([manager.NodeToIndex(node)], penalty)

    # Agregar dimensión de visitas
    routing.AddConstantDimension(
        1,  # increment by 1 for each location visited
        len(data['distance_matrix']),  # maximum value
        True,  # start cumul to zero
        'Visits')

    visit_dimension = routing.GetDimensionOrDie('Visits')
    visit_dimension.SetCumulVarRange(
        routing.End(0),
        data['min_visits'],
        data['max_visits']
    )

    # Agregar dimensión de tiempo
    routing.AddDimension(
        time_callback_index,
        30,  # allow waiting time
        100,  # maximum time per vehicle
        True,  # start cumul to zero
        'Time')

    time_dimension = routing.GetDimensionOrDie('Time')

    # Agregar time windows
    for location_idx, time_window in enumerate(data['time_windows']):
        index = manager.NodeToIndex(location_idx)
        time_dimension.CumulVar(index).SetRange(time_window[0], time_window[1])

    # Parámetros de búsqueda
    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC)

    # Resolver
    solution = routing.SolveWithParameters(search_parameters)

    if solution:
        status = routing.status()
        print(f"Status con dimensiones completas: {status}")
        if status == 1:
            # Verificar visitas
            visits_dimension = routing.GetDimensionOrDie('Visits')
            visits = solution.Value(visits_dimension.CumulVar(routing.End(0)))
            print(f"Visitas realizadas: {visits}")

            # Verificar tiempo
            time_dimension = routing.GetDimensionOrDie('Time')
            total_time = solution.Value(time_dimension.CumulVar(routing.End(0)))
            print(f"Tiempo total: {total_time} minutos")

            return visits >= data['min_visits']
        else:
            print(f"❌ Status incorrecto con dimensiones completas: {status}")
            return False
    else:
        print("❌ No se encontró solución con dimensiones completas")
        return False

def main():
    """Ejecutar todos los tests paso a paso"""
    results = []

    print("\n🔧 DIAGNÓSTICO STEP-BY-STEP: Encontrar el Punto de Falla")
    print("=" * 60)

    # Test 1: OR-Tools Raw
    results.append(("OR-Tools RAW", test_raw_ortools_minimal()))

    # Test 2: Con dimensión de visitas
    results.append(("Dimensión de Visitas", test_with_visits_dimension()))

    # Test 3: Con dimensión de tiempo
    results.append(("Dimensión de Tiempo", test_with_time_dimension()))

    # Resumen
    print("\n📊 DIAGNÓSTICO STEP-BY-STEP")
    print("=" * 60)
    for name, result in results:
        dots = "." * (40 - len(name))
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{name}{dots} {status}")
    print("=" * 60)

    # Verificar dónde está el problema
    print("\n🔍 CONCLUSIONES:")
    if not results[0][1]:  # OR-Tools RAW falló
        print("- Problema con la configuración básica de OR-Tools")
    elif not results[1][1]:  # Dimensión de visitas falló
        print("- Problema al agregar restricciones de visitas")
    elif not results[2][1]:  # Dimensión de tiempo falló
        print("- Problema al agregar restricciones de tiempo")
    else:
        print("✨ Todos los componentes funcionan correctamente")

    return all(result for _, result in results)

if __name__ == '__main__':
    main()
