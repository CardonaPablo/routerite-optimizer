#!/usr/bin/env python3
"""
Test minimalista de OR-Tools para probar la selección de nodos
"""
from ortools.constraint_solver import routing_enums_pb2
from ortools.constraint_solver import pywrapcp

def create_data_model():
    """Stores the data for the problem."""
    data = {}
    # Creamos una matriz más grande para simular múltiples ubicaciones
    data['distance_matrix'] = [
        [0, 1, 2, 3],  # Distancias desde el depot
        [1, 0, 1, 2],  # Distancias desde el nodo 1
        [2, 1, 0, 1],  # Distancias desde el nodo 2
        [3, 2, 1, 0],  # Distancias desde el nodo 3
    ]
    data['num_vehicles'] = 1
    data['depot'] = 0
    # Penalizaciones mucho más altas que las distancias para forzar visitas
    data['penalties'] = [0, 1, 50, 100]
    data['min_visits'] = 2  # Mínimo de nodos a visitar
    data['max_visits'] = 3  # Máximo de nodos a visitar (igual al mínimo para este test)
    return data

def print_solution(data, manager, routing, solution):
    """Prints solution on console."""
    print(f"Objective: {solution.ObjectiveValue()}")

    dropped_nodes = []
    for node in range(manager.GetNumberOfNodes()):
        if routing.IsStart(node) or routing.IsEnd(node):
            continue
        if solution.Value(routing.NextVar(node)) == node:
            dropped_nodes.append(manager.IndexToNode(node))

    print(f"Nodos no visitados: {dropped_nodes}")

    for vehicle_id in range(data['num_vehicles']):
        index = routing.Start(vehicle_id)
        plan_output = f"Route for vehicle {vehicle_id}:\n"
        route_distance = 0
        node_sequence = []
        visit_count = 0

        while not routing.IsEnd(index):
            node_sequence.append(manager.IndexToNode(index))
            if not routing.IsStart(index):
                visit_count += 1
            previous_index = index
            index = solution.Value(routing.NextVar(index))
            route_distance += routing.GetArcCostForVehicle(
                previous_index, index, vehicle_id)

        node_sequence.append(manager.IndexToNode(index))
        plan_output += f" {' -> '.join(map(str, node_sequence))}\n"
        plan_output += f"Distance of the route: {route_distance}m\n"
        plan_output += f"Nodos visitados: {visit_count}\n"
        print(plan_output)

def main():
    """Solve the VRP problem."""
    # Instantiate the data problem.
    data = create_data_model()

    print(f"\nConfigurando problema con:")
    print(f"- Ubicaciones totales: {len(data['distance_matrix'])}")
    print(f"- Mínimo de visitas: {data['min_visits']}")
    print(f"- Máximo de visitas: {data['max_visits']}")
    print(f"- Vehículos: {data['num_vehicles']}")
    print(f"- Depot: {data['depot']}")
    print(f"- Penalizaciones: {data['penalties']}")

    # Create the routing index manager.
    manager = pywrapcp.RoutingIndexManager(
        len(data['distance_matrix']),
        data['num_vehicles'],
        data['depot']
    )

    # Create Routing Model.
    routing = pywrapcp.RoutingModel(manager)

    # Create and register a transit callback.
    def distance_callback(from_index, to_index):
        """Returns the distance between the two nodes."""
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return data['distance_matrix'][from_node][to_node]

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)

    # Define cost of each arc.
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    # Allow to drop nodes - add disjunctions.
    nodes_to_visit = []
    for node in range(1, len(data['distance_matrix'])):  # Skip depot
        penalty = data['penalties'][node]
        nodes_to_visit.append(manager.NodeToIndex(node))
        routing.AddDisjunction([manager.NodeToIndex(node)], penalty)

    # Add visit counter dimension
    dimension_name = 'Visits'
    routing.AddConstantDimension(
        1,  # increment by 1 for each location visited
        len(data['distance_matrix']),  # maximum value
        True,  # start cumul to zero
        dimension_name)

    visit_dimension = routing.GetDimensionOrDie(dimension_name)

    # Add constraint for minimum number of visits
    end_index = routing.End(0)
    visit_dimension.SetCumulVarRange(
        end_index,
        data['min_visits'],  # minimum number of visits
        data['max_visits']   # maximum number of visits
    )

    # Setting first solution heuristic.
    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    search_parameters.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    search_parameters.time_limit.FromSeconds(2)
    search_parameters.log_search = True

    # Solve the problem.
    print("\n=== RESOLVIENDO PROBLEMA CON NODOS OPCIONALES ===")
    solution = routing.SolveWithParameters(search_parameters)

    # Print solution on console.
    if solution:
        status = routing.status()
        print(f"\nStatus: {status}")
        if status == 1:  # ROUTING_SUCCESS
            print("\n✅ Solución encontrada")
            print_solution(data, manager, routing, solution)

            # Verificar que cumple con el mínimo de visitas
            visits_dimension = routing.GetDimensionOrDie('Visits')
            end_index = routing.End(0)
            visits = solution.Value(visits_dimension.CumulVar(end_index))
            print(f"\nTotal de visitas realizadas: {visits}")
            if visits < data['min_visits']:
                print("❌ ERROR: No se cumplió con el mínimo de visitas requeridas")
            return True
        else:
            print(f"\n❌ Status incorrecto: {status}")
            print("Valores de status en OR-Tools:")
            print("1: ROUTING_SUCCESS - Solución óptima encontrada")
            print("2: ROUTING_FAIL - No se pudo encontrar solución")
            print("3: ROUTING_FAIL_TIMEOUT - Tiempo límite excedido")
            print("4: ROUTING_INVALID - Problema mal formado")
            print("7: ROUTING_INFEASIBLE - Problema sin solución válida")

            print("\nInformación del modelo:")
            print(f"Número total de nodos: {routing.nodes()}")
            print(f"Número de vehículos: {routing.vehicles()}")
            print("\nÍndices y nodos:")
            for node in range(len(data['distance_matrix'])):
                index = manager.NodeToIndex(node)
                print(f"Nodo {node} -> Índice {index}")
                if node > 0:  # Skip depot
                    print(f"  Penalización por no visitar: {data['penalties'][node]}")
    else:
        print("\n❌ No se encontró solución")
        print(f"Status del solver: {routing.status()}")
        return False

if __name__ == '__main__':
    main()
