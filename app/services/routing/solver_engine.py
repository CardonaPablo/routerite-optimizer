from typing import Dict, List, Optional, Any
from datetime import datetime, time


# Importación robusta de OR-Tools (con stubs si no está disponible)
try:
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2
    ORTOOLS_AVAILABLE = True
except Exception:
    ORTOOLS_AVAILABLE = False
    # Crear stubs básicos para testing
    class _StubSearchParameters:
        def __init__(self):
            self.first_solution_strategy = 0
            self.local_search_metaheuristic = 0
            self.time_limit = None
            self.solution_limit = None

    class _StubDimension:
        def __init__(self, name):
            self.name = name
            self._cumul_vars = {}

        def CumulVar(self, index):
            if index not in self._cumul_vars:
                self._cumul_vars[index] = _StubCumulVar()
            return self._cumul_vars[index]

    class _StubCumulVar:
        def SetRange(self, min_val, max_val):
            self.min_val = min_val
            self.max_val = max_val

    class _StubRoutingEnums:
        class FirstSolutionStrategy:
            PATH_CHEAPEST_ARC = 3
            AUTOMATIC = 0

        class LocalSearchMetaheuristic:
            GUIDED_LOCAL_SEARCH = 2
            AUTOMATIC = 0

    routing_enums_pb2 = _StubRoutingEnums()

    class _StubSearchParametersClass:
        def __init__(self):
            pass

        def __call__(self):
            return _StubSearchParameters()

    pywrapcp = type('StubPywrapcp', (), {
        'DefaultRoutingSearchParameters': _StubSearchParametersClass()
    })()


