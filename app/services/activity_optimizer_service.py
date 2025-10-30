"""
Servicio de optimización de actividades existentes.

Este servicio optimiza el orden y horarios de actividades ya seleccionadas
en un itinerario, sin eliminar ninguna actividad (todas son obligatorias).
"""

from typing import Dict, List, Any, Tuple, Optional
import logging
from datetime import datetime

from app.models.activity_payload import ActivityOptimizationPayload
from app.models.activity_response import (
    ActivityOptimizationSuccessResponse,
    ActivityOptimizationErrorResponse,
    OptimizedActivityResult,
    ActivityTiming,
    OptimizationSummary,
    TimeStats,
    TravelStats,
    OptimizationInfo,
    OptimizationImprovements,
    ResponseMetadata,
    OptimizationError
)
from app.services.routing.model_builder import RoutingModelBuilder
from app.services.routing.solver_engine import RoutingSolverEngine
from app.services.routing.solution_extractor import SolutionExtractor


logger = logging.getLogger(__name__)


class ActivityOptimizerService:
    """
    Servicio para optimizar el orden y horarios de actividades existentes.

    A diferencia del OptimizerService, este servicio:
    - NO elimina actividades (todas son obligatorias)
    - NO usa disjunctions/penalties
    - Optimiza solo el orden de visita
    - Calcula horarios óptimos
    """

    def __init__(self, mapbox_service=None, debug: bool = True):
        """
        Args:
            mapbox_service: Servicio para obtener matrices de distancia/tiempo
            debug: Activar modo debug con logging detallado
        """
        self.mapbox_service = mapbox_service
        self.debug = debug

    def optimize_activities(
        self,
        payload: ActivityOptimizationPayload
    ) -> Dict[str, Any]:
        """
        Optimiza el orden y horarios de las actividades.

        Args:
            payload: Payload validado con actividades e información del itinerario

        Returns:
            dict: ActivityOptimizationSuccessResponse o ActivityOptimizationErrorResponse
        """
        try:
            if self.debug:
                logger.info("="*60)
                logger.info("🚀 INICIANDO OPTIMIZACIÓN DE ACTIVIDADES")
                logger.info("="*60)
                logger.info(f"Itinerario ID: {payload.itinerary.id}")
                logger.info(f"Actividades: {len(payload.activities)}")
                logger.info(f"Tiempo: {payload.itinerary.time_window.start} - {payload.itinerary.time_window.end}")

            # 1. Preparar datos para OR-Tools
            prepared_data = self._prepare_data(payload)

            # 2. Resolver con OR-Tools
            solution = self._solve_routing_problem(prepared_data, payload)

            if not solution:
                return self._create_error_response(
                    payload,
                    code="NO_SOLUTION_FOUND",
                    message="No se pudo encontrar una solución válida",
                    details="OR-Tools no pudo resolver el problema con las restricciones actuales",
                    suggestions=[
                        "Verificar que todas las actividades tengan horarios compatibles",
                        "Extender la ventana de tiempo del itinerario",
                        "Reducir el número de actividades"
                    ]
                )

            # 3. Extraer ruta optimizada
            optimized_route = self._extract_optimized_route(
                solution,
                prepared_data,
                payload
            )

            # 4. Construir respuesta exitosa
            response = self._create_success_response(
                payload,
                optimized_route,
                solution
            )

            if self.debug:
                logger.info("="*60)
                logger.info("✅ OPTIMIZACIÓN COMPLETADA")
                logger.info(f"Actividades optimizadas: {len(response['optimized_activities'])}")
                logger.info(f"Estado: {response['optimization_info']['solution_status']}")
                logger.info("="*60)

            return response

        except ValueError as e:
            logger.error(f"Error de validación: {e}")
            return self._create_error_response(
                payload,
                code="VALIDATION_ERROR",
                message=str(e),
                details="Error en la validación de datos de entrada",
                suggestions=["Verificar que todos los datos sean correctos y completos"]
            )

        except Exception as e:
            logger.error(f"❌ Error en optimización: {e}", exc_info=True)
            return self._create_error_response(
                payload,
                code="INTERNAL_ERROR",
                message="Error interno en el procesamiento",
                details=str(e),
                suggestions=["Contactar al soporte técnico"]
            )

    def _prepare_data(self, payload: ActivityOptimizationPayload) -> Dict[str, Any]:
        """
        Prepara los datos para OR-Tools desde el payload.

        Returns:
            dict con:
                - locations: Lista de ubicaciones en formato OR-Tools
                - preferences: Configuración para el solver
                - distance_matrix: Matriz de distancias
                - time_matrix: Matriz de tiempos
                - activity_map: Mapeo de índice a activity_id
        """
        if self.debug:
            logger.info("📊 Preparando datos...")

        # Crear lista de ubicaciones
        # IMPORTANTE: Todas las actividades del payload deben ser visitadas
        # El depot (origen) se agrega automáticamente al inicio y al final

        locations = []
        activity_map = {}  # índice -> activity_id

        # 1. Agregar el depot como primer nodo (origen del itinerario)
        depot_location = {
            'name': 'Origen',
            'location': {
                'lat': payload.itinerary.origin.lat,
                'lng': payload.itinerary.origin.lng
            },
            'duration_minutes': 0,  # No se gasta tiempo en el depot
            'cost': 0,
            'rating': 0,
            'score': 0,
            'hours': None,  # Sin restricciones de horario para el depot
            'category': {
                'id': 'depot',
                'name': 'Depot'
            }
        }
        locations.append(depot_location)
        # El depot no tiene activity_id porque no es una actividad real

        if self.debug:
            logger.info(f"✓ Depot agregado en índice 0: ({depot_location['location']['lat']}, {depot_location['location']['lng']})")

        # 2. Agregar todas las actividades del payload
        for idx, activity in enumerate(payload.activities, start=1):
            # Extraer horarios del place_data
            # Aceptar hours si tiene opening_time/closing_time O formato 'regular' de Foursquare
            # Si no los tiene, dejarlo como None para que use toda la ventana del itinerario
            hours_data = None
            if 'hours' in activity.place_data:
                raw_hours = activity.place_data['hours']
                if isinstance(raw_hours, dict):
                    # Opción 1: Tiene opening_time Y closing_time explícitos
                    has_direct_times = 'opening_time' in raw_hours and 'closing_time' in raw_hours

                    # Opción 2: Tiene formato 'regular' de Foursquare
                    has_regular_format = ('regular' in raw_hours and
                                         isinstance(raw_hours['regular'], list) and
                                         len(raw_hours['regular']) > 0)

                    if has_direct_times or has_regular_format:
                        hours_data = raw_hours
                        if self.debug and has_regular_format:
                            logger.info(f"   ✓ Horarios Foursquare detectados para {activity.name}: {raw_hours.get('display', 'N/A')}")
                    else:
                        # Si tiene solo 'display' u otros campos sin tiempos parseables,
                        # NO pasar hours - el solver usará toda la ventana del itinerario
                        if self.debug:
                            logger.info(f"   ℹ️ Sin horarios parseables para {activity.name}, usando ventana completa del itinerario")

            # Validar y ajustar duración: mínimo 15 minutos
            duration = max(15, activity.estimated_duration)

            location_data = {
                'name': activity.name,
                'location': {
                    'lat': activity.location.lat,
                    'lng': activity.location.lng
                },
                'duration_minutes': duration,
                'cost': activity.estimated_cost,
                'rating': activity.rating or 5.0,
                'score': (activity.rating or 5.0) * 10,  # Convertir rating 0-10 a score 0-100
                'hours': hours_data,
                'category': {
                    'id': activity.category.id,
                    'name': activity.category.name
                }
            }

            locations.append(location_data)
            activity_map[idx] = activity.id

            # Log ajustes de duración si hubo cambios
            if self.debug and activity.estimated_duration != duration:
                logger.warning(f"   ⚠️ Duración ajustada de {activity.estimated_duration} a {duration} min (mínimo 15 min)")

            if self.debug:
                # Log detallado de horarios
                hours_info = "Sin horarios específicos"
                if hours_data:
                    if 'display' in hours_data:
                        hours_info = f"Display: {hours_data['display']}"
                    elif 'opening_time' in hours_data and 'closing_time' in hours_data:
                        hours_info = f"{hours_data['opening_time']} - {hours_data['closing_time']}"
                    else:
                        hours_info = f"Parcial: {hours_data}"

                logger.info(f"✓ Actividad {idx}: {activity.name} (ID: {activity.id})")
                logger.info(f"   → Horarios: {hours_info}")
                logger.info(f"   → Ubicación: ({activity.location.lat}, {activity.location.lng})")
                logger.info(f"   → Duración: {activity.estimated_duration} min")
                logger.info(f"   → Costo: ${activity.estimated_cost}")
                logger.info(f"   → Rating: {activity.rating}")

        if self.debug:
            logger.info(f"📍 Total de ubicaciones: {len(locations)} (1 depot + {len(payload.activities)} actividades)")
            logger.info(f"📋 Activity map creado:")
            for idx, act_id in activity_map.items():
                logger.info(f"   Índice {idx} → Activity ID {act_id} ({locations[idx]['name']})")

        # 3. Preparar preferencias para OR-Tools
        # IMPORTANTE: min_visits y max_visits deben ser iguales al número de actividades
        # para forzar que TODAS sean visitadas
        num_activities = len(payload.activities)

        preferences = {
            'depot': 0,  # El depot es el índice 0
            'start_time': payload.itinerary.time_window.start,
            'end_time': payload.itinerary.time_window.end,
            'budget_total': float(payload.itinerary.budget.total),
            'min_visits': num_activities,  # TODAS las actividades son obligatorias
            'max_visits': num_activities,  # No se puede visitar más ni menos
            'debug': self.debug,
            'penalty_multiplier': 100000,  # Penalización muy alta para no visitar lugares (aunque no debería usarse)
            'time_matrix': None,  # IMPORTANTE: No pasar time_matrix aquí para evitar configuración duplicada
            'penalties_enabled': False,  # NO agregar penalties en model_builder (lo hace solver_engine)
        }

        if self.debug:
            logger.info(f"⚙️ Configuración del solver:")
            logger.info(f"   - Depot: índice 0")
            logger.info(f"   - Visitas requeridas: {num_activities} (TODAS obligatorias)")
            logger.info(f"   - Ventana de tiempo: {preferences['start_time']} - {preferences['end_time']}")
            logger.info(f"   - Presupuesto: ${preferences['budget_total']}")

        # 4. Obtener matrices de distancia y tiempo
        mapbox_locations = [
            {'lat': loc['location']['lat'], 'lng': loc['location']['lng']}
            for loc in locations
        ]

        distance_matrix = None
        time_matrix = None

        if self.mapbox_service:
            try:
                if self.debug:
                    logger.info("🌍 Obteniendo matrices de Mapbox...")

                matrix_response = self.mapbox_service.get_full_distance_matrix(
                    mapbox_locations,
                    profile='driving'
                )

                if 'durations' in matrix_response:
                    # Convertir a segundos enteros
                    time_matrix = [
                        [int(duration) for duration in row]
                        for row in matrix_response['durations']
                    ]
                    if self.debug:
                        logger.info(f"✓ Matriz de tiempos: {len(time_matrix)}x{len(time_matrix[0])}")

                if 'distances' in matrix_response:
                    # Convertir a metros enteros
                    distance_matrix = [
                        [int(distance) for distance in row]
                        for row in matrix_response['distances']
                    ]
                    if self.debug:
                        logger.info(f"✓ Matriz de distancias: {len(distance_matrix)}x{len(distance_matrix[0])}")

            except Exception as e:
                logger.error(f"❌ Error al obtener matrices: {e}")
                # Continuamos con matrices fallback

        # Fallback: Generar matrices simples si no hay Mapbox
        if not time_matrix:
            if self.debug:
                logger.warning("⚠️ Generando matriz de tiempos simple")
            time_matrix = self._generate_simple_time_matrix(mapbox_locations)

        if not distance_matrix:
            if self.debug:
                logger.warning("⚠️ Usando matriz de tiempos como distancias")
            distance_matrix = time_matrix

        preferences['time_matrix'] = time_matrix
        preferences['distance_matrix'] = distance_matrix

        return {
            'locations': locations,
            'preferences': preferences,
            'distance_matrix': distance_matrix,
            'time_matrix': time_matrix,
            'activity_map': activity_map,
            'num_activities': num_activities
        }

    def _generate_simple_time_matrix(self, locations: List[Dict]) -> List[List[int]]:
        """
        Genera una matriz de tiempos simple basada en distancia euclidiana.

        Args:
            locations: Lista de ubicaciones con lat/lng

        Returns:
            Matriz de tiempos en segundos
        """
        import math

        n = len(locations)
        matrix = [[0] * n for _ in range(n)]

        for i in range(n):
            for j in range(n):
                if i != j:
                    # Calcular distancia euclidiana
                    lat1, lng1 = locations[i]['lat'], locations[i]['lng']
                    lat2, lng2 = locations[j]['lat'], locations[j]['lng']

                    # Aproximación simple: 1 grado ≈ 111 km
                    dlat = (lat2 - lat1) * 111000  # metros
                    dlng = (lng2 - lng1) * 111000 * math.cos(math.radians(lat1))  # metros

                    distance = math.sqrt(dlat**2 + dlng**2)

                    # Asumir velocidad promedio de 30 km/h en ciudad
                    time_seconds = int(distance / 30000 * 3600)
                    matrix[i][j] = time_seconds

        return matrix

    def _solve_routing_problem(
        self,
        data: Dict[str, Any],
        payload: ActivityOptimizationPayload
    ) -> Optional[Dict[str, Any]]:
        """
        Resuelve el problema de ruteo con OR-Tools.

        Returns:
            dict con la solución o None si no hay solución
        """
        try:
            if self.debug:
                logger.info("🔧 Construyendo modelo OR-Tools...")

            # Crear preferences para model_builder SIN min_visits ni max_visits
            # Esto evita que model_builder agregue dimensiones automáticamente
            # El solver_engine las agregará manualmente
            model_builder_prefs = {
                'depot': data['preferences']['depot'],
                'start_time': data['preferences']['start_time'],
                'end_time': data['preferences']['end_time'],
                'budget_total': data['preferences']['budget_total'],
                'debug': data['preferences']['debug'],
                'penalties_enabled': False,  # NO agregar penalties en model_builder
                # NO incluir min_visits ni max_visits para evitar auto-configuración
            }

            # Construir modelo
            # IMPORTANTE: NO pasar time_matrix al model_builder para evitar que
            # agregue la dimensión de tiempo automáticamente (línea 125-126 de model_builder.py)
            # El solver_engine la agregará manualmente con la configuración correcta
            model_builder = RoutingModelBuilder(
                locations_data=data['locations'],
                distance_matrix=data['distance_matrix'],
                time_matrix=None,  # NO pasar time_matrix para evitar auto-configuración
                preferences=model_builder_prefs  # Usar preferences simplificadas
            )

            manager, routing, transit_idx = model_builder.build()

            if self.debug:
                logger.info("✓ Modelo construido exitosamente")

            # Configurar y resolver
            # IMPORTANTE: use_disjunctions=False - todas las actividades son obligatorias
            solver_engine = RoutingSolverEngine(
                manager=manager,
                routing=routing,
                locations=data['locations'],
                preferences=data['preferences'],
                use_disjunctions=False  # No hacer actividades opcionales
            )

            assignment = solver_engine.configure_and_solve()

            if not assignment:
                if self.debug:
                    logger.warning("⚠️ No se encontró solución")
                return None

            # Extraer la solución usando SolutionExtractor
            if self.debug:
                logger.info("📊 Extrayendo solución con SolutionExtractor...")

            extractor = SolutionExtractor(
                manager=manager,
                routing=routing,
                solution=assignment,
                locations=data['locations'],
                time_matrix=data['time_matrix'],
                preferences=data['preferences']
            )

            solution_dict = extractor.extract()

            if not solution_dict:
                if self.debug:
                    logger.warning("⚠️ No se pudo extraer la solución")
                return None

            # Agregar información adicional del solver
            solution_dict['objective_value'] = assignment.ObjectiveValue() if hasattr(assignment, 'ObjectiveValue') else 0
            solution_dict['time_matrix'] = data['time_matrix']
            solution_dict['distance_matrix'] = data['distance_matrix']

            if self.debug:
                logger.info(f"✓ Solución extraída exitosamente: {len(solution_dict.get('route', []))} paradas")

            return solution_dict

        except Exception as e:
            logger.error(f"Error al resolver: {e}", exc_info=True)
            return None

    def _extract_optimized_route(
        self,
        solution: Dict[str, Any],
        data: Dict[str, Any],
        payload: ActivityOptimizationPayload
    ) -> List[Dict[str, Any]]:
        """
        Extrae la ruta optimizada de la solución de OR-Tools.

        Returns:
            Lista de diccionarios con información de cada actividad en la ruta
        """
        route = solution.get('route', [])
        activity_map = data['activity_map']

        optimized_route = []

        if self.debug:
            logger.info(f"🔍 Extrayendo ruta optimizada de {len(route)} paradas")

        for i, step in enumerate(route):
            node_index = step.get('node')

            if self.debug:
                logger.info(f"   Parada {i}: nodo {node_index}, is_depot={step.get('is_depot', False)}")

            # Saltar el depot en las paradas intermedias
            # Solo queremos las actividades reales
            if node_index == 0:
                if self.debug:
                    logger.info(f"      → Depot (inicio/fin), saltando")
                continue

            # Verificar que el nodo tenga una actividad asociada
            if node_index not in activity_map:
                if self.debug:
                    logger.warning(f"      → Nodo {node_index} no tiene actividad asociada, saltando")
                continue

            activity_id = activity_map[node_index]

            optimized_route.append({
                'activity_id': activity_id,
                'sequence': len(optimized_route) + 1,  # Secuencia basada en orden de visita
                'arrival_time': step.get('arrival_time'),
                'departure_time': step.get('departure_time'),
                'duration_minutes': step.get('time_at_location', 0),
                'travel_time_from_previous': step.get('travel_time_from_previous', 0),
                'travel_distance_from_previous': 0,  # Se calculará después con matriz
                'is_depot': False,
                'node_index': node_index
            })

            if self.debug:
                logger.info(f"      → Actividad {activity_id}: {step.get('arrival_time')} - {step.get('departure_time')}")

        # Calcular distancias de viaje usando la matriz de distancias
        distance_matrix = data['distance_matrix']
        route_nodes = [step.get('node') for step in route]

        for i, optimized_step in enumerate(optimized_route):
            node_index = optimized_step['node_index']

            # Encontrar el nodo anterior en la ruta original
            route_position = route_nodes.index(node_index)

            if route_position > 0:
                prev_node = route_nodes[route_position - 1]
                curr_node = node_index

                if prev_node < len(distance_matrix) and curr_node < len(distance_matrix[0]):
                    optimized_step['travel_distance_from_previous'] = distance_matrix[prev_node][curr_node]

        if self.debug:
            logger.info(f"✓ Ruta extraída: {len(optimized_route)} actividades")

            # Verificar qué actividades NO fueron visitadas
            visited_nodes = set(step['node_index'] for step in optimized_route)
            all_activity_nodes = set(activity_map.keys())
            missing_nodes = all_activity_nodes - visited_nodes

            if missing_nodes:
                logger.error(f"❌ ACTIVIDADES NO VISITADAS:")
                for missing_node in sorted(missing_nodes):
                    activity_id = activity_map[missing_node]
                    activity_name = data['locations'][missing_node]['name']
                    logger.error(f"   → Nodo {missing_node}: {activity_name} (Activity ID: {activity_id})")
                    logger.error(f"      Horarios: {data['locations'][missing_node].get('hours', 'N/A')}")
                    logger.error(f"      Costo: ${data['locations'][missing_node].get('cost', 0)}")
            else:
                logger.info(f"✅ TODAS las actividades fueron visitadas correctamente")

        return optimized_route

    def _create_success_response(
        self,
        payload: ActivityOptimizationPayload,
        optimized_route: List[Dict[str, Any]],
        solution: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Crea la respuesta exitosa en el formato esperado.
        """
        # Crear lista de actividades optimizadas
        optimized_activities = []

        for step in optimized_route:
            optimized_activities.append({
                'id': step['activity_id'],
                'sequence': step['sequence'],
                'timing': {
                    'start_time': step['arrival_time'],
                    'end_time': step['departure_time'],
                    'duration_minutes': step['duration_minutes'],
                    'travel_time_from_previous': step['travel_time_from_previous'],
                    'travel_distance_from_previous': step['travel_distance_from_previous']
                }
            })

        # Calcular estadísticas
        metrics = solution.get('metrics', {})

        time_stats = {
            'first_start': optimized_route[0]['arrival_time'] if optimized_route else "00:00",
            'last_end': optimized_route[-1]['departure_time'] if optimized_route else "00:00",
            'total_duration_minutes': metrics.get('total_time', 0),
            'total_visit_time_minutes': metrics.get('total_visit_time', 0),
            'total_travel_time_minutes': metrics.get('total_travel_time', 0),
            'time_utilization': min(100.0, (metrics.get('total_time', 0) / payload.itinerary.time_window.total_minutes) * 100) if payload.itinerary.time_window.total_minutes > 0 else 0
        }

        # Calcular estadísticas de viaje
        travel_times = [step['travel_time_from_previous'] for step in optimized_route if step['travel_time_from_previous'] > 0]
        total_distance = sum(step['travel_distance_from_previous'] for step in optimized_route)

        travel_stats = {
            'total_distance_meters': total_distance,
            'average_travel_time_minutes': sum(travel_times) / len(travel_times) if travel_times else 0,
            'max_travel_time_minutes': max(travel_times) if travel_times else 0
        }

        # Información de optimización
        optimization_info = {
            'solution_status': solution.get('status', 'UNKNOWN'),
            'objective_value': solution.get('objective_value', 0),
            'solve_time_seconds': solution.get('solve_time', 0),
            'algorithm': 'GUIDED_LOCAL_SEARCH',
            'improvements': {
                'travel_time_reduction': 0.0,  # TODO: Calcular vs orden original
                'time_utilization_improvement': 0.0
            }
        }

        # Metadata
        metadata = {
            'generated_at': datetime.utcnow().isoformat() + 'Z',
            'processor': 'RouteRite Optimizer',
            'optimization_model': 'OR-Tools TSP'
        }

        # Verificar validación de la solución
        validation = solution.get('validation', {})
        is_valid = validation.get('is_valid', False)

        if self.debug:
            logger.info(f"📦 Respuesta generada:")
            logger.info(f"   - Actividades: {len(optimized_activities)}")
            logger.info(f"   - Tiempo total: {time_stats['total_duration_minutes']} min")
            logger.info(f"   - Distancia total: {travel_stats['total_distance_meters']} m")
            logger.info(f"   - Validación: {'✅ VÁLIDA' if is_valid else '❌ INVÁLIDA'}")

        response = {
            'success': is_valid,  # CAMBIO: basado en validación, no siempre True
            'request_id': payload.metadata.request_id,
            'itinerary_id': payload.itinerary.id,
            'optimized_activities': optimized_activities,
            'summary': {
                'activities_count': len(optimized_activities),
                'time_stats': time_stats,
                'travel_stats': travel_stats
            },
            'optimization_info': optimization_info,
            'metadata': metadata
        }

        # Si la validación falló, incluir detalles del error
        if not is_valid:
            violations = validation.get('violations', [])
            response['error'] = {
                'code': 'VALIDATION_FAILED',
                'message': 'La solución generada no cumple con todas las restricciones',
                'details': '; '.join(violations) if violations else 'Violaciones de restricciones detectadas',
                'suggestions': [
                    'Revisar las duraciones de las actividades',
                    'Verificar que la ventana de tiempo sea suficiente',
                    'Considerar reducir el número de actividades'
                ]
            }

        return response

    def _create_error_response(
        self,
        payload: ActivityOptimizationPayload,
        code: str,
        message: str,
        details: str,
        suggestions: List[str]
    ) -> Dict[str, Any]:
        """
        Crea una respuesta de error en el formato esperado.
        """
        return {
            'success': False,
            'request_id': payload.metadata.request_id,
            'itinerary_id': payload.itinerary.id,
            'error': {
                'code': code,
                'message': message,
                'details': details,
                'suggestions': suggestions
            }
        }
