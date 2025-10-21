"""
Esquemas de respuesta para la API de optimización.

Este módulo contiene los esquemas Pydantic para las respuestas de la API,
ayudando a validar y formatear correctamente las respuestas enviadas al cliente.
"""

from typing import Dict, List, Optional, Any
from datetime import datetime
import time
from pydantic import BaseModel, Field


class TimeStats(BaseModel):
    """Estadísticas de tiempo de la ruta optimizada"""
    first_arrival: str = Field(..., description="Hora de llegada a la primera actividad (formato HH:MM)")
    last_departure: str = Field(..., description="Hora de salida de la última actividad (formato HH:MM)")
    total_duration_minutes: int = Field(..., description="Duración total del itinerario en minutos")
    total_visit_time_minutes: int = Field(..., description="Tiempo total de visitas en minutos")
    total_travel_time_minutes: int = Field(..., description="Tiempo total de viaje en minutos")
    time_utilization: float = Field(..., description="Porcentaje de tiempo utilizado respecto al disponible")


class BudgetStats(BaseModel):
    """Estadísticas de presupuesto de la ruta optimizada"""
    total_estimated_cost: float = Field(..., description="Costo total estimado")
    budget_available: float = Field(..., description="Presupuesto total disponible")
    budget_remaining: float = Field(..., description="Presupuesto restante")
    budget_utilization: float = Field(..., description="Porcentaje del presupuesto utilizado")
    currency: str = Field(default="MXN", description="Moneda utilizada")


class QualityStats(BaseModel):
    """Estadísticas de calidad de la ruta optimizada"""
    average_score: float = Field(..., description="Promedio de score de los lugares seleccionados (0-100)")
    average_rating: float = Field(default=0.0, description="Promedio de rating de los lugares seleccionados (0-5)")
    categories_distribution: Dict[str, int] = Field(default={}, description="Distribución por categorías")


class Summary(BaseModel):
    """Resumen general de la ruta optimizada"""
    activities_count: int = Field(..., description="Número de actividades en el itinerario")
    time_stats: TimeStats
    budget_stats: BudgetStats
    quality_stats: QualityStats


class OptimizationInfo(BaseModel):
    """Información del proceso de optimización"""
    solution_status: str = Field(..., description="Estado de la solución: optimal, feasible, infeasible")
    objective_value: float = Field(..., description="Valor objetivo alcanzado por el optimizador")
    solve_time_seconds: float = Field(..., description="Tiempo de resolución en segundos")
    candidates_provided: int = Field(..., description="Número de candidatos proporcionados")
    candidates_selected: int = Field(..., description="Número de candidatos seleccionados")
    selection_ratio: float = Field(..., description="Ratio de selección (seleccionados/proporcionados)")
    algorithm: str = Field(..., description="Algoritmo utilizado: ortools, greedy, etc.")


class Metadata(BaseModel):
    """Metadatos de la respuesta"""
    generated_at: str = Field(..., description="Fecha y hora de generación de la respuesta")
    processor: str = Field(default="RouteRite-Optimizer", description="Servicio que procesó la solicitud")
    optimization_model: str = Field(default="VRP-TW", description="Modelo de optimización utilizado")


class Location(BaseModel):
    """Localización geográfica"""
    lat: float = Field(..., description="Latitud")
    lng: float = Field(..., description="Longitud")


class PlaceCategory(BaseModel):
    """Categoría del lugar"""
    id: str = Field(..., description="ID de la categoría")
    name: str = Field(..., description="Nombre de la categoría")


class PlaceHours(BaseModel):
    """Horarios del lugar"""
    display: str = Field(..., description="Horario para mostrar")
    is_open: bool = Field(..., description="Si el lugar está abierto")


class Place(BaseModel):
    """Información del lugar"""
    fsq_place_id: str = Field(..., description="ID del lugar de Foursquare")
    name: str = Field(..., description="Nombre del lugar")
    location: Location
    category: PlaceCategory
    rating: Optional[float] = Field(None, description="Rating del lugar (0-5)")
    price_level: int = Field(default=1, description="Nivel de precio (1-4)")
    photos: List[str] = Field(default=[], description="URLs de fotos")
    description: str = Field(default="", description="Descripción del lugar")
    hours: Optional[PlaceHours] = Field(None, description="Horarios del lugar")


class Timing(BaseModel):
    """Información de timing de la actividad"""
    arrival_time: str = Field(..., description="Hora de llegada (HH:MM)")
    departure_time: str = Field(..., description="Hora de salida (HH:MM)")
    visit_duration_minutes: int = Field(..., description="Duración de la visita en minutos")
    travel_time_from_previous: int = Field(..., description="Tiempo de viaje desde la actividad anterior en minutos")
    travel_distance_from_previous: int = Field(..., description="Distancia de viaje desde la actividad anterior en metros")


class Cost(BaseModel):
    """Información de costo de la actividad"""
    estimated: float = Field(..., description="Costo estimado")
    currency: str = Field(default="MXN", description="Moneda")


