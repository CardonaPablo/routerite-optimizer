from typing import List, Tuple, Optional


# Intentar import de OR-Tools; si no está disponible, crear stubs para permitir pruebas ligeras.
try:
    from ortools.constraint_solver import pywrapcp
except Exception:
    class _StubRoutingIndexManager:
        def __init__(self, num_nodes, num_vehicles, depot):
            self.num_nodes = num_nodes
            self.num_vehicles = num_vehicles
            self.depot = depot

        def IndexToNode(self, index: int) -> int:
            # En el stub, el índice de routing coincide con el nodo
            return index

        def NodeToIndex(self, node: int) -> int:
            # En el stub, el índice y el nodo son iguales
            return node

    class _StubRoutingModel:
        def __init__(self, manager):
            self.manager = manager
            self._callbacks = {}

        def RegisterTransitCallback(self, func):
            idx = len(self._callbacks)
            self._callbacks[idx] = func
            return idx

        def SetArcCostEvaluatorOfAllVehicles(self, idx):
            self._arc_evaluator = idx

        # Minimal stubs to support calls from model_builder tests
        def AddDimension(self, evaluator_index, slack_max, capacity, fix_start_cumul_to_zero, name):
            # Accept values but do nothing in stub
            return None

        def AddConstantDimension(self, increment, capacity, fix_start_cumul_to_zero, name):
            return None

        def GetDimensionOrDie(self, name):
            # Return a minimal dimension-like object
            class _Dim:
                def CumulVar(self, index):
                    class _Var:
                        def SetRange(self, a, b):
                            return None
                    return _Var()
            return _Dim()

        def End(self, vehicle_id):
            # Simplified: return depot index (0)
            return 0

        def IsEnd(self, index):
            # Simplified: treat index 0 as end
            return index == 0

        def AddDisjunction(self, indices, penalty):
            return None

    class _StubPywrap:
        RoutingIndexManager = _StubRoutingIndexManager
        RoutingModel = _StubRoutingModel

    pywrapcp = _StubPywrap()


