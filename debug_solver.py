#!/usr/bin/env python3
"""
Script de debug para probar la implementación CORREGIDA del solver
Basado en documentación oficial de OR-Tools
"""
from ortools.constraint_solver import routing_enums_pb2
from ortools.constraint_solver import pywrapcp


def test_penalty_calculation():
    """Test del cálculo de penalties y selección de nodos"""
    print("\n=== TEST CÁLCULO DE PENALTIES ===")

    # Data Model con penalties diferenciados
    data = {}
    data['distance_matrix'] = [
        [0, 1, 1],      # Depot -> todos 1
        [1, 0, 1],      # Lugar 1 -> todos 1
        [1, 1, 0],      # Lugar 2 -> todos 1
    ]
    data['num_vehicles'] = 1
    data['depot'] = 0
    # Penalties basados en scores: más alto = más prioritario = penalty más alta
    data['penalties'] = [0, 100, 50]  # [depot, score 90, score 30]
    data['min_visits'] = 1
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

    # Resolver
    solution = routing.SolveWithParameters(search_parameters)

    if solution:
        status = routing.status()
        print(f"Status: {status}")
        if status == 1:
            # Verificar qué nodo fue seleccionado
            index = routing.Start(0)
            route = []
            while not routing.IsEnd(index):
                route.append(manager.IndexToNode(index))
                index = solution.Value(routing.NextVar(index))
            route.append(manager.IndexToNode(index))
            print(f"Ruta encontrada: {route}")

            # Debería visitar el nodo 1 (score más alto)
            visited_node = route[1] if len(route) > 2 else None
            if visited_node == 1:
                print("✅ Seleccionó correctamente el nodo con penalty más alta")
                return True
            else:
                print(f"❌ Seleccionó el nodo incorrecto: {visited_node}")
                return False
        else:
            print(f"❌ Status incorrecto: {status}")
            return False
    else:
        print("❌ No se encontró solución")
        return False


def test_time_windows():
    """Test de manejo de time windows"""
    print("\n=== TEST TIME WINDOWS ===")

    # Data Model con time windows
    data = {}
    data['distance_matrix'] = [
        [0, 1],
        [1, 0]
    ]
    data['time_matrix'] = [
        [0, 10],  # 10 minutos de viaje
        [10, 0]
    ]
    data['num_vehicles'] = 1
    data['depot'] = 0
    data['penalties'] = [0, 100]
    data['min_visits'] = 1
    data['max_visits'] = 2
    data['time_windows'] = [
        (0, 100),   # Depot: 0-100 minutos
        (20, 80)    # Nodo 1: ventana restrictiva
    ]
    data['service_times'] = [0, 30]  # 30 minutos de servicio en nodo 1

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
        # Incluir tiempo de servicio en el nodo destino
        travel_time = data['time_matrix'][from_node][to_node]
        return travel_time + data['service_times'][to_node]

    # Registrar callbacks
    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    time_callback_index = routing.RegisterTransitCallback(time_callback)

    # Agregar disjunciones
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
        print(f"Status: {status}")
        if status == 1:
            # Verificar la ruta y los tiempos
            index = routing.Start(0)
            route = []
            times = []
            while not routing.IsEnd(index):
                time_var = time_dimension.CumulVar(index)
                route.append(manager.IndexToNode(index))
                times.append(f"[{solution.Min(time_var)}, {solution.Max(time_var)}]")
                index = solution.Value(routing.NextVar(index))
            route.append(manager.IndexToNode(index))
            time_var = time_dimension.CumulVar(index)
            times.append(f"[{solution.Min(time_var)}, {solution.Max(time_var)}]")

            print(f"Ruta: {route}")
            print(f"Tiempos: {times}")
            return True
        else:
            print(f"❌ Status incorrecto: {status}")
            return False
    else:
        print("❌ No se encontró solución")
        return False