class OptimizedActivity(BaseModel):
    """Actividad optimizada según la interface TypeScript"""
    sequence: int = Field(..., description="Número de secuencia en el itinerario")
    place: Place
    timing: Timing
    cost: Cost
    score: float = Field(..., description="Score del lugar (0-100)")
    notes: List[str] = Field(default=[], description="Notas adicionales")


class OptimizationSuccessResponse(BaseModel):
    """Respuesta exitosa del optimizador"""
    success: bool = Field(True, description="Indica si la optimización fue exitosa")
    request_id: str = Field(..., description="ID único de la solicitud")
    itinerary_id: int = Field(..., description="ID del itinerario generado")
    optimized_activities: List[OptimizedActivity] = Field(..., description="Actividades optimizadas")
    summary: Summary = Field(..., description="Resumen del itinerario")
    optimization_info: OptimizationInfo = Field(..., description="Información del proceso de optimización")
    metadata: Metadata = Field(..., description="Metadatos de la respuesta")


class OptimizationErrorResponse(BaseModel):
    """Respuesta de error del optimizador"""
    success: bool = Field(False, description="Indica que la optimización falló")
    request_id: str = Field(..., description="ID único de la solicitud")
    error: str = Field(..., description="Mensaje de error")
    code: str = Field(..., description="Código de error")
    details: Optional[Dict[str, Any]] = Field(None, description="Detalles adicionales del error")
    metadata: Metadata = Field(..., description="Metadatos de la respuesta")


