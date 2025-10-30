"""
Servicio principal de optimización de itinerarios.

Este módulo orquesta todo el proceso de optimización:
- Preparación de datos (matrices, scores)
- Construcción del modelo OR-Tools
- Resolución con retry logic
- Extracción de soluciones
- Manejo de fallbacks
- Formateo de respuesta
"""

from typing import Dict, List, Optional, Any
import copy
import logging

from app.services.routing.model_builder import RoutingModelBuilder
from app.services.routing.solver_engine import RoutingSolverEngine
from app.services.routing.solution_extractor import SolutionExtractor
from app.services.routing.fallback_handler import FallbackHandler


# Configurar logger
logger = logging.getLogger(__name__)


class OptimizerService:
    """
    Servicio principal de optimización de itinerarios.

    Orquesta todo el flujo desde la preparación de datos hasta
    la generación de la solución final, manejando errores y
    aplicando estrategias de fallback cuando es necesario.
    """

    def __init__(
        self,
        mapbox_service=None,
        scoring_service=None,
        debug: bool = True
    ):
        """
        Args:
            mapbox_service: Servicio para obtener matrices de distancia/tiempo
            scoring_service: Servicio para calcular scores de lugares
            debug: Activar modo debug con logging detallado
        """
        self.mapbox_service = mapbox_service
        self.scoring_service = scoring_service
        self.debug = debug

        # Configuración de retry
        self.max_attempts = 3
        self.relaxation_strategy = 'progressive'  # 'progressive' o 'aggressive'

    def optimize_itinerary(
        self,
        locations: List[dict],
        preferences: dict,
        distance_matrix: Optional[List[List[int]]] = None,
        time_matrix: Optional[List[List[int]]] = None
    ) -> Dict[str, Any]:
        """
        Flujo completo de optimización de itinerario.

        Args:
            locations: Lista de ubicaciones con metadata completa
            preferences: Preferencias del usuario (budget_total, time windows, etc)
            distance_matrix: Matriz de distancias (si ya está disponible)
            time_matrix: Matriz de tiempos (si ya está disponible)

        Returns:
            dict: Solución optimizada con:
                - route: Ruta detallada con horarios
                - metrics: Métricas de la solución
                - validation: Resultados de validación
                - status: 'success', 'fallback', o 'failed'
                - method: 'ortools' o 'greedy'
                - metadata: Información adicional del proceso

        Raises:
            ValueError: Si los datos de entrada son inválidos
            Exception: Si ocurre un error irrecuperable
        """
        # 1. Validar datos de entrada ANTES del try
        # Los ValueError de validación deben propagarse directamente
        self._validate_input(locations, preferences)

        try:
            if self.debug:
                logger.info("="*60)
                logger.info("🚀 INICIANDO OPTIMIZACIÓN DE ITINERARIO")
                logger.info("="*60)
                logger.info(f"Lugares: {len(locations)}")
                logger.info(f"Presupuesto: ${preferences.get('budget_total', 'N/A')}")
                logger.info(f"Tiempo: {preferences.get('start_time', 'N/A')} - {preferences.get('end_time', 'N/A')}")

            # 2. Preparar datos (si es necesario)
            prepared_data = self._prepare_data(
                locations, preferences,
                distance_matrix, time_matrix
            )


            # 3. Intentar optimización con OR-Tools
            solution = self._attempt_optimization(
                prepared_data,
                max_attempts=self.max_attempts
            )

            # 4. Si no hay solución, diagnosticar y usar fallback
            if not solution or solution.get('status') == 'failed':
                if self.debug:
                    logger.warning("⚠️ No se encontró solución óptima, usando fallback")

                # Diagnosticar el problema
                diagnosis = self._diagnose_failure(prepared_data)

                # Generar solución greedy
                solution = self._generate_fallback_solution(prepared_data)

                # Agregar diagnóstico a la solución
                if solution:
                    solution['diagnosis'] = diagnosis

            # 5. Formatear y enriquecer respuesta
            final_output = self._format_output(solution, prepared_data)

            if self.debug:
                logger.info("="*60)
                logger.info("✅ OPTIMIZACIÓN COMPLETADA")
                logger.info(f"Status: {final_output.get('status')}")
                logger.info(f"Método: {final_output.get('method')}")
                logger.info(f"Lugares visitados: {final_output.get('metrics', {}).get('places_visited', 0)}")
                logger.info("="*60)

            return final_output

        except ValueError:
            # Re-lanzar ValueError para que pytest.raises lo capture
            raise
        except Exception as e:
            logger.error(f"❌ Error en optimización: {e}", exc_info=True)

            # Intentar generar una solución mínima para otros errores
            try:
                fallback = self._generate_minimal_fallback(locations, preferences)
                fallback['error'] = str(e)
                return fallback
            except:
                raise

    def _validate_input(self, locations: List[dict], preferences: dict) -> None:
        """
        Valida que los datos de entrada sean correctos.

        Raises:
            ValueError: Si los datos son inválidos
        """
        if not locations:
            raise ValueError("La lista de ubicaciones no puede estar vacía")

        if len(locations) < 2:
            raise ValueError("Se requieren al menos 2 ubicaciones (incluyendo depot)")

        if not preferences:
            raise ValueError("Las preferencias no pueden estar vacías")

        # Validar que existe un depot válido
        depot = preferences.get('depot', 0)
        if depot < 0 or depot >= len(locations):
            raise ValueError(f"Depot inválido: {depot}")

        if self.debug:
            logger.debug("✓ Validación de entrada exitosa")

    def _prepare_data(
        self,
        locations: List[dict],
        preferences: dict,
        distance_matrix: Optional[List[List[int]]],
        time_matrix: Optional[List[List[int]]]
    ) -> Dict[str, Any]:
        """
        Prepara todos los datos necesarios para la optimización.

        Si las matrices no están disponibles, las genera (si hay servicios).
        Si los scores no están calculados, los calcula.
        """
        if self.debug:
            logger.info("📊 Preparando datos...")

        # Ajustar duraciones dinámicamente basado en horizonte y max_visits
        adjusted_locations = self._adjust_durations_dynamically(locations, preferences, time_matrix)

        prepared = {
            'locations': adjusted_locations,
            'preferences': copy.deepcopy(preferences),
            'distance_matrix': distance_matrix,
            'time_matrix': time_matrix
        }

        # Asegurar coherencia en los nombres de parámetros de preferencias
        # Convertir max_places y min_places a max_visits y min_visits
        if 'max_places' in prepared['preferences']:
            prepared['preferences']['max_visits'] = prepared['preferences']['max_places']
        if 'min_places' in prepared['preferences']:
            prepared['preferences']['min_visits'] = prepared['preferences']['min_places']

        # Si no hay matrices disponibles y tenemos acceso al servicio de Mapbox, generarlas
        if (not prepared['distance_matrix'] or not prepared['time_matrix']) and self.mapbox_service:
            if self.debug:
                logger.info("🌍 Generando matrices mediante Mapbox API...")

            try:
                # Preparar las ubicaciones para Mapbox
                mapbox_locations = []
                for loc in locations:
                    # Obtener coordenadas en el formato correcto para Mapbox
                    # Mapbox espera propiedades 'lat' y 'lng' directamente en el objeto
                    if 'location' in loc and 'lat' in loc['location'] and 'lng' in loc['location']:
                        mapbox_locations.append({
                            'lat': loc['location']['lat'],
                            'lng': loc['location']['lng']
                        })
                    elif 'latitude' in loc and 'longitude' in loc:
                        mapbox_locations.append({
                            'lat': loc['latitude'],
                            'lng': loc['longitude']
                        })
                    else:
                        # Si no encontramos coordenadas válidas, usar valores por defecto (0,0)
                        # y registrarlo como advertencia
                        if self.debug:
                            logger.warning(f"⚠️ No se encontraron coordenadas válidas para: {loc.get('name', 'ubicación sin nombre')}")
                        mapbox_locations.append({'lat': 0, 'lng': 0})

                if self.debug:
                    logger.debug(f"Preparadas {len(mapbox_locations)} ubicaciones para Mapbox")

                # Obtener matriz de distancias y tiempos de Mapbox
                profile = preferences.get('travel_mode', 'driving')
                matrix_response = self.mapbox_service.get_full_distance_matrix(
                    mapbox_locations,
                    profile=profile
                )

                # Extraer y convertir las matrices
                if 'durations' in matrix_response:
                    # Convertir a segundos enteros
                    prepared['time_matrix'] = [
                        [int(duration) for duration in row]
                        for row in matrix_response['durations']
                    ]

                    if self.debug:
                        logger.info(f"✓ Matriz de tiempos generada: {len(prepared['time_matrix'])}x{len(prepared['time_matrix'][0])} elementos")

                if 'distances' in matrix_response:
                    # Convertir a metros enteros
                    prepared['distance_matrix'] = [
                        [int(distance) for distance in row]
                        for row in matrix_response['distances']
                    ]

                    if self.debug:
                        logger.info(f"✓ Matriz de distancias generada: {len(prepared['distance_matrix'])}x{len(prepared['distance_matrix'][0])} elementos")

                # Registrar metadatos adicionales si están disponibles
                if 'metadata' in matrix_response:
                    if self.debug:
                        logger.debug(f"Metadatos de matrices: {matrix_response['metadata']}")

                    # Agregar metadatos a las preferencias para su uso posterior
                    prepared['preferences']['matrix_metadata'] = matrix_response['metadata']

            except Exception as e:
                logger.error(f"❌ Error al generar matrices con Mapbox: {e}")
                if self.debug:
                    logger.exception(e)
                # Continuamos con matrices fallback en caso de error

        # Fallback: Si aún no tenemos time_matrix, generar matriz simple
        if not prepared['time_matrix']:
            if self.debug:
                logger.warning("⚠️ No hay time_matrix, generando matriz simple")
            prepared['time_matrix'] = self._generate_simple_time_matrix(locations)

        # Fallback: Si no hay distance_matrix, usar time_matrix
        if not prepared['distance_matrix']:
            if self.debug:
                logger.warning("⚠️ No hay distance_matrix, usando time_matrix")
            prepared['distance_matrix'] = prepared['time_matrix']

        # Asegurar que las preferencias tengan valores por defecto
        prepared['preferences'].setdefault('depot', 0)
        prepared['preferences'].setdefault('budget_total', float('inf'))
        prepared['preferences'].setdefault('start_time', '09:00')
        prepared['preferences'].setdefault('end_time', '18:00')
        prepared['preferences'].setdefault('debug', self.debug)

        # CRÍTICO: Agregar time_matrix a preferences para que solver_engine pueda usarla
        # Esto es necesario para que solver_engine.py:151 detecte que debe agregar la dimensión de tiempo
        prepared['preferences']['time_matrix'] = prepared['time_matrix']
        prepared['preferences']['distance_matrix'] = prepared['distance_matrix']

        if self.debug:
            logger.debug(f"✓ Datos preparados: {len(locations)} ubicaciones")

        return prepared

    def _attempt_optimization(
        self,
        data: Dict[str, Any],
        max_attempts: int
    ) -> Optional[Dict[str, Any]]:
        """
        Intenta resolver el problema con relajaciones progresivas.

        Args:
            data: Datos preparados
            max_attempts: Número máximo de intentos

        Returns:
            dict: Solución encontrada o None
        """
        if self.debug:
            logger.info(f"🔄 Intentando optimización (máximo {max_attempts} intentos)")

        current_preferences = data['preferences'].copy()

        for attempt in range(1, max_attempts + 1):
            if self.debug:
                logger.info(f"\n{'='*60}")
                logger.info(f"🔧 INTENTO {attempt}/{max_attempts}")
                logger.info(f"{'='*60}")

            try:
                # 1. Construir modelo
                if self.debug:
                    logger.debug("Construyendo modelo OR-Tools...")

                # IMPORTANTE: Crear preferences simplificadas para model_builder
                # para evitar que agregue dimensiones automáticamente (líneas 122-129 de model_builder.py)
                # El solver_engine las agregará manualmente con la configuración correcta
                model_builder_prefs = {
                    'depot': current_preferences.get('depot', 0),
                    'start_time': current_preferences.get('start_time'),
                    'end_time': current_preferences.get('end_time'),
                    'budget_total': current_preferences.get('budget_total'),
                    'debug': current_preferences.get('debug', self.debug),
                    'penalties_enabled': False,  # NO agregar penalties en model_builder
                    # NO incluir min_visits, max_visits, time_matrix para evitar auto-configuración
                }

                model_builder = RoutingModelBuilder(
                    locations_data=data['locations'],
                    distance_matrix=data['distance_matrix'],
                    time_matrix=None,  # NO pasar time_matrix para evitar duplicación de dimensión
                    preferences=model_builder_prefs  # Usar preferences simplificadas
                )

                manager, routing, transit_idx = model_builder.build()

                if self.debug:
                    logger.debug("✓ Modelo construido")

                # 2. Configurar y resolver
                if self.debug:
                    logger.debug("Configurando solver...")

                # IMPORTANTE: El solver recibe las preferences COMPLETAS (con time_matrix)
                # para que pueda configurar las dimensiones manualmente
                solver = RoutingSolverEngine(
                    manager=manager,
                    routing=routing,
                    locations=data['locations'],
                    preferences=current_preferences,  # Preferences completas con time_matrix
                    use_disjunctions=True  # Generación automática usa disjunctions (lugares opcionales)
                )

                solution = solver.configure_and_solve()

                # 3. Si hay solución, extraerla
                if solution:
                    if self.debug:
                        logger.info("✅ Solución encontrada!")

                    extractor = SolutionExtractor(
                        manager=manager,
                        routing=routing,
                        solution=solution,
                        locations=data['locations'],
                        time_matrix=data['time_matrix'],
                        preferences=current_preferences
                    )

                    extracted = extractor.extract()

                    if extracted and extracted.get('validation', {}).get('is_valid', False):
                        if self.debug:
                            logger.info(f"✓ Solución válida extraída en intento {attempt}")

                        extracted['metadata'] = {
                            'attempt': attempt,
                            'method': 'ortools',
                            'relaxations_applied': attempt - 1
                        }

                        return extracted
                    else:
                        if self.debug:
                            logger.warning("⚠️ Solución extraída pero inválida")

                else:
                    if self.debug:
                        logger.warning(f"⚠️ No se encontró solución en intento {attempt}")

            except Exception as e:
                logger.error(f"❌ Error en intento {attempt}: {e}")
                if self.debug:
                    logger.exception(e)

            # 4. Si no es el último intento, relajar restricciones
            if attempt < max_attempts:
                if self.debug:
                    logger.info(f"\n🔧 Relajando restricciones para intento {attempt + 1}...")

                current_preferences = self._apply_relaxation(
                    current_preferences,
                    attempt
                )

        # No se encontró solución después de todos los intentos
        if self.debug:
            logger.warning(f"⚠️ No se encontró solución después de {max_attempts} intentos")

        return None

    def _apply_relaxation(self, preferences: dict, attempt: int) -> dict:
        """
        Aplica relajaciones progresivas según el intento.

        Args:
            preferences: Preferencias actuales
            attempt: Número de intento (1-based)

        Returns:
            dict: Preferencias relajadas
        """
        relaxed = copy.deepcopy(preferences)

        if self.relaxation_strategy == 'progressive':
            # Estrategia progresiva: aumentar gradualmente

            if attempt == 1:
                # Intento 2: Relajación suave
                relaxed = self._apply_soft_relaxation(relaxed)

            elif attempt == 2:
                # Intento 3: Relajación agresiva
                relaxed = self._apply_aggressive_relaxation(relaxed)

        else:  # aggressive
            # Aplicar todas las relajaciones de una vez
            relaxed = self._apply_aggressive_relaxation(relaxed)

        if self.debug:
            logger.debug(f"Relajaciones aplicadas:")
            logger.debug(f"  - Time window: {relaxed.get('end_time')}")
            logger.debug(f"  - Budget: ${relaxed.get('budget_total')}")
            logger.debug(f"  - Penalty multiplier: {relaxed.get('penalty_multiplier', 'default')}")

        return relaxed

    def _apply_soft_relaxation(self, preferences: dict) -> dict:
        """Aplica relajaciones suaves."""
        handler = FallbackHandler([], preferences, debug=self.debug)

        # +1 hora al time window
        preferences = handler.apply_relaxation('increase_time_window', intensity=1)

        # +15% presupuesto
        preferences = handler.apply_relaxation('increase_budget', intensity=1)

        # Aumentar penalizaciones para hacer lugares más opcionales
        preferences = handler.apply_relaxation('increase_penalties', intensity=1)

        return preferences

    def _apply_aggressive_relaxation(self, preferences: dict) -> dict:
        """Aplica relajaciones agresivas."""
        handler = FallbackHandler([], preferences, debug=self.debug)

        # +2 horas al time window
        preferences = handler.apply_relaxation('increase_time_window', intensity=2)

        # +30% presupuesto
        preferences = handler.apply_relaxation('increase_budget', intensity=2)

        # Reducir lugares requeridos
        if preferences.get('min_visits', 0) > 1:
            preferences['min_visits'] = max(1, preferences.get('min_visits', 1) - 1)

        # Ignorar time windows locales
        preferences = handler.apply_relaxation('ignore_time_windows', intensity=1)

        # Aumentar penalizaciones significativamente
        preferences = handler.apply_relaxation('increase_penalties', intensity=2)

        return preferences

    def _diagnose_failure(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Diagnostica por qué no se encontró solución.

        Returns:
            dict: Diagnóstico con issues y sugerencias
        """
        if self.debug:
            logger.info("\n🔍 Diagnosticando problema...")

        handler = FallbackHandler(
            locations=data['locations'],
            preferences=data['preferences'],
            distance_matrix=data['distance_matrix'],
            time_matrix=data['time_matrix'],
            debug=self.debug
        )

        diagnosis = handler.diagnose_and_suggest()

        if self.debug:
            logger.info(f"\nDiagnóstico ({diagnosis['severity']}):")
            logger.info(diagnosis['diagnosis'])
            if diagnosis['suggestions']:
                logger.info("\nSugerencias:")
                for suggestion in diagnosis['suggestions']:
                    logger.info(f"  • {suggestion}")

        return diagnosis

    def _generate_fallback_solution(self, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Genera solución usando algoritmo greedy.

        Returns:
            dict: Solución greedy o None
        """
        if self.debug:
            logger.info("\n🔄 Generando solución greedy de fallback...")

        try:
            handler = FallbackHandler(
                locations=data['locations'],
                preferences=data['preferences'],
                distance_matrix=data['distance_matrix'],
                time_matrix=data['time_matrix'],
                debug=self.debug
            )

            solution = handler.generate_greedy_fallback()

            if solution:
                solution['metadata'] = {
                    'method': 'greedy',
                    'reason': 'OR-Tools solver no encontró solución'
                }

                if self.debug:
                    logger.info(f"✓ Solución greedy generada: {solution['metrics']['places_visited']} lugares")

            return solution

        except Exception as e:
            logger.error(f"❌ Error generando fallback: {e}")
            if self.debug:
                logger.exception(e)
            return None

    def _adjust_durations_dynamically(
        self,
        locations: List[dict],
        preferences: dict,
        time_matrix: Optional[List[List[int]]]
    ) -> List[dict]:
        """
        Ajusta dinámicamente las duraciones de visita para que quepan más lugares en el itinerario.

        La duración se calcula basándose en:
        1. Horizonte de tiempo disponible (end_time - start_time)
        2. Número máximo de visitas deseadas (max_visits)
        3. Tiempo promedio estimado de viaje entre lugares

        Args:
            locations: Lista de lugares con sus duraciones actuales
            preferences: Preferencias del usuario
            time_matrix: Matriz de tiempos de viaje (en segundos)

        Returns:
            Lista de lugares con duraciones ajustadas
        """
        try:
            # Obtener parámetros
            start_time_str = preferences.get('start_time', '09:00')
            end_time_str = preferences.get('end_time', '18:00')
            max_visits = preferences.get('max_visits', 6)

            # Calcular horizonte de tiempo en minutos
            start_hours, start_mins = map(int, start_time_str.split(':'))
            end_hours, end_mins = map(int, end_time_str.split(':'))

            start_time_minutes = start_hours * 60 + start_mins
            end_time_minutes = end_hours * 60 + end_mins

            horizon_minutes = end_time_minutes - start_time_minutes

            if horizon_minutes <= 0:
                horizon_minutes = 24 * 60 + end_time_minutes - start_time_minutes

            # Estimar tiempo promedio de viaje si tenemos time_matrix
            avg_travel_time_minutes = 0
            if time_matrix and len(time_matrix) > 1:
                # Calcular promedio de tiempos de viaje (excluyendo diagonal)
                total_time = 0
                count = 0
                for i in range(len(time_matrix)):
                    for j in range(len(time_matrix[i])):
                        if i != j:
                            total_time += time_matrix[i][j]
                            count += 1

                if count > 0:
                    avg_travel_time_minutes = (total_time / count) / 60  # Convertir a minutos

            # Calcular tiempo disponible para visitas
            # Asumimos max_visits lugares + viajes entre ellos
            estimated_total_travel = avg_travel_time_minutes * (max_visits + 1)  # +1 para regresar al depot
            available_for_visits = horizon_minutes - estimated_total_travel

            # Calcular duración óptima por lugar
            if max_visits > 0:
                optimal_duration = available_for_visits / max_visits
            else:
                optimal_duration = 60  # Default

            # Aplicar límites razonables
            # Mínimo 30 minutos, máximo 90 minutos
            optimal_duration = max(30, min(90, optimal_duration))

            if self.debug:
                logger.info(f"📊 Ajuste dinámico de duraciones:")
                logger.info(f"  - Horizonte: {horizon_minutes} min ({start_time_str} - {end_time_str})")
                logger.info(f"  - Max visitas deseadas: {max_visits}")
                logger.info(f"  - Tiempo promedio de viaje: {avg_travel_time_minutes:.1f} min")
                logger.info(f"  - Tiempo total estimado de viaje: {estimated_total_travel:.1f} min")
                logger.info(f"  - Tiempo disponible para visitas: {available_for_visits:.1f} min")
                logger.info(f"  - Duración óptima por lugar: {optimal_duration:.1f} min")

            # Crear copia de locations con duraciones ajustadas
            adjusted_locations = []
            for i, location in enumerate(locations):
                adjusted_loc = location.copy()

                # No ajustar el depot (índice 0)
                if i == 0:
                    adjusted_locations.append(adjusted_loc)
                    continue

                # Ajustar duración
                old_duration = adjusted_loc.get('duration_minutes', 60)
                adjusted_loc['duration_minutes'] = int(optimal_duration)

                if self.debug and i < 3:  # Solo log de los primeros 3 para no saturar
                    logger.debug(f"  - {location.get('name', f'Location {i}')}: {old_duration} → {int(optimal_duration)} min")

                adjusted_locations.append(adjusted_loc)

            return adjusted_locations

        except Exception as e:
            if self.debug:
                logger.warning(f"⚠️ Error ajustando duraciones dinámicamente: {e}, usando duraciones originales")
            return locations

    def _generate_minimal_fallback(
        self,
        locations: List[dict],
        preferences: dict
    ) -> Dict[str, Any]:
        """
        Genera una solución mínima (solo depot) como último recurso.

        Returns:
            dict: Solución mínima
        """
        if self.debug:
            logger.warning("⚠️ Generando solución mínima de emergencia")

        depot = preferences.get('depot', 0)

        # Si locations está vacío o depot es inválido, generar respuesta mínima
        if not locations or depot < 0 or depot >= len(locations):
            return {
                'route': [],
                'metrics': {
                    'total_score': 0,
                    'total_cost': 0,
                    'total_travel_time': 0,
                    'total_visit_time': 0,
                    'total_activity_time': 0,
                    'total_time': 0,
                    'places_visited': 0,
                    'places_dropped': 0,
                    'efficiency': 0,
                    'average_score': 0
                },
                'validation': {
                    'is_valid': False,
                    'violations': ['Datos de entrada inválidos'],
                    'warnings': [],
                    'checks': {}
                },
                'status': 'fallback',  # CAMBIAR de 'failed' a 'fallback'
                'method': 'minimal',
                'metadata': {
                    'reason': 'Datos de entrada inválidos'
                }
            }

        return {
            'route': [
                {
                    'index': 0,
                    'node': depot,
                    'location_id': depot,  # Agregar location_id
                    'id': depot,  # Agregar id
                    'place_id': 'depot',
                    'name': locations[depot].get('name', 'Punto de partida'),
                    'arrival_time': preferences.get('start_time', '09:00'),
                    'departure_time': preferences.get('start_time', '09:00'),
                    'time_at_location': 0,
                    'travel_time_from_previous': 0,
                    'cost': 0,
                    'score': 0,
                    'is_depot': True
                }
            ],
            'metrics': {
                'total_score': 0,
                'total_cost': 0,
                'total_travel_time': 0,
                'total_visit_time': 0,
                'total_activity_time': 0,
                'total_time': 0,
                'places_visited': 0,
                'places_dropped': len(locations) - 1,
                'efficiency': 0,
                'average_score': 0  # Agregar average_score
            },
            'validation': {
                'is_valid': False,
                'violations': ['No se pudo generar itinerario'],
                'warnings': [],
                'checks': {}
            },
            'status': 'fallback',  # CAMBIAR de 'failed' a 'fallback'
            'method': 'minimal',
            'metadata': {
                'reason': 'Error crítico en optimización'
            }
        }

    def _format_output(
        self,
        solution: Optional[Dict[str, Any]],
        data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Formatea la salida final agregando metadata adicional.

        Args:
            solution: Solución generada
            data: Datos preparados

        Returns:
            dict: Solución formateada
        """
        if not solution:
            return self._generate_minimal_fallback(
                data['locations'],
                data['preferences']
            )

        # Agregar información adicional
        if 'metadata' not in solution:
            solution['metadata'] = {}

        solution['metadata']['num_locations_total'] = len(data['locations'])
        solution['metadata']['preferences_used'] = {
            'budget': data['preferences'].get('budget_total'),
            'time_window': f"{data['preferences'].get('start_time')} - {data['preferences'].get('end_time')}"
        }

        return solution

    def _generate_simple_time_matrix(self, locations: List[dict]) -> List[List[int]]:
        """
        Genera una matriz de tiempos simple basada en distancias euclidianas.

        Args:
            locations: Lista de ubicaciones

        Returns:
            list: Matriz de tiempos en segundos
        """
        n = len(locations)
        matrix = [[0] * n for _ in range(n)]

        for i in range(n):
            for j in range(n):
                if i == j:
                    matrix[i][j] = 0
                else:
                    # Calcular distancia euclidiana simple
                    lat1 = locations[i].get('location', {}).get('lat', locations[i].get('latitude', 0))
                    lon1 = locations[i].get('location', {}).get('lng', locations[i].get('longitude', 0))
                    lat2 = locations[j].get('location', {}).get('lat', locations[j].get('latitude', 0))
                    lon2 = locations[j].get('location', {}).get('lng', locations[j].get('longitude', 0))

                    # Distancia euclidiana aproximada en grados
                    dist = ((lat2 - lat1)**2 + (lon2 - lon1)**2)**0.5

                    # Convertir a tiempo aproximado (asumiendo ~40 km/h en ciudad)
                    # 1 grado ≈ 111 km, 40 km/h = 0.011 km/s
                    time_seconds = int(dist * 111 * 1000 / 11)  # aproximación
                    matrix[i][j] = max(60, time_seconds)  # mínimo 1 minuto

        return matrix

