"""
Extractor de soluciones del solver de OR-Tools.

Este módulo es responsable de:
- Extraer la ruta óptima del solver
- Calcular horarios de llegada/salida
- Calcular métricas (score, costo, tiempo)
- Validar que la solución cumple todas las restricciones
"""

from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta


# Importación robusta de OR-Tools
try:
    from ortools.constraint_solver import pywrapcp
    ORTOOLS_AVAILABLE = True
except Exception:
    ORTOOLS_AVAILABLE = False
    pywrapcp = None


class SolutionExtractor:
    """
    Extrae y formatea la solución del solver de OR-Tools.

    Responsabilidades:
    1. Extraer secuencia de lugares visitados
    2. Calcular horarios de llegada/salida usando la dimensión Time
    3. Calcular métricas totales (score, costo, tiempos)
    4. Validar restricciones (time windows, presupuesto, número de visitas)
    """

    def __init__(
        self,
        manager,
        routing,
        solution,
        locations: List[dict],
        time_matrix: List[List[int]],
        preferences: Optional[dict] = None
    ):
        """
        Args:
            manager: RoutingIndexManager de OR-Tools
            routing: RoutingModel de OR-Tools
            solution: Objeto solution retornado por el solver
            locations: Lista de ubicaciones con metadata completa
            time_matrix: Matriz de tiempos de viaje (en segundos)
            preferences: Preferencias del usuario (presupuesto, time windows, etc)
        """
        self.manager = manager
        self.routing = routing
        self.solution = solution
        self.locations = locations
        self.time_matrix = time_matrix
        self.preferences = preferences or {}

        # Configuración
        self.depot = int(self.preferences.get('depot', 0))
        self.debug = self.preferences.get('debug', False)

    def extract(self) -> Optional[Dict[str, Any]]:
        """
        Extrae la solución completa del solver.

        Returns:
            dict: Solución formateada con:
                - route: Lista de lugares visitados con horarios
                - metrics: Métricas totales de la solución
                - validation: Resultados de validación
                - status: Estado de la solución
            None: Si no hay solución válida
        """
        if not self.solution:
            if self.debug:
                print("[DEBUG] No hay solución para extraer")
            return None

        try:
            # 1. Extraer ruta básica (secuencia de nodos)
            if self.debug:
                print("[DEBUG] Extrayendo ruta básica...")
            route = self._extract_route()

            if not route or len(route) < 2:
                if self.debug:
                    print("[DEBUG] Ruta vacía o inválida")
                return None

            # 2. Calcular horarios de llegada/salida
            if self.debug:
                print("[DEBUG] Calculando horarios...")
            route_with_times = self._calculate_schedule(route)

            # 3. Calcular métricas totales
            if self.debug:
                print("[DEBUG] Calculando métricas...")
            metrics = self._calculate_metrics(route_with_times)

            # 4. Validar solución
            if self.debug:
                print("[DEBUG] Validando solución...")
            validation = self._validate_solution(route_with_times, metrics)

            # 5. Ensamblar resultado completo
            result = {
                'route': route_with_times,
                'metrics': metrics,
                'validation': validation,
                'status': 'success' if validation['is_valid'] else 'invalid'
            }

            if self.debug:
                print(f"[DEBUG] Extracción completa. Lugares visitados: {metrics['places_visited']}")

            return result

        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Error extrayendo solución: {e}")
            return None

    def _extract_route(self) -> List[int]:
        """
        Extrae la secuencia de nodos visitados.

        Returns:
            list: Secuencia de nodos, ej: [0, 3, 7, 12, 0]
                  donde 0 es el depot (inicio y fin)
        """
        route = []

        try:
            # Comenzar desde el depot (vehículo 0)
            index = self.routing.Start(0)

            # Recorrer la ruta hasta el final
            while not self.routing.IsEnd(index):
                node = self.manager.IndexToNode(index)
                route.append(node)

                # Obtener el siguiente nodo
                index = self.solution.Value(self.routing.NextVar(index))

            # Agregar el depot final
            final_node = self.manager.IndexToNode(index)
            route.append(final_node)

            if self.debug:
                print(f"[DEBUG] Ruta extraída: {route}")

            return route

        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Error extrayendo ruta: {e}")
            return []

    def _calculate_schedule(self, route: List[int]) -> List[Dict[str, Any]]:
        """
        Calcula horarios de llegada y salida para cada lugar en la ruta.

        Usa la dimensión 'Time' del solver para obtener los tiempos acumulados.

        Args:
            route: Secuencia de nodos visitados

        Returns:
            list: Lista de diccionarios con información detallada de cada parada:
                - index: Posición en la ruta (0-based)
                - place_id: ID del lugar (fsq_id o similar)
                - node: Índice del nodo
                - name: Nombre del lugar
                - arrival_time: Hora de llegada (HH:MM)
                - departure_time: Hora de salida (HH:MM)
                - time_at_location: Tiempo en el lugar (minutos)
                - travel_time_from_previous: Tiempo de viaje desde parada anterior (minutos)
                - latitude: Coordenada
                - longitude: Coordenada
                - cost: Costo estimado
                - score: Score del lugar
                - is_depot: True si es el depot
        """
        schedule = []

        try:
            # Obtener la dimensión de tiempo si existe
            time_dimension = None
            try:
                time_dimension = self.routing.GetDimensionOrDie('Time')
            except:
                if self.debug:
                    print("[DEBUG] Dimensión 'Time' no encontrada, usando tiempos estimados")

            # Hora de inicio del día (en segundos desde medianoche)
            start_time_str = self.preferences.get('start_time', '09:00')
            start_time_seconds = self._time_string_to_seconds(start_time_str)

            previous_node = None

            for i, node in enumerate(route):
                location = self.locations[node]

                # Determinar tiempo acumulado
                if time_dimension:
                    # Usar la dimensión Time del solver (más preciso)
                    index = self.manager.NodeToIndex(node)
                    time_var = time_dimension.CumulVar(index)
                    time_seconds = self.solution.Value(time_var)
                else:
                    # Estimación manual si no hay dimensión Time
                    if i == 0:
                        time_seconds = 0
                    else:
                        # Sumar tiempo de viaje + duración en ubicación anterior
                        travel_time = self.time_matrix[previous_node][node]
                        prev_duration = self.locations[previous_node].get('duration_minutes', 0) * 60
                        time_seconds = schedule[-1]['cumulative_time'] + travel_time + prev_duration

                # Hora de llegada absoluta
                arrival_seconds = start_time_seconds + time_seconds
                arrival_time = self._seconds_to_time_string(arrival_seconds)

                # Duración en este lugar
                duration_minutes = location.get('duration_minutes', 0) if node != self.depot else 0
                duration_seconds = duration_minutes * 60

                # Hora de salida
                departure_seconds = arrival_seconds + duration_seconds
                departure_time = self._seconds_to_time_string(departure_seconds)

                # Tiempo de viaje desde la ubicación anterior
                travel_time_minutes = 0
                if previous_node is not None:
                    travel_time_seconds = self.time_matrix[previous_node][node]
                    travel_time_minutes = travel_time_seconds // 60

                # Construir entrada del schedule
                schedule_entry = {
                    'index': i,
                    'node': node,
                    'place_id': location.get('fsq_id', location.get('id', f'node_{node}')),
                    'name': location.get('name', f'Location {node}'),
                    'arrival_time': arrival_time,
                    'departure_time': departure_time,
                    'time_at_location': duration_minutes,
                    'travel_time_from_previous': travel_time_minutes,
                    'cumulative_time': time_seconds,
                    'latitude': location.get('location', {}).get('lat', location.get('latitude', 0)),
                    'longitude': location.get('location', {}).get('lng', location.get('longitude', 0)),
                    'cost': location.get('estimated_cost', location.get('cost', 0)),
                    'score': location.get('score', 0),
                    'is_depot': node == self.depot
                }

                schedule.append(schedule_entry)
                previous_node = node

            if self.debug:
                print(f"[DEBUG] Schedule calculado con {len(schedule)} paradas")

            return schedule

        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Error calculando schedule: {e}")
            return []

    def _calculate_metrics(self, route: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calcula métricas totales de la solución.

        Args:
            route: Ruta con horarios calculados

        Returns:
            dict: Métricas incluyendo:
                - total_score: Score total acumulado
                - total_cost: Costo total en MXN
                - total_travel_time: Tiempo total de viaje (minutos)
                - total_visit_time: Tiempo total en lugares (minutos)
                - total_time: Tiempo total de la ruta (minutos)
                - places_visited: Número de lugares visitados (sin depot)
                - places_dropped: Número de lugares no visitados
                - route_distance: Distancia total (si disponible)
                - efficiency: Ratio score/costo
        """
        metrics = {
            'total_score': 0,
            'total_cost': 0,
            'total_travel_time': 0,
            'total_visit_time': 0,
            'total_time': 0,
            'places_visited': 0,
            'places_dropped': 0,
            'route_distance': 0,
            'efficiency': 0
        }

        try:
            # Contar lugares disponibles (excluir depot)
            total_available = len(self.locations) - 1

            for i, stop in enumerate(route):
                # Solo contar lugares que no son depot
                if not stop['is_depot']:
                    metrics['total_score'] += stop['score']
                    metrics['total_cost'] += stop['cost']
                    metrics['total_visit_time'] += stop['time_at_location']
                    metrics['places_visited'] += 1

                # Sumar tiempo de viaje
                metrics['total_travel_time'] += stop['travel_time_from_previous']

            # Tiempo total
            metrics['total_time'] = metrics['total_travel_time'] + metrics['total_visit_time']

            # Lugares no visitados
            metrics['places_dropped'] = total_available - metrics['places_visited']

            # Eficiencia (score por unidad de costo)
            if metrics['total_cost'] > 0:
                metrics['efficiency'] = round(metrics['total_score'] / metrics['total_cost'], 2)

            if self.debug:
                print(f"[DEBUG] Métricas calculadas: {metrics['places_visited']} lugares, "
                      f"score={metrics['total_score']}, costo=${metrics['total_cost']}")

            return metrics

        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Error calculando métricas: {e}")
            return metrics

    def _validate_solution(
        self,
        route: List[Dict[str, Any]],
        metrics: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Valida que la solución cumple todas las restricciones.

        Args:
            route: Ruta con horarios
            metrics: Métricas calculadas

        Returns:
            dict: Resultados de validación:
                - is_valid: True si pasa todas las validaciones
                - violations: Lista de restricciones violadas
                - warnings: Lista de advertencias
                - checks: Detalles de cada validación
        """
        validation = {
            'is_valid': True,
            'violations': [],
            'warnings': [],
            'checks': {}
        }

        try:
            # 1. Validar time windows
            tw_valid, tw_violations = self._validate_time_windows(route)
            validation['checks']['time_windows'] = {
                'valid': tw_valid,
                'violations': tw_violations
            }
            if not tw_valid:
                validation['is_valid'] = False
                validation['violations'].extend(tw_violations)

            # 2. Validar presupuesto
            budget = self.preferences.get('budget_total', float('inf'))
            budget_valid = metrics['total_cost'] <= budget
            validation['checks']['budget'] = {
                'valid': budget_valid,
                'limit': budget,
                'actual': metrics['total_cost'],
                'remaining': budget - metrics['total_cost']
            }
            if not budget_valid:
                validation['is_valid'] = False
                validation['violations'].append(
                    f"Presupuesto excedido: ${metrics['total_cost']} > ${budget}"
                )

            # 3. Validar número de visitas
            min_visits = self.preferences.get('min_visits', 0)
            max_visits = self.preferences.get('max_visits', float('inf'))
            visits_valid = min_visits <= metrics['places_visited'] <= max_visits
            validation['checks']['visit_count'] = {
                'valid': visits_valid,
                'min': min_visits,
                'max': max_visits,
                'actual': metrics['places_visited']
            }
            if not visits_valid:
                validation['is_valid'] = False
                validation['violations'].append(
                    f"Número de visitas fuera de rango: {metrics['places_visited']} "
                    f"no está entre {min_visits} y {max_visits}"
                )

            # 4. Validar coherencia de horarios
            schedule_valid, schedule_issues = self._validate_schedule_coherence(route)
            validation['checks']['schedule_coherence'] = {
                'valid': schedule_valid,
                'issues': schedule_issues
            }
            if not schedule_valid:
                validation['is_valid'] = False
                validation['violations'].extend(schedule_issues)

            # 5. Validar ventana de tiempo global
            global_tw_valid, global_tw_issue = self._validate_global_time_window(route)
            validation['checks']['global_time_window'] = {
                'valid': global_tw_valid,
                'issue': global_tw_issue
            }
            if not global_tw_valid:
                validation['is_valid'] = False
                validation['violations'].append(global_tw_issue)

            # 6. Advertencias (no invalidan la solución)
            warnings = self._generate_warnings(route, metrics)
            validation['warnings'] = warnings

            if self.debug:
                status = "✅ VÁLIDA" if validation['is_valid'] else "❌ INVÁLIDA"
                print(f"[DEBUG] Validación: {status}")
                if validation['violations']:
                    print(f"[DEBUG] Violaciones: {validation['violations']}")

            return validation

        except Exception as e:
            if self.debug:
                print(f"[DEBUG] Error validando solución: {e}")
            validation['is_valid'] = False
            validation['violations'].append(f"Error en validación: {e}")
            return validation

    def _validate_time_windows(
        self,
        route: List[Dict[str, Any]]
    ) -> Tuple[bool, List[str]]:
        """
        Valida que cada lugar se visita dentro de su time window.

        Returns:
            tuple: (is_valid, list of violations)
        """
        violations = []

        for stop in route:
            if stop['is_depot']:
                continue

            node = stop['node']
            location = self.locations[node]

            # Obtener time window del lugar
            opening_time = location.get('opening_time')
            closing_time = location.get('closing_time')

            if not opening_time or not closing_time:
                continue  # No hay time window definida

            arrival = stop['arrival_time']
            departure = stop['departure_time']

            # Validar que llegamos después de la apertura
            if self._compare_times(arrival, opening_time) < 0:
                violations.append(
                    f"{stop['name']}: llegada {arrival} antes de apertura {opening_time}"
                )

            # Validar que salimos antes del cierre
            if self._compare_times(departure, closing_time) > 0:
                violations.append(
                    f"{stop['name']}: salida {departure} después de cierre {closing_time}"
                )

        return len(violations) == 0, violations

    def _validate_schedule_coherence(
        self,
        route: List[Dict[str, Any]]
    ) -> Tuple[bool, List[str]]:
        """
        Valida que los horarios son coherentes (cada salida < siguiente llegada).

        Returns:
            tuple: (is_valid, list of issues)
        """
        issues = []

        for i in range(len(route) - 1):
            current_stop = route[i]
            next_stop = route[i + 1]

            departure = current_stop['departure_time']
            next_arrival = next_stop['arrival_time']

            if self._compare_times(departure, next_arrival) > 0:
                issues.append(
                    f"Incoherencia: salida de {current_stop['name']} ({departure}) "
                    f"después de llegada a {next_stop['name']} ({next_arrival})"
                )

        return len(issues) == 0, issues

    def _validate_global_time_window(
        self,
        route: List[Dict[str, Any]]
    ) -> Tuple[bool, Optional[str]]:
        """
        Valida que toda la ruta cabe en la ventana de tiempo global.

        Returns:
            tuple: (is_valid, issue_description or None)
        """
        start_time = self.preferences.get('start_time', '09:00')
        end_time = self.preferences.get('end_time', '18:00')

        if len(route) < 2:
            return True, None

        first_departure = route[0]['departure_time']
        last_arrival = route[-1]['arrival_time']

        # Validar inicio
        if self._compare_times(first_departure, start_time) < 0:
            return False, f"Inicio de ruta {first_departure} antes de tiempo permitido {start_time}"

        # Validar fin
        if self._compare_times(last_arrival, end_time) > 0:
            return False, f"Fin de ruta {last_arrival} después de tiempo permitido {end_time}"

        return True, None

    def _generate_warnings(
        self,
        route: List[Dict[str, Any]],
        metrics: Dict[str, Any]
    ) -> List[str]:
        """
        Genera advertencias que no invalidan la solución pero son útiles.

        Returns:
            list: Lista de advertencias
        """
        warnings = []

        # Advertencia de bajo score
        if metrics['total_score'] < 100:
            warnings.append(f"Score total bajo: {metrics['total_score']}")

        # Advertencia de muchos lugares no visitados
        if metrics['places_dropped'] > 5:
            warnings.append(
                f"Muchos lugares no visitados: {metrics['places_dropped']}"
            )

        # Advertencia de baja eficiencia
        if metrics['efficiency'] < 1.0 and metrics['total_cost'] > 0:
            warnings.append(
                f"Baja eficiencia: {metrics['efficiency']} score/costo"
            )

        # Advertencia de tiempo de viaje alto
        if metrics['total_time'] > 0:
            travel_percentage = (metrics['total_travel_time'] / metrics['total_time']) * 100
            if travel_percentage > 40:
                warnings.append(
                    f"Alto porcentaje de tiempo viajando: {travel_percentage:.1f}%"
                )

        return warnings

    # ========================================================================
    # Utilidades de Tiempo
    # ========================================================================

    def _time_string_to_seconds(self, time_str: str) -> int:
        """
        Convierte tiempo HH:MM a segundos desde medianoche.

        Args:
            time_str: Tiempo en formato "HH:MM"

        Returns:
            int: Segundos desde medianoche
        """
        try:
            hours, minutes = map(int, time_str.split(':'))
            return hours * 3600 + minutes * 60
        except:
            return 0

    def _seconds_to_time_string(self, seconds: int) -> str:
        """
        Convierte segundos desde medianoche a formato HH:MM.

        Args:
            seconds: Segundos desde medianoche

        Returns:
            str: Tiempo en formato "HH:MM"
        """
        # Normalizar a un día (0-86399 segundos)
        seconds = seconds % 86400
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        return f"{hours:02d}:{minutes:02d}"

    def _compare_times(self, time1: str, time2: str) -> int:
        """
        Compara dos tiempos en formato HH:MM.

        Args:
            time1: Primer tiempo
            time2: Segundo tiempo

        Returns:
            int: -1 si time1 < time2, 0 si son iguales, 1 si time1 > time2
        """
        seconds1 = self._time_string_to_seconds(time1)
        seconds2 = self._time_string_to_seconds(time2)

        if seconds1 < seconds2:
            return -1
        elif seconds1 > seconds2:
            return 1
        else:
            return 0