def create_error_response(
    request_id: str,
    error_message: str,
    error_code: str,
    details: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Crea una respuesta de error formateada según el esquema esperado.

    Args:
        request_id: ID de la solicitud
        error_message: Mensaje descriptivo del error
        error_code: Código de error estandarizado
        details: Detalles adicionales del error (opcional)

    Returns:
        Dict con la respuesta de error formateada
    """
    return OptimizationErrorResponse(
        success=False,
        request_id=request_id,
        error=error_message,
        code=error_code,
        details=details,
        metadata=Metadata(
            generated_at=datetime.now().isoformat(),
            processor="RouteRite-Optimizer",
            optimization_model="VRP-TW"
        )
    ).model_dump()


def convert_solution_to_api_response(
    solution: Dict[str, Any],
    request_id: str,
    itinerary_id: int,
    original_candidates_count: int,
    solve_time_seconds: float
) -> Dict[str, Any]:
    """
    Convierte la solución interna del optimizador al formato de respuesta de la API.

    Args:
        solution: Solución generada por el optimizador
        request_id: ID de la solicitud
        itinerary_id: ID del itinerario generado
        original_candidates_count: Número original de candidatos proporcionados
        solve_time_seconds: Tiempo de resolución en segundos

    Returns:
        Dict con la respuesta formateada según el esquema OptimizationSuccessResponse
    """
    route = solution.get('route', [])
    metrics = solution.get('metrics', {})
    validation = solution.get('validation', {})
    status = solution.get('status', 'invalid')
    method = solution.get('metadata', {}).get('method', 'unknown')

    # Extraer estadísticas de tiempo
    total_duration_minutes = metrics.get('total_time', 0) // 60
    visit_time_minutes = metrics.get('total_visit_time', 0) // 60
    travel_time_minutes = metrics.get('total_travel_time', 0) // 60

    # Determinar primera llegada y última salida
    first_arrival = route[0]['arrival_time'] if route else "00:00"
    last_departure = route[-1]['departure_time'] if len(route) > 1 else first_arrival

    # Calcular utilización de tiempo
    available_minutes = 0
    if len(route) >= 2:
        start_time = route[0]['departure_time']
        end_time = route[-1]['arrival_time']
        # Convertir a minutos
        start_minutes = int(start_time.split(':')[0]) * 60 + int(start_time.split(':')[1])
        end_minutes = int(end_time.split(':')[0]) * 60 + int(end_time.split(':')[1])
        available_minutes = end_minutes - start_minutes

    time_utilization = (visit_time_minutes + travel_time_minutes) / max(1, available_minutes)
    time_utilization = min(1.0, time_utilization)  # Cap at 100%

    # Calcular estadísticas de presupuesto
    total_cost = metrics.get('total_cost', 0)
    budget_available = solution.get('metadata', {}).get('preferences_used', {}).get('budget', float('inf'))
    if budget_available == float('inf'):
        budget_available = total_cost * 2  # Fallback para evitar divisiones por infinito

    budget_remaining = budget_available - total_cost
    budget_utilization = total_cost / max(1, budget_available)

    # Calcular estadísticas de calidad
    total_score = metrics.get('total_score', 0)
    places_visited = metrics.get('places_visited', 0)
    avg_score = total_score / max(1, places_visited)

    # Contar distribución por tipo de experiencia
    categories = {}
    for stop in route:
        if not stop.get('is_depot', True):
            exp_type = stop.get('experience_type', 'general')
            categories[exp_type] = categories.get(exp_type, 0) + 1

    # Construir actividades optimizadas
    optimized_activities = []
    for i, stop in enumerate(route):
        # Skip depot if it's not the first or last stop
        if stop.get('is_depot', False) and i > 0 and i < len(route) - 1:
            continue

        activity = {
            'sequence': i,
            'place': {
                'fsq_place_id': stop.get('place_id', str(stop.get('node', ''))),
                'name': stop.get('name', ''),
                'location': {
                    'lat': stop.get('latitude', 0),
                    'lng': stop.get('longitude', 0)
                },
                'category': {
                    'id': stop.get('category_id', ''),
                    'name': stop.get('category_name', '')
                },
                'rating': stop.get('rating', 0),
                'price_level': stop.get('price_level', 1),
                'photos': stop.get('photos', []),
                'description': stop.get('description', ''),
                'hours': {
                    'display': stop.get('hours_display', ''),
                    'is_open': stop.get('is_open', False)
                }
            },
            'timing': {
                'arrival_time': stop.get('arrival_time', '00:00'),
                'departure_time': stop.get('departure_time', '00:00'),
                'visit_duration_minutes': stop.get('time_at_location', 0),
                'travel_time_from_previous': stop.get('travel_time_from_previous', 0),
                'travel_distance_from_previous': stop.get('distance_from_previous', 0)
            },
            'cost': {
                'estimated': stop.get('cost', 0),
                'currency': 'MXN'
            },
            'score': stop.get('score', 0),
            'notes': stop.get('notes', [])
        }
        optimized_activities.append(activity)

    # Construir respuesta completa
    response = {
        'success': True,
        'request_id': request_id,
        'itinerary_id': itinerary_id,
        'optimized_activities': optimized_activities,
        'summary': {
            'activities_count': places_visited,
            'time_stats': {
                'first_arrival': first_arrival,
                'last_departure': last_departure,
                'total_duration_minutes': total_duration_minutes,
                'total_visit_time_minutes': visit_time_minutes,
                'total_travel_time_minutes': travel_time_minutes,
                'time_utilization': round(time_utilization, 2)
            },
            'budget_stats': {
                'total_estimated_cost': total_cost,
                'budget_available': budget_available,
                'budget_remaining': budget_remaining,
                'budget_utilization': round(budget_utilization, 2),
                'currency': 'MXN'
            },
            'quality_stats': {
                'average_score': round(avg_score, 2),
                'average_rating': 0.0,  # No tenemos ratings en el modelo actual
                'categories_distribution': categories
            }
        },
        'optimization_info': {
            'solution_status': 'optimal' if status == 'success' else 'feasible' if status == 'fallback' else 'infeasible',
            'objective_value': total_score,
            'solve_time_seconds': solve_time_seconds,
            'candidates_provided': original_candidates_count,
            'candidates_selected': places_visited,
            'selection_ratio': round(places_visited / max(1, original_candidates_count), 2),
            'algorithm': method
        },
        'metadata': {
            'generated_at': datetime.now().isoformat(),
            'processor': 'RouteRite-Optimizer',
            'optimization_model': 'VRP-TW'
        }
    }

    return response


def format_optimization_response(solution: Dict[str, Any], request_id: str = "", itinerary_id: int = 0) -> Dict[str, Any]:
    """
    Formatea la respuesta del optimizador según el esquema esperado por el cliente.

    Esta función es la entrada principal para la conversión de formato y se utiliza
    en varios endpoints. Garantiza compatibilidad con el código existente mientras
    proporciona el nuevo formato esperado.

    Args:
        solution: Solución generada por el optimizador
        request_id: ID de la solicitud (opcional)
        itinerary_id: ID del itinerario (opcional)

    Returns:
        Dict con la respuesta formateada según el esquema esperado por el cliente
    """
    # Generar ID de solicitud si no se proporcionó
    if not request_id:
        request_id = f"req_{int(time.time())}"

    # Usar ID de itinerario o generar uno
    if not itinerary_id:
        itinerary_id = int(time.time()) % 100000

    # Determinar si la solución es válida
    is_success = solution.get('status') == 'success' or solution.get('status') == 'fallback'

    # Si la solución no es válida, devolver un formato de error
    if not is_success:
        error_message = "No se pudo generar un itinerario válido"
        if solution.get('violations'):
            error_message = "; ".join(solution.get('violations', []))

        return create_error_response(
            request_id=request_id,
            error_message=error_message,
            error_code="OPTIMIZATION_FAILED",
            details={
                "itinerary_id": itinerary_id,
                "violations": solution.get('violations', []),
                "warnings": solution.get('warnings', [])
            }
        )

    # Obtener cantidad original de candidatos
    original_candidates_count = solution.get('metadata', {}).get('num_locations_total', 0)

    # Obtener tiempo de resolución o usar un valor por defecto
    solve_time_seconds = solution.get('metadata', {}).get('solve_time_seconds', 1.0)

    # Convertir la solución al formato esperado
    return convert_solution_to_api_response(
        solution=solution,
        request_id=request_id,
        itinerary_id=itinerary_id,
        original_candidates_count=original_candidates_count,
        solve_time_seconds=solve_time_seconds
    )