def test_complete_model():
    """Test del modelo completo con todas las restricciones"""
    print("\n=== TEST MODELO COMPLETO ===")

    # Data Model completo
    data = {}
    data['distance_matrix'] = [
        [0, 1, 2, 3],  # Distancias desde el depot
        [1, 0, 1, 2],  # Distancias desde el nodo 1
        [2, 1, 0, 1],  # Distancias desde el nodo 2
        [3, 2, 1, 0],  # Distancias desde el nodo 3
    ]
    data['time_matrix'] = [
        [0, 10, 20, 30],  # Tiempos en minutos
        [10, 0, 10, 20],
        [20, 10, 0, 10],
        [30, 20, 10, 0],
    ]
    data['num_vehicles'] = 1
    data['depot'] = 0
    data['penalties'] = [0, 100, 50, 25]  # Penalizaciones basadas en score
    data['min_visits'] = 2
    data['max_visits'] = 2
    data['time_windows'] = [
        (0, 480),    # Depot: 0-480 minutos (8 horas)
        (60, 420),   # Nodo 1: 1-7 horas
        (120, 360),  # Nodo 2: 2-6 horas
        (180, 300),  # Nodo 3: 3-5 horas
    ]
    data['service_times'] = [0, 60, 45, 30]  # Tiempos de servicio en minutos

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
        travel_time = data['time_matrix'][from_node][to_node]
        return travel_time + data['service_times'][to_node]

    # Registrar callbacks
    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    time_callback_index = routing.RegisterTransitCallback(time_callback)

    # Agregar disjunciones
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
        480,  # maximum time per vehicle (8 horas)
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
    search_parameters.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH)
    search_parameters.time_limit.FromSeconds(5)

    # Resolver
    solution = routing.SolveWithParameters(search_parameters)

    if solution:
        status = routing.status()
        print(f"Status: {status}")
        if status == 1:
            # Mostrar solución completa
            print("\nSolución encontrada:")

            # Obtener y mostrar ruta
            index = routing.Start(0)
            route = []
            times = []
            total_distance = 0
            while not routing.IsEnd(index):
                node = manager.IndexToNode(index)
                route.append(node)
                time_var = time_dimension.CumulVar(index)
                times.append(f"[{solution.Min(time_var)}, {solution.Max(time_var)}]")
                previous_index = index
                index = solution.Value(routing.NextVar(index))
                total_distance += routing.GetArcCostForVehicle(previous_index, index, 0)
            route.append(manager.IndexToNode(index))
            time_var = time_dimension.CumulVar(index)
            times.append(f"[{solution.Min(time_var)}, {solution.Max(time_var)}]")

            print(f"Ruta: {route}")
            print(f"Horarios: {times}")
            print(f"Distancia total: {total_distance}")

            # Verificar número de visitas
            visits_dimension = routing.GetDimensionOrDie('Visits')
            visits = solution.Value(visits_dimension.CumulVar(routing.End(0)))
            print(f"Total de visitas: {visits}")

            return visits >= data['min_visits']
        else:
            print(f"❌ Status incorrecto: {status}")
            return False
    else:
        print("❌ No se encontró solución")
        return False


def main():
    """Ejecutar todos los tests"""
    results = []

    print("\n🔧 DIAGNÓSTICO DE SOLVER")
    print("=" * 60)

    # Test 1: Cálculo de penalties
    results.append(("Cálculo de Penalties", test_penalty_calculation()))

    # Test 2: Time Windows
    results.append(("Time Windows", test_time_windows()))

    # Test 3: Modelo Completo
    results.append(("Modelo Completo", test_complete_model()))

    # Resumen
    print("\n📊 RESUMEN DE PRUEBAS")
    print("=" * 60)
    for name, result in results:
        dots = "." * (40 - len(name))
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{name}{dots} {status}")
    print("=" * 60)

    # Verificar si todas las pruebas pasaron
    all_passed = all(result for _, result in results)
    if all_passed:
        print("✨ Todas las pruebas pasaron exitosamente")
    else:
        print("❌ Algunas pruebas fallaron")

    return all_passed


if __name__ == '__main__':
    main()
