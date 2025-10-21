"""
Manejo de casos sin solución y estrategias de fallback.

Este módulo es responsable de:
- Diagnosticar por qué no se encuentra solución
- Sugerir relajaciones de restricciones
- Generar soluciones alternativas usando algoritmo greedy
- Proporcionar feedback útil al usuario
"""

from typing import Dict, List, Optional, Any, Tuple
import copy


class FallbackHandler:
    """
    Maneja casos donde no se encuentra solución factible.

    Proporciona diagnóstico, sugerencias y soluciones alternativas
    cuando el solver de OR-Tools no encuentra una ruta óptima.
    """

    def __init__(
        self,
        locations: List[dict],
        preferences: dict,
        distance_matrix: Optional[List[List[int]]] = None,
        time_matrix: Optional[List[List[int]]] = None,
        debug: bool = False
    ):
        """
        Args:
            locations: Lista de ubicaciones con metadata
            preferences: Preferencias del usuario (presupuesto, time windows, etc)
            distance_matrix: Matriz de distancias (metros)
            time_matrix: Matriz de tiempos (segundos)
            debug: Activar mensajes de debug
        """
        self.locations = locations
        self.preferences = preferences
        self.distance_matrix = distance_matrix or []
        self.time_matrix = time_matrix or []
        self.debug = debug

        # Configuración
        self.depot = int(preferences.get('depot', 0))

    def diagnose_and_suggest(self) -> Dict[str, Any]:
        """
        Diagnostica problemas y sugiere soluciones.

        Analiza las restricciones y datos para determinar por qué
        no se encontró una solución factible.

        Returns:
            dict: {
                'diagnosis': str,  # Mensaje descriptivo del problema
                'issues': list,    # Lista de problemas identificados
                'suggestions': list,  # Sugerencias de cómo resolverlos
                'relaxation_options': list,  # Opciones de relajación
                'severity': str    # 'critical', 'high', 'medium', 'low'
            }
        """
        if self.debug:
            print("[DEBUG] Diagnosticando problema...")

        issues = []
        suggestions = []
        severity = 'low'

        # 1. Verificar time windows muy restrictivos
        tw_issue, tw_details = self._check_tight_time_windows()
        if tw_issue:
            issues.append({
                'type': 'time_windows_too_tight',
                'description': 'Ventana de tiempo demasiado restrictiva',
                'details': tw_details
            })
            suggestions.append('Ampliar horarios de inicio/fin del itinerario')
            severity = 'high'

        # 2. Verificar presupuesto insuficiente
        budget_issue, budget_details = self._check_budget_too_low()
        if budget_issue:
            issues.append({
                'type': 'budget_insufficient',
                'description': 'Presupuesto insuficiente para visitar lugares',
                'details': budget_details
            })
            suggestions.append('Aumentar presupuesto o seleccionar lugares más económicos')
            severity = 'critical' if severity != 'critical' else 'critical'

        # 3. Verificar lugares muy distantes
        distance_issue, distance_details = self._check_distances_too_large()
        if distance_issue:
            issues.append({
                'type': 'locations_too_far',
                'description': 'Lugares demasiado distantes',
                'details': distance_details
            })
            suggestions.append('Reducir el área de búsqueda o aumentar tiempo disponible')
            if severity == 'low':
                severity = 'medium'

        # 4. Verificar conflictos de horarios
        conflict_issue, conflicting_locations = self._check_schedule_conflicts()
        if conflict_issue:
            issues.append({
                'type': 'schedule_conflicts',
                'description': 'Horarios de lugares incompatibles',
                'details': conflicting_locations
            })
            suggestions.append(
                f'Lugares con horarios incompatibles: {", ".join(conflicting_locations)}'
            )
            if severity == 'low':
                severity = 'medium'

        # 5. Verificar número de lugares vs tiempo disponible
        capacity_issue, capacity_details = self._check_capacity_mismatch()
        if capacity_issue:
            issues.append({
                'type': 'capacity_mismatch',
                'description': 'Demasiados lugares para el tiempo disponible',
                'details': capacity_details
            })
            suggestions.append('Reducir número de lugares a visitar')
            if severity == 'low':
                severity = 'medium'

        # Generar mensaje de diagnóstico
        diagnosis = self._generate_diagnosis_message(issues, severity)

        # Generar opciones de relajación
        relaxation_options = self._suggest_relaxations(issues)

        if self.debug:
            print(f"[DEBUG] Diagnóstico: {len(issues)} problemas encontrados")
            print(f"[DEBUG] Severidad: {severity}")

        return {
            'diagnosis': diagnosis,
            'issues': issues,
            'suggestions': suggestions,
            'relaxation_options': relaxation_options,
            'severity': severity
        }

    def apply_relaxation(self, relaxation_type: str, intensity: int = 1) -> dict:
        """
        Aplica una relajación de restricciones.

        Args:
            relaxation_type: Tipo de relajación a aplicar
            intensity: Intensidad de la relajación (1-3)

        Returns:
            dict: Nuevas preferencias con restricciones relajadas
        """
        relaxed_preferences = copy.deepcopy(self.preferences)

        if relaxation_type == 'increase_time_window':
            # Ampliar ventana de tiempo
            increment = intensity * 3600  # 1 hora por nivel
            if 'end_time' in relaxed_preferences:
                end_time = self._time_string_to_seconds(relaxed_preferences['end_time'])
                new_end = end_time + increment
                relaxed_preferences['end_time'] = self._seconds_to_time_string(new_end)

                if self.debug:
                    print(f"[DEBUG] Time window extendido: {relaxed_preferences['end_time']}")

        elif relaxation_type == 'increase_budget':
            # Aumentar presupuesto
            multiplier = 1.0 + (0.15 * intensity)  # 15% por nivel
            if 'budget' in relaxed_preferences:
                relaxed_preferences['budget_total'] *= multiplier

                if self.debug:
                    print(f"[DEBUG] Presupuesto aumentado: ${relaxed_preferences['budget']:.0f}")

        elif relaxation_type == 'reduce_places':
            # Reducir número de lugares a visitar
            if 'max_visits' in relaxed_preferences:
                relaxed_preferences['max_visits'] = max(
                    1,
                    relaxed_preferences['max_visits'] - intensity
                )

                if self.debug:
                    print(f"[DEBUG] Lugares reducidos a: {relaxed_preferences['max_visits']}")

        elif relaxation_type == 'ignore_time_windows':
            # Desactivar time windows locales
            relaxed_preferences['ignore_location_hours'] = True

            if self.debug:
                print("[DEBUG] Time windows locales desactivados")

        elif relaxation_type == 'increase_penalties':
            # Aumentar penalizaciones para permitir nodos opcionales
            penalty_multiplier = relaxed_preferences.get('penalty_multiplier', 5000)
            relaxed_preferences['penalty_multiplier'] = penalty_multiplier * (1 + intensity * 0.5)

            if self.debug:
                print(f"[DEBUG] Penalizaciones aumentadas: {relaxed_preferences['penalty_multiplier']}")

        return relaxed_preferences

    def generate_greedy_fallback(self) -> Dict[str, Any]:
        """
        Genera un itinerario simple usando algoritmo greedy.

        Estrategia:
        1. Ordenar lugares por score descendente
        2. Agregar lugares uno por uno verificando restricciones
        3. Parar cuando ya no se pueda agregar más

        Returns:
            dict: Solución greedy con ruta, métricas y validación
        """
        if self.debug:
            print("[DEBUG] Generando solución greedy de fallback...")

        # Inicializar
        route = [self.depot]  # Comenzar en depot
        visited_nodes = {self.depot}
        current_time = self._time_string_to_seconds(
            self.preferences.get('start_time', '09:00')
        )
        current_budget = 0
        max_time = self._time_string_to_seconds(
            self.preferences.get('end_time', '18:00')
        )
        budget_limit = self.preferences.get('budget_total', float('inf'))

        # Candidatos ordenados por score (excluir depot)
        candidates = [
            (i, loc) for i, loc in enumerate(self.locations)
            if i != self.depot
        ]
        candidates.sort(key=lambda x: x[1].get('score', 0), reverse=True)

        if self.debug:
            print(f"[DEBUG] {len(candidates)} candidatos disponibles")

        # Agregar lugares greedily
        for node_idx, location in candidates:
            # Verificar si podemos agregar este lugar
            can_add, reason = self._can_add_to_route(
                route, node_idx, location,
                current_time, current_budget,
                max_time, budget_limit
            )

            if can_add:
                route.append(node_idx)
                visited_nodes.add(node_idx)

                # Actualizar tiempo acumulado
                if len(route) > 1:
                    prev_node = route[-2]
                    travel_time = self.time_matrix[prev_node][node_idx] if self.time_matrix else 0
                    current_time += travel_time

                # Tiempo en el lugar
                duration = location.get('duration_minutes', 0) * 60
                current_time += duration

                # Actualizar presupuesto
                current_budget += location.get('estimated_cost', location.get('cost', 0))

                if self.debug:
                    print(f"[DEBUG] Agregado: {location.get('name', f'Node {node_idx}')}")
            else:
                if self.debug:
                    print(f"[DEBUG] Rechazado {location.get('name', f'Node {node_idx}')}: {reason}")

        # Regresar al depot
        if len(route) > 1:
            last_node = route[-1]
            if self.time_matrix and last_node < len(self.time_matrix) and self.depot < len(self.time_matrix[last_node]):
                travel_time = self.time_matrix[last_node][self.depot]
                current_time += travel_time

        route.append(self.depot)

        # Construir solución completa
        solution = self._build_greedy_solution(route, current_time, current_budget)

        if self.debug:
            print(f"[DEBUG] Solución greedy: {len(route)-2} lugares visitados")

        return solution

    # ========================================================================
    # Métodos de Diagnóstico
    # ========================================================================

    def _check_tight_time_windows(self) -> Tuple[bool, Dict[str, Any]]:
        """Verifica si la ventana de tiempo es muy restrictiva."""
        start_time = self.preferences.get('start_time', '09:00')
        end_time = self.preferences.get('end_time', '18:00')

        start_seconds = self._time_string_to_seconds(start_time)
        end_seconds = self._time_string_to_seconds(end_time)
        available_time = (end_seconds - start_seconds) / 60  # en minutos

        # Calcular tiempo mínimo necesario
        total_visit_time = sum(
            loc.get('duration_minutes', 0)
            for loc in self.locations
            if self.locations.index(loc) != self.depot
        )

        # Estimar tiempo de viaje mínimo
        min_travel_time = 0
        if self.time_matrix and len(self.locations) > 1:
            # Tiempo promedio desde depot a los lugares
            depot_times = [
                self.time_matrix[self.depot][i]
                for i in range(len(self.locations))
                if i != self.depot and i < len(self.time_matrix[self.depot])
            ]
            if depot_times:
                min_travel_time = (sum(depot_times) / len(depot_times)) / 60  # promedio en minutos

        min_required = total_visit_time + min_travel_time

        is_tight = available_time < min_required * 0.5

        details = {
            'available_minutes': available_time,
            'estimated_required': min_required,
            'ratio': available_time / min_required if min_required > 0 else float('inf')
        }

        return is_tight, details

    def _check_budget_too_low(self) -> Tuple[bool, Dict[str, Any]]:
        """Verifica si el presupuesto es insuficiente."""
        budget = self.preferences.get('budget_total', float('inf'))

        # Calcular costo de los lugares más baratos
        costs = sorted([
            loc.get('estimated_cost', loc.get('cost', 0))
            for loc in self.locations
            if self.locations.index(loc) != self.depot
        ])

        min_visits = self.preferences.get('min_visits', 1)
        cheapest_n = sum(costs[:min_visits]) if costs else 0

        is_insufficient = budget < cheapest_n

        details = {
            'budget': budget,
            'min_cost_for_min_visits': cheapest_n,
            'cheapest_location': min(costs) if costs else 0,
            'average_cost': sum(costs) / len(costs) if costs else 0
        }

        return is_insufficient, details

    def _check_distances_too_large(self) -> Tuple[bool, Dict[str, Any]]:
        """Verifica si los lugares están muy distantes."""
        if not self.time_matrix:
            return False, {}

        # Calcular distancia/tiempo promedio desde depot
        depot_times = []
        for i in range(len(self.locations)):
            if i != self.depot and i < len(self.time_matrix[self.depot]):
                depot_times.append(self.time_matrix[self.depot][i] / 60)  # en minutos

        avg_time = sum(depot_times) / len(depot_times) if depot_times else 0
        max_time = max(depot_times) if depot_times else 0

        # Tiempo disponible
        start_time = self._time_string_to_seconds(self.preferences.get('start_time', '09:00'))
        end_time = self._time_string_to_seconds(self.preferences.get('end_time', '18:00'))
        available_time = (end_time - start_time) / 60

        # Si el tiempo de viaje promedio es más del 30% del tiempo disponible
        is_too_large = avg_time > available_time * 0.3

        details = {
            'average_travel_time': avg_time,
            'max_travel_time': max_time,
            'available_time': available_time,
            'travel_percentage': (avg_time / available_time * 100) if available_time > 0 else 0
        }

        return is_too_large, details

    def _check_schedule_conflicts(self) -> Tuple[bool, List[str]]:
        """Verifica conflictos en horarios de lugares."""
        conflicting = []

        trip_start = self.preferences.get('start_time', '09:00')
        trip_end = self.preferences.get('end_time', '18:00')

        for i, location in enumerate(self.locations):
            if i == self.depot:
                continue

            opening = location.get('opening_time')
            closing = location.get('closing_time')

            if not opening or not closing:
                continue

            # Verificar si el lugar no está abierto durante nuestro viaje
            if (self._compare_times(closing, trip_start) <= 0 or
                self._compare_times(opening, trip_end) >= 0):
                conflicting.append(location.get('name', f'Location {i}'))

        return len(conflicting) > 0, conflicting

    def _check_capacity_mismatch(self) -> Tuple[bool, Dict[str, Any]]:
        """Verifica si hay demasiados lugares para el tiempo disponible."""
        num_locations = len(self.locations) - 1  # Excluir depot
        max_visits = self.preferences.get('max_visits', num_locations)

        # Tiempo disponible
        start_time = self._time_string_to_seconds(self.preferences.get('start_time', '09:00'))
        end_time = self._time_string_to_seconds(self.preferences.get('end_time', '18:00'))
        available_minutes = (end_time - start_time) / 60

        # Tiempo promedio por lugar
        avg_duration = sum(
            loc.get('duration_minutes', 0)
            for loc in self.locations
            if self.locations.index(loc) != self.depot
        ) / num_locations if num_locations > 0 else 0

        # Estimación simple: tiempo disponible / (duración + viaje)
        estimated_capacity = available_minutes / (avg_duration + 30) if avg_duration > 0 else float('inf')

        is_mismatch = max_visits > estimated_capacity * 1.5

        details = {
            'max_visits': max_visits,
            'estimated_capacity': estimated_capacity,
            'num_available_locations': num_locations
        }

        return is_mismatch, details

    def _generate_diagnosis_message(self, issues: List[dict], severity: str) -> str:
        """Genera un mensaje de diagnóstico legible."""
        if not issues:
            return "No se detectaron problemas específicos. Puede ser necesario relajar restricciones generales."

        messages = {
            'critical': "⛔ Problemas críticos detectados:",
            'high': "⚠️ Problemas importantes detectados:",
            'medium': "⚡ Restricciones detectadas:",
            'low': "ℹ️ Posibles mejoras:"
        }

        message = messages.get(severity, "Diagnóstico:")
        message += "\n"

        for issue in issues:
            message += f"\n• {issue['description']}"

        return message

    def _suggest_relaxations(self, issues: List[dict]) -> List[Dict[str, Any]]:
        """Sugiere opciones de relajación basadas en los problemas."""
        relaxations = []

        issue_types = {issue['type'] for issue in issues}

        if 'time_windows_too_tight' in issue_types:
            relaxations.append({
                'type': 'increase_time_window',
                'description': 'Ampliar ventana de tiempo (+1 hora)',
                'intensity': 1
            })

        if 'budget_insufficient' in issue_types:
            relaxations.append({
                'type': 'increase_budget',
                'description': 'Aumentar presupuesto (+15%)',
                'intensity': 1
            })

        if 'capacity_mismatch' in issue_types or 'locations_too_far' in issue_types:
            relaxations.append({
                'type': 'reduce_places',
                'description': 'Reducir número de lugares a visitar (-1 lugar)',
                'intensity': 1
            })

        if 'schedule_conflicts' in issue_types:
            relaxations.append({
                'type': 'ignore_time_windows',
                'description': 'Ignorar horarios de apertura/cierre de lugares',
                'intensity': 1
            })

        # Siempre ofrecer aumentar penalizaciones como última opción
        relaxations.append({
            'type': 'increase_penalties',
            'description': 'Hacer lugares más opcionales (aumentar penalizaciones)',
            'intensity': 1
        })

        return relaxations

    # ========================================================================
    # Métodos Greedy
    # ========================================================================

    def _can_add_to_route(
        self,
        route: List[int],
        node: int,
        location: dict,
        current_time: int,
        current_budget: float,
        max_time: int,
        budget_limit: float
    ) -> Tuple[bool, str]:
        """Verifica si un lugar puede agregarse a la ruta."""
        # Verificar presupuesto
        cost = location.get('estimated_cost', location.get('cost', 0))
        if current_budget + cost > budget_limit:
            return False, "Excede presupuesto"

        # Estimar tiempo necesario
        travel_time = 0
        if self.time_matrix and len(route) > 0:
            last_node = route[-1]
            if last_node < len(self.time_matrix) and node < len(self.time_matrix[last_node]):
                travel_time = self.time_matrix[last_node][node]

        duration = location.get('duration_minutes', 0) * 60
        return_time = 0
        if self.time_matrix and node < len(self.time_matrix):
            return_time = self.time_matrix[node][self.depot]

        total_time_needed = current_time + travel_time + duration + return_time

        if total_time_needed > max_time:
            return False, "Excede tiempo disponible"

        # Verificar time windows del lugar
        opening = location.get('opening_time')
        closing = location.get('closing_time')

        if opening and closing:
            arrival_time = current_time + travel_time
            arrival_str = self._seconds_to_time_string(arrival_time)
            departure_str = self._seconds_to_time_string(arrival_time + duration)

            if self._compare_times(arrival_str, opening) < 0:
                return False, "Llega antes de apertura"

            if self._compare_times(departure_str, closing) > 0:
                return False, "Sale después de cierre"

        return True, ""

    def _build_greedy_solution(
        self,
        route: List[int],
        final_time: int,
        final_budget: float
    ) -> Dict[str, Any]:
        """Construye la solución completa a partir de la ruta greedy."""
        schedule = []
        start_time = self._time_string_to_seconds(
            self.preferences.get('start_time', '09:00')
        )

        cumulative_time = 0

        for i, node in enumerate(route):
            location = self.locations[node]

            # Tiempo de llegada
            arrival_time = start_time + cumulative_time
            arrival_str = self._seconds_to_time_string(arrival_time)

            # Duración
            duration = location.get('duration_minutes', 0) if node != self.depot else 0

            # Tiempo de salida
            departure_time = arrival_time + (duration * 60)
            departure_str = self._seconds_to_time_string(departure_time)

            # Tiempo de viaje
            travel_time = 0
            if i > 0:
                prev_node = route[i-1]
                if self.time_matrix:
                    travel_time = self.time_matrix[prev_node][node]

            schedule.append({
                'index': i,
                'node': node,
                'place_id': location.get('fsq_id', location.get('id', f'node_{node}')),
                'name': location.get('name', f'Location {node}'),
                'arrival_time': arrival_str,
                'departure_time': departure_str,
                'time_at_location': duration,
                'travel_time_from_previous': travel_time // 60,
                'latitude': location.get('location', {}).get('lat', location.get('latitude', 0)),
                'longitude': location.get('location', {}).get('lng', location.get('longitude', 0)),
                'cost': location.get('estimated_cost', location.get('cost', 0)),
                'score': location.get('score', 0),
                'is_depot': node == self.depot
            })

            # Actualizar tiempo acumulado
            cumulative_time += travel_time + (duration * 60)

        # Calcular métricas
        metrics = {
            'total_score': sum(s['score'] for s in schedule if not s['is_depot']),
            'total_cost': final_budget,
            'total_travel_time': sum(s['travel_time_from_previous'] for s in schedule),
            'total_visit_time': sum(s['time_at_location'] for s in schedule if not s['is_depot']),
            'total_time': cumulative_time // 60,
            'places_visited': len([s for s in schedule if not s['is_depot']]),
            'places_dropped': len(self.locations) - 1 - len([s for s in schedule if not s['is_depot']]),
            'efficiency': (sum(s['score'] for s in schedule if not s['is_depot']) / final_budget) if final_budget > 0 else 0
        }

        return {
            'route': schedule,
            'metrics': metrics,
            'validation': {
                'is_valid': True,
                'violations': [],
                'warnings': ['Esta es una solución greedy de fallback, puede no ser óptima'],
                'checks': {}
            },
            'status': 'fallback',
            'method': 'greedy'
        }

    # ========================================================================
    # Utilidades
    # ========================================================================

    def _time_string_to_seconds(self, time_str: str) -> int:
        """Convierte HH:MM a segundos desde medianoche."""
        try:
            hours, minutes = map(int, time_str.split(':'))
            return hours * 3600 + minutes * 60
        except:
            return 0

    def _seconds_to_time_string(self, seconds: int) -> str:
        """Convierte segundos a HH:MM."""
        seconds = seconds % 86400
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        return f"{hours:02d}:{minutes:02d}"

    def _compare_times(self, time1: str, time2: str) -> int:
        """Compara dos tiempos HH:MM. Retorna -1, 0, o 1."""
        s1 = self._time_string_to_seconds(time1)
        s2 = self._time_string_to_seconds(time2)
        return -1 if s1 < s2 else (1 if s1 > s2 else 0)