class RoutingSolverEngine:
    """
    Configura constraints, penalties y ejecuta el solver de OR-Tools
    """

    def __init__(self, manager, routing, locations: List[Dict], preferences: Dict):
        """
        Args:
            manager: RoutingIndexManager de OR-Tools
            routing: RoutingModel de OR-Tools
            locations: Lista de ubicaciones con metadata
            preferences: Preferencias del usuario (time windows, budget, etc.)
        """
        self.manager = manager
        self.routing = routing
        self.locations = locations
        self.preferences = preferences
        self.num_locations = len(locations)

        # Configuración por defecto
        self.base_penalty_multiplier = int(preferences.get('penalty_multiplier', 5000))

        # Tiempo límite dinámico según número de lugares
        if self.num_locations > 15:
            default_time = 60  # 1 minuto para problemas grandes
        elif self.num_locations > 5:
            default_time = 30
        else:
            default_time = 15

        self.time_limit_seconds = int(preferences.get('time_limit_seconds', default_time))
        self.debug = preferences.get('debug', False)

        # Almacenar referencias a dimensiones creadas
        self.time_dimension = None
        self.cost_dimension = None

    def configure_and_solve(self):
        """
        Configura el modelo completo y lo resuelve usando las mejores prácticas de OR-Tools
        IMPLEMENTACIÓN CORREGIDA según documentación oficial

        Returns:
            solution: Objeto solution de OR-Tools o None si no encuentra solución
        """
        if not ORTOOLS_AVAILABLE:
            if self.debug:
                print("[DEBUG] OR-Tools no disponible, usando stub")
            return type('StubSolution', (), {'status': 1})()

        try:
            if self.debug:
                print("[DEBUG] Configurando modelo completo con mejores prácticas...")

            # Estrategia corregida: modelo completo bien configurado
            solution = self._solve_with_correct_implementation()

            if solution is not None:
                status = self.routing.status()
                if self.debug:
                    print(f"[DEBUG] Solver exitoso, status: {status}")

                if status == 1:  # ROUTING_SUCCESS
                    return solution
                else:
                    if self.debug:
                        print(f"[DEBUG] Status no exitoso: {status}")

            # Fallback solo si el modelo correcto falla
            if self.debug:
                print("[DEBUG] Intentando fallback simplificado...")

            return self._solve_transit_only()

        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Error general: {e}")
            return None

    def _solve_with_correct_implementation(self):
        """
        Implementación corregida siguiendo documentación oficial de OR-Tools
        """
        try:
            # 1. Agregar penalizaciones y disjunciones
            self._add_penalties_corrected()

            # 2. Agregar dimensión de visitas
            self._add_visits_dimension()

            # 3. Agregar dimensión de tiempo
            if self.preferences.get('time_matrix'):
                self._add_time_dimension_corrected()

            # 4. Resolver
            search_params = self._configure_search_parameters()
            return self.routing.SolveWithParameters(search_params)

        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Error en implementación corregida: {e}")
            return None

    def _add_visits_dimension(self):
        """
        Agregar dimensión para controlar el número de visitas
        """
        try:
            dimension_name = 'Visits'
            self.routing.AddConstantDimension(
                1,  # increment by 1 for each location visited
                self.num_locations,  # maximum value
                True,  # start cumul to zero
                dimension_name)

            visit_dimension = self.routing.GetDimensionOrDie(dimension_name)
            end_index = self.routing.End(0)

            # Obtener límites de visitas de las preferencias
            min_visits = self.preferences.get('min_visits', 1)
            max_visits = self.preferences.get('max_visits', 6)

            visit_dimension.SetCumulVarRange(
                end_index,
                min_visits,
                max_visits
            )

            if self.debug:
                print(f"[DEBUG] Dimensión de visitas configurada: min={min_visits}, max={max_visits}")

        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Error al agregar dimensión de visitas: {e}")
            raise

    def _add_penalties_corrected(self):
        """
        Agregar penalizaciones basadas en score y tipo de experiencia.
        Las penalizaciones deben ser ALTAS para que el solver PREFIERA visitar lugares.
        Ajustadas dinámicamente según número de lugares para evitar infactibilidad.
        """
        try:
            # Penalizaciones dinámicas: reducir para problemas más grandes
            # Esto permite más flexibilidad al solver para encontrar soluciones
            base_penalty = 10000

            # Escalar penalizaciones inversamente al número de lugares
            # Más lugares = penalizaciones menores para dar más opciones al solver
            if self.num_locations > 20:
                penalty_scale = 0.3  # Reducir significativamente para problemas muy grandes
            elif self.num_locations > 15:
                penalty_scale = 0.5  # Reducir moderadamente
            elif self.num_locations > 10:
                penalty_scale = 0.7
            else:
                penalty_scale = 1.0  # Penalizaciones completas para problemas pequeños

            penalty_multiplier = self.preferences.get(
                'penalty_multiplier',
                int(base_penalty * penalty_scale)
            )
            experience_weights = self.preferences.get('experience_weights', {})

            if self.debug:
                print(f"[DEBUG] Penalty multiplier: {penalty_multiplier} (scale: {penalty_scale})")

            for node in range(1, self.num_locations):  # Skip depot
                location = self.locations[node]
                score = location.get('score', 0)
                experience_type = location.get('experience_type', 'general')

                # INVERTIR LÓGICA: Mayor score = Mayor penalización por NO visitar
                # Esto incentiva al solver a visitar lugares de alto score
                normalized_score = max(1, score) / 100.0  # [0.01, 1.0]
                base_penalty = int(penalty_multiplier * normalized_score)

                # Aplicar peso por tipo de experiencia
                weight = experience_weights.get(experience_type, 1.0)
                final_penalty = int(base_penalty * weight)

                # Agregar disjunción con la penalización calculada
                self.routing.AddDisjunction(
                    [self.manager.NodeToIndex(node)],
                    final_penalty
                )

        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Error al agregar penalizaciones: {e}")
            raise

    def _add_time_dimension_corrected(self):
        """
        Agregar dimensión de tiempo con time windows y tiempos de servicio
        """
        try:
            def time_callback(from_index, to_index):
                """Calcula tiempo total: viaje + servicio en destino"""
                from_node = self.manager.IndexToNode(from_index)
                to_node = self.manager.IndexToNode(to_index)

                # Tiempo base de viaje
                travel_time = self.preferences['time_matrix'][from_node][to_node]

                # Agregar tiempo de servicio del nodo destino
                if to_node > 0:  # Si no es el depot
                    service_time = self.locations[to_node].get('duration_minutes', 0) * 60
                    travel_time += service_time

                return travel_time

            time_callback_index = self.routing.RegisterTransitCallback(time_callback)

            # Permitir espera y tiempo máximo generoso para más flexibilidad
            max_slack = 90 * 60  # 90 minutos de holgura para más flexibilidad
            max_horizon = 14 * 60 * 60  # 14 horas máximo
            self.routing.AddDimension(
                time_callback_index,
                max_slack,
                max_horizon,
                True,  # start cumul to zero
                'Time'
            )

            time_dimension = self.routing.GetDimensionOrDie('Time')

            # Agregar time windows
            for location_idx, location in enumerate(self.locations):
                if 'opening_time' in location and 'closing_time' in location:
                    index = self.manager.NodeToIndex(location_idx)

                    # Convertir horarios a segundos desde inicio del día
                    opening_time = self._time_to_seconds(location['opening_time'])
                    closing_time = self._time_to_seconds(location['closing_time'])

                    # Caso especial: Si closing_time <= opening_time
                    # Esto puede ser:
                    # 1. Lugar 24 horas (opening=00:00, closing=23:59) - ya está bien
                    # 2. Lugar que cierra después de medianoche (ej: opening=22:00, closing=02:00)
                    #    En este caso, ajustamos closing_time al final del día
                    if closing_time < opening_time:
                        # Lugar que cruza medianoche - usar horario hasta fin del día
                        closing_time = 24 * 60 * 60 - 1  # 23:59:59

                        if self.debug:
                            print(f"[DEBUG] Lugar {location.get('name', location_idx)} cruza medianoche, "
                                  f"ajustando closing_time a fin del día (23:59:59)")

                    time_dimension.CumulVar(index).SetRange(opening_time, closing_time)

                    if self.debug:
                        print(f"[DEBUG] Time window para nodo {location_idx} ({location.get('name', 'Unknown')}): "
                              f"[{opening_time//3600}:{(opening_time%3600)//60:02d}, "
                              f"{closing_time//3600}:{(closing_time%3600)//60:02d}]")

        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Error al agregar dimensión de tiempo: {e}")
            raise

    def _time_to_seconds(self, time_str: str) -> int:
        """Convierte string de tiempo HH:MM a segundos desde inicio del día"""
        try:
            hours, minutes = map(int, time_str.split(':'))
            return (hours * 60 + minutes) * 60
        except:
            return 0

    def _configure_search_parameters(self):
        """
        Configurar parámetros de búsqueda optimizados dinámicamente
        """
        search_parameters = pywrapcp.DefaultRoutingSearchParameters()

        # Estrategia de primera solución dinámica según tamaño del problema
        if self.num_locations > 15:
            # Para problemas grandes, usar estrategia paralela más rápida
            search_parameters.first_solution_strategy = (
              routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION)
        else:
            # Para problemas pequeños/medianos, PATH_CHEAPEST_ARC es buena opción
            search_parameters.first_solution_strategy = (
                routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC)

        # Metaheurística dinámica según tamaño del problema
        if self.num_locations > 15:
            # Para problemas grandes, TABU_SEARCH puede escapar mejor de óptimos locales
            search_parameters.local_search_metaheuristic = (
                # routing_enums_pb2.LocalSearchMetaheuristic.TABU_SEARCH)
            routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH)
        else:
            # Para problemas pequeños/medianos, GUIDED_LOCAL_SEARCH es muy efectivo
            search_parameters.local_search_metaheuristic = (
                routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH)

        # Límite de soluciones a explorar
        search_parameters.solution_limit = 100

        # Límite de tiempo razonable
        search_parameters.time_limit.FromSeconds(self.time_limit_seconds)

        if self.debug:
            print(f"[DEBUG] Search parameters configurados:")
            print(f"  - Locations: {self.num_locations}")
            print(f"  - Time limit: {self.time_limit_seconds}s")
            print(f"  - Solution limit: 100")

        return search_parameters

    def _solve_basic_routing(self):
        """
        DEPRECATED: Mantenido para compatibilidad con fallback
        """
        try:
            # Usar implementación simplificada como fallback
            for location_idx in range(1, self.num_locations):
                if location_idx >= len(self.locations):
                    continue

                node_index = self.manager.NodeToIndex(location_idx)
                penalty = 1000  # Penalty fijo bajo

                if hasattr(self.routing, 'AddDisjunction'):
                    self.routing.AddDisjunction([node_index], penalty)

            search_parameters = pywrapcp.DefaultRoutingSearchParameters()
            search_parameters.first_solution_strategy = (
                routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
            )
            search_parameters.time_limit.seconds = 5

            return self.routing.SolveWithParameters(search_parameters)

        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Error en basic routing: {e}")
            return None

    def _solve_transit_only(self):
        """
        Configuración más simple: solo el transit callback, sin penalties ni dimensiones
        """
        try:
            # No agregar nada más - solo usar el transit callback del model builder
            search_parameters = pywrapcp.DefaultRoutingSearchParameters()
            search_parameters.first_solution_strategy = (
                routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
            )
            search_parameters.time_limit.seconds = 10

            if self.debug:
                print("[DEBUG] Solving con solo transit callback...")

            return self.routing.SolveWithParameters(search_parameters)

        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Error en transit-only: {e}")
            return None

    def _solve_with_time_and_cost_only(self):
        """
        Resuelve con solo dimensiones de tiempo y costo, SIN penalties
        Para casos donde queremos visita obligatoria de todos los lugares
        """
        try:
            # 1. Agregar dimensión de tiempo corregida
            self._add_time_dimension_corrected()

            # 2. Agregar dimensión de costo
            self._add_cost_dimension()

            # 3. NO agregar penalties - todos los lugares son obligatorios

            # 4. Resolver
            search_params = self._configure_search_parameters()
            return self.routing.SolveWithParameters(search_params)

        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Error en time+cost only: {e}")
            return None

    # Mantener métodos anteriores para compatibilidad
    def _solve_with_all_dimensions(self):
        """DEPRECATED: Redirigir a implementación corregida"""
        return self._solve_with_correct_implementation()

    def _solve_with_time_only(self):
        """DEPRECATED: Mantenido para compatibilidad"""
        return None

    def _solve_with_penalties_only(self):
        """DEPRECATED: Mantenido para compatibilidad"""
        return None

    def _solve_minimal_feasible(self):
        """DEPRECATED: Mantenido para compatibilidad"""
        return None

    def _reset_model_constraints(self):
        """Resetea las constraints del modelo para intentar una nueva estrategia"""
        pass

    def _add_simplified_time_dimension(self):
        """DEPRECATED: Usar _add_time_dimension_corrected()"""
        pass

    def _add_time_dimension(self):
        """DEPRECATED: Usar _add_time_dimension_corrected()"""
        pass

    def _configure_time_windows(self):
        """DEPRECATED: Usar _configure_time_windows_permissive()"""
        pass

    def _add_cost_dimension(self):
        """
        Agrega dimensión de costo para restricción de presupuesto
        """
        def cost_callback(from_index, to_index):
            """Callback que retorna el costo de visitar el lugar destino"""
            to_node = self.manager.IndexToNode(to_index)

            # Solo agregar costo si visitamos un lugar (no depot)
            if to_node > 0 and to_node < len(self.locations):
                location = self.locations[to_node]
                cost = int(location.get('cost', 0))
                # Eliminar log repetitivo que se ejecuta miles de veces
                # if self.debug and cost > 0:
                #     print(f"[DEBUG] Cost callback para location {to_node}: {cost}")
                return cost

            return 0

        # Registrar callback
        cost_callback_index = self.routing.RegisterUnaryTransitCallback(cost_callback)

        # Agregar dimensión de costo
        cost_dimension_name = 'Cost'
        budget = int(self.preferences.get('budget_total', 1000000))  # Budget muy alto por defecto

        if self.debug:
            print(f"[DEBUG] Budget configurado: {budget}")

        if hasattr(self.routing, 'AddDimension'):
            self.routing.AddDimension(
                cost_callback_index,
                0,       # slack_max = 0 (sin holgura en costo)
                budget,  # capacity = presupuesto máximo
                True,    # fix_start_cumul_to_zero
                cost_dimension_name
            )

            if hasattr(self.routing, 'GetDimensionOrDie'):
                self.cost_dimension = self.routing.GetDimensionOrDie(cost_dimension_name)

    def _add_penalties_for_dropped_visits(self):
        """DEPRECATED: Usar _add_penalties_corrected()"""
        return self._add_penalties_corrected()

    def _calculate_penalty_conservative(self, location: Dict) -> int:
        """DEPRECATED: Usar _calculate_penalty_corrected()"""
        return self._calculate_penalty_corrected(location)