class RoutingModelBuilder:
    """
    Construye el modelo de routing de OR-Tools
    """

    def __init__(
        self,
        locations_data: List[dict],
        distance_matrix: Optional[List[List[int]]],
        time_matrix: Optional[List[List[int]]],
        preferences: Optional[dict] = None,
    ):
        """
        Args:
            locations_data: Lista de lugares candidatos con metadata
            distance_matrix: Matriz de distancias (enteros, por ejemplo metros)
            time_matrix: Matriz de tiempos (enteros, por ejemplo segundos)
            preferences: Parámetros del viaje (budget, time windows, etc)
        """
        self.locations = locations_data or []
        self.distance_matrix = distance_matrix
        self.time_matrix = time_matrix
        self.preferences = preferences or {}
        self.num_locations = len(self.locations)

        # preferencias por defecto
        self.num_vehicles = int(self.preferences.get("num_vehicles", 1))
        self.depot = int(self.preferences.get("depot", 0))
        # metric: 'distance' or 'time'
        self.metric = self.preferences.get("metric", "distance")

        # Internal handles
        self.manager: Optional[pywrapcp.RoutingIndexManager] = None
        self.routing: Optional[pywrapcp.RoutingModel] = None
        self._transit_callback_index: Optional[int] = None

    def build(self) -> Tuple[pywrapcp.RoutingIndexManager, pywrapcp.RoutingModel, int]:
        """
        Construye y retorna el modelo completo.
        Este método SOLO debe configurar el modelo, no resolverlo

        Returns:
            tuple: (manager, routing, transit_callback_index)
        """
        try:
            # 1. Crear componentes básicos
            manager = self._create_manager()
            routing = self._create_routing_model(manager)
            transit_callback_index = self._register_transit_callback(manager, routing)

            # 2. Configurar dimensiones y restricciones
            if self.preferences.get('min_visits') is not None:
                self._add_visit_dimension(manager, routing)

            if self.time_matrix:
                self._add_time_dimension(manager, routing)

            if self.preferences.get('penalties_enabled', True):
                self._add_node_penalties(manager, routing)

            # 3. Almacenar referencias
            self.manager = manager
            self.routing = routing
            self._transit_callback_index = transit_callback_index

            return manager, routing, transit_callback_index

        except Exception as e:
            print(f"Error en build(): {str(e)}")
            raise

    def _create_manager(self) -> pywrapcp.RoutingIndexManager:
        """Crea el RoutingIndexManager"""
        # OR-Tools manager espera num_nodes, num_vehicles, depot index
        num_nodes = max(1, self.num_locations)
        manager = pywrapcp.RoutingIndexManager(num_nodes, self.num_vehicles, self.depot)
        return manager

    def _create_routing_model(self, manager: pywrapcp.RoutingIndexManager) -> pywrapcp.RoutingModel:
        """Crea el RoutingModel"""
        routing = pywrapcp.RoutingModel(manager)
        return routing

    def _register_transit_callback(self, manager: pywrapcp.RoutingIndexManager, routing: pywrapcp.RoutingModel) -> int:
        """
        Registra la función de callback para calcular distancia/tiempo entre dos nodos
        Devuelve el índice del callback registrado
        """
        # Choose matrix according to metric preference
        matrix = None
        if self.metric == "time" and self.time_matrix is not None:
            matrix = self.time_matrix
        elif self.distance_matrix is not None:
            matrix = self.distance_matrix
        elif self.time_matrix is not None:
            matrix = self.time_matrix

        if matrix is None:
            # Fallback: zero matrix
            size = int(max(1, self.num_locations))
            matrix = [[0 for _ in range(size)] for _ in range(size)]

        # Ensure matrix is square and covers expected nodes. If matrix smaller than num_locations, pad with large values.
        # Make sure matrix is a list of rows (handles numpy arrays or other iterables)
        if not isinstance(matrix, list):
            try:
                matrix = list(matrix)
            except Exception:
                size = int(max(1, self.num_locations))
                matrix = [[0 for _ in range(size)] for _ in range(size)]

        n = max(len(matrix), self.num_locations)
        prepared = [[0] * n for _ in range(n)]
        for i in range(n):
            for j in range(n):
                try:
                    prepared[i][j] = int(matrix[i][j])
                except Exception:
                    # If out of range, set a large cost to discourage
                    prepared[i][j] = 10 ** 6

        def transit_callback(from_index: int, to_index: int) -> int:
            # Convert from routing variable Index to matrix NodeIndex.
            from_node = manager.IndexToNode(from_index)
            to_node = manager.IndexToNode(to_index)
            # Safety: clamp indices
            if from_node < 0 or from_node >= len(prepared) or to_node < 0 or to_node >= len(prepared):
                return 10 ** 6
            return prepared[from_node][to_node]

        transit_callback_index = routing.RegisterTransitCallback(transit_callback)

        # Set the cost of travel
        # Some stub implementations may not implement this method; guard with hasattr
        if hasattr(routing, "SetArcCostEvaluatorOfAllVehicles"):
            routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

        return transit_callback_index

    def _add_visit_dimension(self, manager: pywrapcp.RoutingIndexManager, routing: pywrapcp.RoutingModel) -> None:
        """Agrega dimensión para contar visitas y restricciones de mínimo/máximo"""
        try:
            dimension_name = 'Visits'
            routing.AddConstantDimension(
                1,  # increment by 1 for each location visited
                self.num_locations,  # maximum value
                True,  # fix_start_cumul_to_zero debe ser un booleano
                dimension_name)

            visit_dimension = routing.GetDimensionOrDie(dimension_name)

            # Configurar restricciones de visitas para cada vehículo
            for vehicle_id in range(self.num_vehicles):
                end_index = routing.End(vehicle_id)
                min_visits = self.preferences.get('min_visits', 1)
                max_visits = self.preferences.get('max_visits', self.num_locations - 1)

                visit_dimension.CumulVar(end_index).SetRange(min_visits, max_visits)

        except Exception as e:
            print(f"Error en _add_visit_dimension(): {str(e)}")
            raise

    def _add_time_dimension(self, manager: pywrapcp.RoutingIndexManager, routing: pywrapcp.RoutingModel) -> None:
        """Agrega dimensión de tiempo y time windows"""
        try:
            print("\nDebug: Iniciando configuración de dimensión de tiempo...")

            def time_callback(from_index: int, to_index: int) -> int:
                """Returns travel time + service time"""
                from_node = manager.IndexToNode(from_index)
                to_node = manager.IndexToNode(to_index)

                # Validación de índices
                if (from_node >= len(self.time_matrix) or
                    to_node >= len(self.time_matrix) or
                    from_node < 0 or to_node < 0):
                    # print(f"Debug: Índices inválidos en time_callback: from={from_node}, to={to_node}")
                    return 0

                # Obtener tiempo base de viaje
                travel_time = self.time_matrix[from_node][to_node]
                if travel_time < 0:
                    print(f"Debug: Tiempo negativo encontrado: {travel_time}")
                    travel_time = 0

                total_time = travel_time

                # Agregar tiempo de servicio solo si:
                # 1. No es viaje al depot
                # 2. No es viaje desde el último nodo de regreso al depot
                if to_node > 0 and not routing.IsEnd(to_index):
                    service_time = self.locations[to_node].get('duration_minutes', 0) * 60
                    if service_time < 0:
                        print(f"Debug: Tiempo de servicio negativo encontrado: {service_time}")
                        service_time = 0
                    total_time += service_time

                # print(f"Debug: Tiempo calculado {from_node}->{to_node}: viaje={travel_time}, total={total_time}")
                return int(total_time)

            # Registrar callback
            print("\nDebug: Registrando time callback...")
            time_callback_index = routing.RegisterTransitCallback(time_callback)

            # Configurar el horizonte de tiempo basado en la ventana de tiempo global
            print("\nDebug: Configurando dimensión de tiempo...")

            # Obtener la ventana de tiempo global de las preferencias
            start_time_str = self.preferences.get('start_time', '09:00')
            end_time_str = self.preferences.get('end_time', '18:00')

            # Convertir a segundos desde medianoche
            start_time_seconds = self._time_to_seconds(start_time_str)
            end_time_seconds = self._time_to_seconds(end_time_str)

            # Calcular la duración máxima de la jornada en segundos
            day_duration = end_time_seconds - start_time_seconds
            if day_duration <= 0:  # Si end_time es antes que start_time, asumir día siguiente
                day_duration = 24 * 60 * 60 + end_time_seconds - start_time_seconds

            # Configurar horizonte basado en la duración del día con un pequeño margen
            horizon = day_duration + (30 * 60)  # Duración del día + 30 minutos de margen
            slack_max = min(2 * 60 * 60, horizon // 4)  # 2 horas de slack o 1/4 del horizonte, lo que sea menor

            # Validar que tenemos tiempos razonables
            total_service_time = sum(
                loc.get('duration_minutes', 0) * 60
                for loc in self.locations[1:]  # Skip depot
            )
            print(f"Debug: Tiempo total de servicio: {total_service_time/3600:.2f} horas")

            max_travel_time = max(
                max(row) for row in self.time_matrix
            )
            print(f"Debug: Tiempo máximo de viaje: {max_travel_time/3600:.2f} horas")

            # Verificar si el horizonte es suficiente
            if total_service_time > horizon * 0.7:
                print(f"⚠️ Advertencia: El tiempo total de servicio ({total_service_time/3600:.2f}h) es mayor al 70% del horizonte ({horizon/3600:.2f}h)")
                print("⚠️ Es posible que no se puedan visitar todos los lugares deseados en la ventana de tiempo disponible.")

            # Asegurar que horizon y slack_max sean enteros (OR-Tools espera int64)
            horizon = int(horizon)
            slack_max = int(slack_max)

            print(f"Debug: Horizonte de tiempo ajustado a {horizon/3600:.2f} horas (de {start_time_str} a {end_time_str})")

            # Añadir la dimensión con configuración más permisiva
            routing.AddDimension(
                time_callback_index,
                slack_max,  # slack máximo
                horizon,    # horizonte de tiempo ajustado
                True,      # fix_start_cumul_to_zero debe ser un booleano
                'Time'
            )

            print("\nDebug: Dimensión de tiempo añadida exitosamente")
            time_dimension = routing.GetDimensionOrDie('Time')

            # Time windows más permisivos
            print("\nDebug: Configurando time windows...")
            print(f"Debug: start_time del itinerario: {start_time_str} ({start_time_seconds}s)")
            print(f"Debug: end_time del itinerario: {end_time_str} ({end_time_seconds}s)")

            for location_idx, location in enumerate(self.locations):
                index = manager.NodeToIndex(location_idx)

                # CAMBIO CRÍTICO: Configurar time windows para TODOS los nodos
                # Si no tienen horarios específicos, usar toda la ventana del itinerario

                has_specific_hours = ('opening_time' in location and 'closing_time' in location)

                if has_specific_hours:
                    # Convertir horarios absolutos a segundos desde medianoche
                    opening_time_abs = self._time_to_seconds(location['opening_time'])
                    closing_time_abs = self._time_to_seconds(location['closing_time'])

                    # CLAVE: Convertir a tiempo RELATIVO respecto al start_time del itinerario
                    # El horizonte empieza en 0 (start_time) y termina en horizon (end_time)
                    opening_time = opening_time_abs - start_time_seconds
                    closing_time = closing_time_abs - start_time_seconds

                    # Caso especial 1: Lugares 24 horas (00:00 - 23:59)
                    is_24h = (location['opening_time'] == "00:00" and location['closing_time'] == "23:59")
                    if is_24h:
                        # Lugares 24h disponibles durante todo el horizonte
                        opening_time = 0
                        closing_time = horizon

                    # Caso especial 2: Lugares que cruzan medianoche (closing < opening en absoluto)
                    # Por ejemplo: abre 22:00, cierra 02:00
                    elif closing_time_abs < opening_time_abs:
                        # Ajustar closing_time al siguiente día
                        closing_time = closing_time_abs + (24 * 60 * 60) - start_time_seconds
                        print(f"Debug: Lugar {location.get('name', location_idx)} cruza medianoche")

                    # Caso especial 3: El lugar abre/cierra fuera de la ventana del itinerario
                    # Clipear a la ventana disponible [0, horizon]
                    if opening_time < 0:
                        opening_time = 0
                    if closing_time > horizon:
                        closing_time = horizon

                    # Si el lugar abre después del fin del itinerario, o cierra antes del inicio
                    # marcar como no disponible usando ventana mínima
                    if opening_time >= horizon or closing_time <= 0:
                        print(f"Debug: Lugar {location.get('name', location_idx)} fuera de ventana del itinerario, "
                              f"usando ventana completa")
                        opening_time = 0
                        closing_time = horizon

                    # Validar time windows después de ajustes
                    if opening_time >= closing_time:
                        print(f"Debug: Time window inválido para nodo {location_idx} ({location.get('name', 'Unknown')}): "
                              f"[{opening_time}, {closing_time}] (original: [{location['opening_time']}, {location['closing_time']}])")
                        # Usar ventana completa en caso de error
                        opening_time = 0
                        closing_time = horizon

                    # Hacer time windows más permisivos con margen
                    # IMPORTANTE: NO permitir margen ANTES de apertura (evitar llegadas tempranas)
                    # Solo permitir margen DESPUÉS del cierre (flexibilidad para salidas tardías)
                    margin_after_close = 30 * 60  # 30 minutos de margen después del cierre
                    opening_time_with_margin = opening_time  # SIN margen antes de apertura
                    closing_time_with_margin = min(horizon, closing_time + margin_after_close)

                    # Validación final: asegurar que sigue siendo válido después del margen
                    if opening_time_with_margin >= closing_time_with_margin:
                        # Si el margen causó problemas, usar sin margen
                        opening_time_with_margin = opening_time
                        closing_time_with_margin = closing_time
                        print(f"Debug: Margen causó time window inválido para {location.get('name', location_idx)}, "
                              f"usando sin margen")
                else:
                    # SIN horarios específicos: usar TODA la ventana del itinerario
                    opening_time_with_margin = 0
                    closing_time_with_margin = horizon
                    print(f"Debug: Nodo {location_idx} ({location.get('name', 'Unknown')}) SIN horarios específicos, "
                          f"usando ventana completa [0h, {horizon/3600:.2f}h]")

                # Debug detallado para identificar problemas
                opening_hrs = opening_time_with_margin / 3600
                closing_hrs = closing_time_with_margin / 3600
                # Convertir de vuelta a tiempo absoluto para mostrar
                abs_opening = (start_time_seconds + opening_time_with_margin) / 3600
                abs_closing = (start_time_seconds + closing_time_with_margin) / 3600

                print(f"Debug: Time window para nodo {location_idx} ({location.get('name', 'Unknown')}): "
                      f"relativo=[{opening_hrs:.2f}h, {closing_hrs:.2f}h], "
                      f"absoluto=[{abs_opening:.2f}h, {abs_closing:.2f}h], "
                      f"específico={'Sí' if has_specific_hours else 'No (flexibl)'}")

                # Validación de seguridad antes de SetRange
                if opening_time_with_margin < 0 or closing_time_with_margin > horizon or opening_time_with_margin >= closing_time_with_margin:
                    print(f"❌ ERROR: Time window inválido detectado antes de SetRange!")
                    print(f"   opening={opening_time_with_margin}, closing={closing_time_with_margin}, horizon={horizon}")
                    # Usar valores seguros
                    opening_time_with_margin = 0
                    closing_time_with_margin = horizon

                time_dimension.CumulVar(index).SetRange(opening_time_with_margin, closing_time_with_margin)

            print("\nDebug: Configuración de tiempo completada exitosamente")

        except Exception as e:
            print(f"Error detallado en _add_time_dimension: {str(e)}")
            import traceback
            print("Stacktrace:")
            print(traceback.format_exc())
            raise

    def _add_node_penalties(self, manager: pywrapcp.RoutingIndexManager, routing: pywrapcp.RoutingModel) -> None:
        """Agrega penalties por no visitar nodos"""
        try:
            penalty_multiplier = self.preferences.get('penalty_multiplier', 1000)

            for node in range(1, self.num_locations):  # Skip depot
                location = self.locations[node]

                # Calcular penalty basado en score y experiencia
                score = location.get('score', 0)
                experience_type = location.get('experience_type', 'general')
                experience_weight = self.preferences.get('experience_weights', {}).get(experience_type, 1.0)

                # Penalización inversa: lugares con mayor score tienen menor penalización
                # para que el solver prefiera visitarlos
                normalized_score = max(1, score) / 100.0  # Normalizar score a [0,1]
                penalty = int(penalty_multiplier * (1 - normalized_score) * experience_weight)

                node_index = manager.NodeToIndex(node)
                routing.AddDisjunction([node_index], penalty)

        except Exception as e:
            print(f"Error en _add_node_penalties(): {str(e)}")
            raise

    def _time_to_seconds(self, time_str: str) -> int:
        """Convierte string de tiempo HH:MM a segundos desde inicio del día"""
        try:
            hours, minutes = map(int, time_str.split(':'))
            return (hours * 60 + minutes) * 60
        except:
            return 0  # Default a 0 si hay error

    # Additional helper to expose stored handles (useful in tests)
    @property
    def transit_callback_index(self) -> Optional[int]:
        return self._transit_callback_index
