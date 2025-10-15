"""
Modelos Pydantic para la validación de datos de salida (respuesta).
Define la estructura de datos que el optimizador Flask enviará de vuelta a NestJS.
"""
import re
from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, validator, root_validator

from app.utils.time_utils import is_valid_time_format, calculate_minutes_difference
from app.utils.constants import ERROR_CODES


class TimingData(BaseModel):
    """
    Información de horarios de una actividad.
    """
    arrival_time: str = Field(..., description="Hora de llegada en formato HH:MM")
    departure_time: str = Field(..., description="Hora de salida en formato HH:MM")
    visit_duration_minutes: int = Field(..., ge=15, description="Duración de la visita en minutos")
    travel_time_from_previous: int = Field(..., ge=0, description="Minutos de viaje desde actividad anterior")
    travel_distance_from_previous: int = Field(..., ge=0, description="Metros de distancia desde actividad anterior")

    @validator('arrival_time', 'departure_time')
    def validate_time_format(cls, v):
        """Valida formato de hora HH:MM"""
        if not is_valid_time_format(v):
            raise ValueError(f"Formato de hora inválido: {v}. Debe ser HH:MM")
        return v

    @root_validator
    def validate_times_consistency(cls, values):
        """Valida consistencia entre arrival_time, departure_time y visit_duration_minutes"""
        arrival = values.get('arrival_time')
        departure = values.get('departure_time')
        duration = values.get('visit_duration_minutes')

        if not all([arrival, departure, duration]):
            return values  # Dejar que otros validadores manejen campos faltantes

        # Verificar que departure > arrival
        diff_minutes = calculate_minutes_difference(arrival, departure)
        if diff_minutes <= 0:
            raise ValueError(f"La hora de salida debe ser posterior a la hora de llegada")

        # Verificar que la diferencia coincide aproximadamente con visit_duration_minutes
        # Permitimos una tolerancia de ±5 minutos
        if abs(diff_minutes - duration) > 5:
            raise ValueError(
                f"La duración de visita ({duration} minutos) no coincide con la diferencia entre "
                f"hora de llegada y salida ({diff_minutes} minutos)"
            )

        return values


class CostData(BaseModel):
    """
    Información de costo de una actividad.
    """
    estimated: float = Field(..., ge=0, description="Costo estimado")
    currency: str = Field("MXN", description="Código de moneda")

    @validator('currency')
    def validate_currency(cls, v):
        """Valida que el código de moneda tenga el formato correcto (3 letras mayúsculas)"""
        if not isinstance(v, str) or not re.match(r'^[A-Z]{3}$', v):
            raise ValueError(f"Código de moneda inválido: {v}. Debe ser 3 letras mayúsculas (ej: MXN)")
        return v


class PlaceInResponse(BaseModel):
    """
    Información del lugar en la respuesta (subconjunto de CandidatePlace).
    """
    fsq_id: str = Field(..., description="Identificador único de Foursquare")
    name: str = Field(..., description="Nombre del lugar")
    location: LocationData = Field(..., description="Coordenadas geográficas")
    category: CategoryData = Field(..., description="Categoría principal del lugar")
    rating: Optional[float] = Field(None, ge=0, le=10, description="Calificación del lugar (0-10)")
    price_level: int = Field(..., ge=1, le=4, description="Nivel de precio (1-4)")
    photos: List[str] = Field(default_factory=list, description="URLs de fotos del lugar")
    description: str = Field("", description="Descripción del lugar")
    hours: Optional[HoursData] = Field(None, description="Información de horarios")


class OptimizedActivity(BaseModel):
    """
    Representa una actividad optimizada en el itinerario.
    """
    sequence: int = Field(..., ge=1, description="Orden en el itinerario (1-N)")
    place: PlaceInResponse = Field(..., description="Información del lugar")
    timing: TimingData = Field(..., description="Información de horarios")
    cost: CostData = Field(..., description="Información de costo")
    score: float = Field(..., ge=0, le=100, description="Score del lugar (0-100)")
    notes: List[str] = Field(default_factory=list, description="Notas y recomendaciones")

    @validator('score')
    def validate_score(cls, v):
        """Valida que el score esté en el rango correcto"""
        if not 0 <= v <= 100:
            raise ValueError(f"Score inválido: {v}. Debe estar entre 0 y 100")
        return v

    def to_dict(self) -> Dict[str, Any]:
        """
        Convierte el objeto a un diccionario, útil para serialización personalizada.

        Returns:
            Dict[str, Any]: Diccionario con todos los campos del objeto
        """
        return {
            "sequence": self.sequence,
            "place": {
                "fsq_id": self.place.fsq_id,
                "name": self.place.name,
                "category": {
                    "id": self.place.category.id,
                    "name": self.place.category.name
                },
                "location": {
                    "lat": self.place.location.lat,
                    "lng": self.place.location.lng
                },
                "rating": self.place.rating,
                "price_level": self.place.price_level,
                "photos": self.place.photos,
                "description": self.place.description
            },
            "timing": {
                "arrival_time": self.timing.arrival_time,
                "departure_time": self.timing.departure_time,
                "visit_duration_minutes": self.timing.visit_duration_minutes,
                "travel_time_from_previous": self.timing.travel_time_from_previous,
                "travel_distance_from_previous": self.timing.travel_distance_from_previous
            },
            "cost": {
                "estimated": self.cost.estimated,
                "currency": self.cost.currency
            },
            "score": self.score,
            "notes": self.notes
        }


class TimeStats(BaseModel):
    """
    Estadísticas de tiempo del itinerario.
    """
    first_arrival: str = Field(..., description="Primera hora de llegada en formato HH:MM")
    last_departure: str = Field(..., description="Última hora de salida en formato HH:MM")
    total_duration_minutes: int = Field(..., ge=0, description="Duración total del itinerario en minutos")
    total_visit_time_minutes: int = Field(..., ge=0, description="Tiempo total en actividades en minutos")
    total_travel_time_minutes: int = Field(..., ge=0, description="Tiempo total de viaje en minutos")
    time_utilization: float = Field(..., ge=0, le=1, description="Ratio de tiempo utilizado vs. disponible")

    @validator('first_arrival', 'last_departure')
    def validate_time_format(cls, v):
        """Valida formato de hora HH:MM"""
        if not is_valid_time_format(v):
            raise ValueError(f"Formato de hora inválido: {v}. Debe ser HH:MM")
        return v

    @root_validator
    def validate_time_consistency(cls, values):
        """Valida consistencia entre los tiempos"""
        total_duration = values.get('total_duration_minutes', 0)
        visit_time = values.get('total_visit_time_minutes', 0)
        travel_time = values.get('total_travel_time_minutes', 0)

        # Verificar que la suma de tiempos es coherente
        if abs((visit_time + travel_time) - total_duration) > 5:  # Permitir margen de 5 minutos por redondeo
            raise ValueError(
                f"Inconsistencia en tiempos: total_duration ({total_duration}) debe ser aproximadamente "
                f"igual a visit_time ({visit_time}) + travel_time ({travel_time})"
            )

        # Verificar que last_departure > first_arrival
        first = values.get('first_arrival')
        last = values.get('last_departure')
        if first and last:
            diff = calculate_minutes_difference(first, last)
            if diff <= 0:
                raise ValueError("La hora de última salida debe ser posterior a la primera llegada")

        return values


class BudgetStats(BaseModel):
    """
    Estadísticas de presupuesto del itinerario.
    """
    total_estimated_cost: float = Field(..., ge=0, description="Costo total estimado")
    budget_available: float = Field(..., ge=0, description="Presupuesto disponible")
    budget_remaining: float = Field(..., description="Presupuesto restante")
    budget_utilization: float = Field(..., ge=0, description="Ratio de presupuesto usado vs. disponible")
    currency: str = Field("MXN", description="Código de moneda")

    @validator('currency')
    def validate_currency(cls, v):
        """Valida que el código de moneda tenga el formato correcto"""
        if not isinstance(v, str) or not re.match(r'^[A-Z]{3}$', v):
            raise ValueError(f"Código de moneda inválido: {v}. Debe ser 3 letras mayúsculas (ej: MXN)")
        return v

    @root_validator
    def validate_budget_consistency(cls, values):
        """Valida consistencia entre los valores de presupuesto"""
        total_cost = values.get('total_estimated_cost', 0)
        available = values.get('budget_available', 0)
        remaining = values.get('budget_remaining', 0)
        utilization = values.get('budget_utilization', 0)

        # Verificar que budget_remaining = budget_available - total_estimated_cost
        expected_remaining = available - total_cost
        if abs(remaining - expected_remaining) > 0.01:  # Permitir pequeño margen por redondeo
            values['budget_remaining'] = expected_remaining

        # Verificar que budget_utilization = total_estimated_cost / budget_available
        if available > 0:
            expected_utilization = total_cost / available
            if abs(utilization - expected_utilization) > 0.01:  # Permitir pequeño margen por redondeo
                values['budget_utilization'] = expected_utilization

        return values


class QualityStats(BaseModel):
    """
    Estadísticas de calidad del itinerario.
    """
    average_score: float = Field(..., ge=0, le=100, description="Score promedio de lugares seleccionados")
    average_rating: float = Field(..., ge=0, le=10, description="Rating promedio de lugares")
    categories_distribution: Dict[str, int] = Field(
        ...,
        description="Distribución de categorías en el itinerario"
    )


class SummaryData(BaseModel):
    """
    Resumen completo del itinerario generado.
    """
    activities_count: int = Field(..., ge=1, description="Número de actividades en el itinerario")
    time_stats: TimeStats = Field(..., description="Estadísticas de tiempo")
    budget_stats: BudgetStats = Field(..., description="Estadísticas de presupuesto")
    quality_stats: QualityStats = Field(..., description="Estadísticas de calidad")


class OptimizationInfo(BaseModel):
    """
    Información sobre el proceso de optimización.
    """
    solution_status: str = Field(
        ...,
        description="Estado de la solución"
    )
    objective_value: float = Field(..., description="Valor de la función objetivo alcanzado")
    solve_time_seconds: float = Field(..., ge=0, description="Tiempo que tomó el solver en segundos")
    candidates_provided: int = Field(..., ge=0, description="Número de lugares candidatos recibidos")
    candidates_selected: int = Field(..., ge=0, description="Número de lugares seleccionados")
    selection_ratio: float = Field(..., ge=0, le=1, description="Ratio selected/provided")
    algorithm: str = Field("CP-SAT", description="Algoritmo utilizado")

    @validator('solution_status')
    def validate_solution_status(cls, v):
        """Valida que el estado de la solución sea uno de los valores permitidos"""
        allowed_values = ["OPTIMAL", "FEASIBLE", "INFEASIBLE"]
        if v not in allowed_values:
            raise ValueError(f"Estado de solución inválido: {v}. Valores permitidos: {', '.join(allowed_values)}")
        return v

    @root_validator
    def validate_selection_ratio(cls, values):
        """Valida que selection_ratio sea coherente con los candidatos"""
        provided = values.get('candidates_provided', 0)
        selected = values.get('candidates_selected', 0)
        ratio = values.get('selection_ratio', 0)

        if provided > 0:
            expected_ratio = selected / provided
            if abs(ratio - expected_ratio) > 0.01:  # Permitir pequeño margen por redondeo
                values['selection_ratio'] = expected_ratio

        return values


class MetadataResponse(BaseModel):
    """
    Metadata de la respuesta.
    """
    generated_at: str = Field(..., description="Timestamp de generación en formato ISO 8601")
    processor: str = Field("flask-optimizer-v1.0", description="Identificador del procesador")
    optimization_model: str = Field("TSP-with-time-windows", description="Modelo de optimización utilizado")

    @validator('generated_at')
    def validate_timestamp(cls, v):
        """Valida formato ISO 8601 del timestamp"""
        try:
            datetime.fromisoformat(v.replace('Z', '+00:00'))
            return v
        except ValueError:
            raise ValueError(f"Formato de timestamp inválido: {v}. Debe ser ISO 8601")

    @classmethod
    def generate(cls) -> 'MetadataResponse':
        """
        Genera metadata con timestamp actual

        Returns:
            MetadataResponse: Nueva instancia con timestamp actual
        """
        return cls(
            generated_at=datetime.utcnow().isoformat() + 'Z',
            processor="flask-optimizer-v1.0",
            optimization_model="TSP-with-time-windows"
        )


class OptimizationStep(BaseModel):
    """
    Representa un paso (lugar) en el itinerario optimizado.
    """
    fsq_id: str = Field(..., description="Identificador único de Foursquare")
    name: str = Field(..., description="Nombre del lugar")
    category_id: str = Field(..., description="ID de categoría")
    category_name: str = Field(..., description="Nombre de categoría")
    arrival_time: str = Field(..., description="Hora de llegada en formato HH:MM")
    departure_time: str = Field(..., description="Hora de salida en formato HH:MM")
    lat: float = Field(..., description="Latitud del lugar")
    lng: float = Field(..., description="Longitud del lugar")
    visit_duration_minutes: int = Field(..., ge=15, description="Duración de la visita en minutos")
    travel_time_minutes: int = Field(..., ge=0, description="Tiempo de viaje desde el lugar anterior en minutos")
    travel_distance_meters: int = Field(..., ge=0, description="Distancia desde el lugar anterior en metros")
    estimated_cost: float = Field(..., ge=0, description="Costo estimado en MXN")

    @validator('arrival_time', 'departure_time')
    def validate_time_format(cls, v):
        """Valida formato de hora HH:MM"""
        if not is_valid_time_format(v):
            raise ValueError(f"Formato de hora inválido: {v}. Debe ser HH:MM")
        return v


class OptimizationStats(BaseModel):
    """
    Estadísticas de la optimización realizada.
    """
    total_places_evaluated: int = Field(..., ge=0, description="Número total de lugares evaluados")
    total_travel_time_minutes: int = Field(..., ge=0, description="Tiempo total de viaje en minutos")
    total_travel_distance_meters: int = Field(..., ge=0, description="Distancia total de viaje en metros")
    total_activity_time_minutes: int = Field(..., ge=0, description="Tiempo total en actividades en minutos")
    total_estimated_cost: float = Field(..., ge=0, description="Costo total estimado en MXN")
    utilization_percent: float = Field(..., ge=0, le=100, description="Porcentaje de utilización del tiempo disponible")
    solver_time_seconds: float = Field(..., ge=0, description="Tiempo de ejecución del optimizador en segundos")


class OptimizationMetadata(BaseModel):
    """
    Metadatos sobre el proceso de optimización.
    """
    request_id: str = Field(..., description="ID único de la solicitud")
    timestamp: str = Field(..., description="Timestamp de la optimización")
    version: str = Field("1.0.0", description="Versión del optimizador")

    @validator('timestamp')
    def validate_timestamp(cls, v):
        """Valida formato ISO 8601 del timestamp"""
        try:
            datetime.fromisoformat(v.replace('Z', '+00:00'))
            return v
        except ValueError:
            raise ValueError(f"Formato de timestamp inválido: {v}. Debe ser ISO 8601")


class OptimizationResponse(BaseModel):
    """
    Respuesta unificada para la solicitud de optimización de itinerario.
    """
    success: bool = Field(True, description="Indica si la optimización fue exitosa")
    request_id: str = Field(..., description="UUID del request original")
    itinerary_id: int = Field(..., description="ID del itinerario")
    optimized_activities: List[OptimizedActivity] = Field(..., min_items=1, description="Lista de actividades optimizadas")
    summary: SummaryData = Field(..., description="Resumen estadístico del itinerario")
    optimization_info: OptimizationInfo = Field(..., description="Información del proceso de optimización")
    metadata: MetadataResponse = Field(..., description="Metadatos de la respuesta")

    @root_validator
    def validate_activity_count(cls, values):
        """Valida consistencia entre optimized_activities y summary.activities_count"""
        activities = values.get('optimized_activities', [])
        summary = values.get('summary')

        if activities and summary:
            if len(activities) != summary.activities_count:
                raise ValueError(
                    f"Inconsistencia en el número de actividades: summary.activities_count ({summary.activities_count}) "
                    f"debe ser igual al número de actividades en optimized_activities ({len(activities)})"
                )

            # Verificar que las actividades están ordenadas por sequence
            sequences = [act.sequence for act in activities]
            if sequences != sorted(sequences):
                raise ValueError("Las actividades deben estar ordenadas por sequence")

        return values

    def to_json(self) -> Dict[str, Any]:
        """
        Convierte la respuesta a un diccionario listo para serializar a JSON.

        Returns:
            Dict[str, Any]: Diccionario con todos los campos de la respuesta
        """
        return {
            "success": self.success,
            "request_id": self.request_id,
            "itinerary_id": self.itinerary_id,
            "optimized_activities": [activity.to_dict() for activity in self.optimized_activities],
            "summary": {
                "activities_count": self.summary.activities_count,
                "time_stats": {
                    "first_arrival": self.summary.time_stats.first_arrival,
                    "last_departure": self.summary.time_stats.last_departure,
                    "total_duration_minutes": self.summary.time_stats.total_duration_minutes,
                    "total_visit_time_minutes": self.summary.time_stats.total_visit_time_minutes,
                    "total_travel_time_minutes": self.summary.time_stats.total_travel_time_minutes,
                    "time_utilization": self.summary.time_stats.time_utilization
                },
                "budget_stats": {
                    "total_estimated_cost": self.summary.budget_stats.total_estimated_cost,
                    "budget_available": self.summary.budget_stats.budget_available,
                    "budget_remaining": self.summary.budget_stats.budget_remaining,
                    "budget_utilization": self.summary.budget_stats.budget_utilization,
                    "currency": self.summary.budget_stats.currency
                },
                "quality_stats": {
                    "average_score": self.summary.quality_stats.average_score,
                    "average_rating": self.summary.quality_stats.average_rating,
                    "categories_distribution": self.summary.quality_stats.categories_distribution
                }
            },
            "optimization_info": {
                "solution_status": self.optimization_info.solution_status,
                "objective_value": self.optimization_info.objective_value,
                "solve_time_seconds": self.optimization_info.solve_time_seconds,
                "candidates_provided": self.optimization_info.candidates_provided,
                "candidates_selected": self.optimization_info.candidates_selected,
                "selection_ratio": self.optimization_info.selection_ratio,
                "algorithm": self.optimization_info.algorithm
            },
            "metadata": {
                "generated_at": self.metadata.generated_at,
                "processor": self.metadata.processor,
                "optimization_model": self.metadata.optimization_model
            }
        }

    class Config:
        """Configuración adicional del modelo"""
        json_schema_extra = {
            "title": "Optimization Success Response",
            "description": "Response when optimization succeeds"
        }


class DiagnosisData(BaseModel):
    """
    Diagnóstico del problema encontrado en la optimización.
    """
    primary_issue: str = Field(..., description="Código del problema principal")
    details: str = Field(..., description="Descripción detallada del problema")
    constraints_violated: List[str] = Field(
        default_factory=list,
        description="Lista de restricciones que no se pudieron cumplir"
    )

    @validator('primary_issue')
    def validate_primary_issue(cls, v):
        """Valida que el problema principal sea un código válido de ERROR_CODES"""
        if v not in ERROR_CODES.values():
            import logging
            logger = logging.getLogger('flask-optimizer')
            logger.warning(f"Código de problema no reconocido: {v}")
        return v

    @validator('details')
    def validate_details(cls, v):
        """Valida que la descripción no esté vacía"""
        if not v.strip():
            raise ValueError("La descripción detallada del problema no puede estar vacía")
        return v


class SuggestionData(BaseModel):
    """
    Sugerencia para resolver el problema de optimización.
    """
    action: str = Field(..., description="Acción recomendada")
    description: str = Field(..., description="Descripción de la acción")
    example: Optional[str] = Field(None, description="Ejemplo concreto de la acción")
    impact: Optional[str] = Field(None, description="Impacto esperado de la acción")
    reason: Optional[str] = Field(None, description="Razón por la que se sugiere la acción")

    @validator('action', 'description')
    def validate_non_empty(cls, v, values, **kwargs):
        """Valida que los campos requeridos no estén vacíos"""
        if not v.strip():
            field_name = kwargs.get("field").name
            raise ValueError(f"El campo '{field_name}' no puede estar vacío")
        return v


class AlternativeOptions(BaseModel):
    """
    Opciones alternativas disponibles cuando la optimización falla.
    """
    relaxed_solution_available: bool = Field(
        False,
        description="Indica si hay una solución relajando restricciones"
    )
    retry_recommended: bool = Field(
        False,
        description="Indica si se recomienda reintentar la optimización"
    )
    fallback_mode: str = Field(
        "manual_selection",
        description="Modo de fallback sugerido"
    )


class ErrorData(BaseModel):
    """
    Información completa del error de optimización.
    """
    code: str = Field(..., description="Código de error")
    message: str = Field(..., description="Mensaje de error legible")
    diagnosis: DiagnosisData = Field(..., description="Diagnóstico detallado")
    suggestions: List[SuggestionData] = Field(
        default_factory=list,
        description="Lista de sugerencias para resolver el problema"
    )
    alternative_options: AlternativeOptions = Field(
        default_factory=AlternativeOptions,
        description="Opciones alternativas disponibles"
    )

    @validator('code')
    def validate_error_code(cls, v):
        """Valida que el código de error sea válido"""
        if v not in ERROR_CODES.values():
            raise ValueError(f"Código de error inválido: {v}")
        return v

    @validator('message')
    def validate_message(cls, v):
        """Valida que el mensaje no esté vacío"""
        if not v.strip():
            raise ValueError("El mensaje de error no puede estar vacío")
        return v

    @validator('suggestions')
    def validate_suggestions(cls, v):
        """Valida que haya al menos una sugerencia"""
        if len(v) < 1:
            raise ValueError("Debe proporcionar al menos una sugerencia")
        return v


class SolverStats(BaseModel):
    """
    Estadísticas del solver para casos de error.
    """
    solution_status: str = Field(
        ...,
        description="Estado de la solución"
    )
    solve_time_seconds: float = Field(
        ...,
        ge=0,
        description="Tiempo que tomó el solver en segundos"
    )
    candidates_evaluated: int = Field(
        ...,
        ge=0,
        description="Número de candidatos evaluados"
    )
    feasibility_checks_performed: int = Field(
        ...,
        ge=0,
        description="Número de verificaciones de factibilidad realizadas"
    )

    @validator('solution_status')
    def validate_solution_status(cls, v):
        """Valida que el estado de solución sea válido para un error"""
        allowed_values = ["INFEASIBLE", "UNKNOWN", "TIMEOUT"]
        if v not in allowed_values:
            raise ValueError(f"Estado de solución inválido: {v}. Valores permitidos: {', '.join(allowed_values)}")
        return v


class OptimizationErrorResponse(BaseModel):
    """
    Respuesta completa para casos donde la optimización falla.
    """
    success: bool = Field(False, description="Indica que la optimización falló")
    request_id: str = Field(..., description="UUID del request original")
    itinerary_id: int = Field(..., description="ID del itinerario")
    error: ErrorData = Field(..., description="Información completa del error")
    solver_stats: SolverStats = Field(..., description="Estadísticas del solver")
    metadata: MetadataResponse = Field(..., description="Metadatos de la respuesta")

    @validator('success')
    def validate_success(cls, v):
        """Valida que success sea False para respuestas de error"""
        if v:
            raise ValueError("El campo 'success' debe ser False en respuestas de error")
        return v

    def to_json(self) -> Dict[str, Any]:
        """
        Convierte la respuesta a un diccionario listo para serializar a JSON.

        Returns:
            Dict[str, Any]: Diccionario con todos los campos de la respuesta
        """
        return {
            "success": self.success,
            "request_id": self.request_id,
            "itinerary_id": self.itinerary_id,
            "error": {
                "code": self.error.code,
                "message": self.error.message,
                "diagnosis": {
                    "primary_issue": self.error.diagnosis.primary_issue,
                    "details": self.error.diagnosis.details,
                    "constraints_violated": self.error.diagnosis.constraints_violated
                },
                "suggestions": [
                    {
                        "action": suggestion.action,
                        "description": suggestion.description,
                        "example": suggestion.example,
                        "impact": suggestion.impact,
                        "reason": suggestion.reason
                    }
                    for suggestion in self.error.suggestions
                ],
                "alternative_options": {
                    "relaxed_solution_available": self.error.alternative_options.relaxed_solution_available,
                    "retry_recommended": self.error.alternative_options.retry_recommended,
                    "fallback_mode": self.error.alternative_options.fallback_mode
                }
            },
            "solver_stats": {
                "solution_status": self.solver_stats.solution_status,
                "solve_time_seconds": self.solver_stats.solve_time_seconds,
                "candidates_evaluated": self.solver_stats.candidates_evaluated,
                "feasibility_checks_performed": self.solver_stats.feasibility_checks_performed
            },
            "metadata": {
                "generated_at": self.metadata.generated_at,
                "processor": self.metadata.processor,
                "optimization_model": self.metadata.optimization_model
            }
        }

    class Config:
        """Configuración adicional del modelo"""
        json_schema_extra = {
            "title": "Optimization Error Response",
            "description": "Response when optimization fails"
        }


class HealthResponse(BaseModel):
    """
    Respuesta para el endpoint de health check.
    """
    status: str = Field("healthy", description="Estado del servicio")
    service: str = Field("flask-optimizer", description="Nombre del servicio")
    version: str = Field("1.0.0", description="Versión del servicio")
    timestamp: str = Field(..., description="Timestamp del health check")

    @validator('timestamp')
    def validate_timestamp(cls, v):
        """Valida formato ISO 8601 del timestamp"""
        try:
            datetime.fromisoformat(v.replace('Z', '+00:00'))
            return v
        except ValueError:
            raise ValueError(f"Formato de timestamp inválido: {v}. Debe ser ISO 8601")

    class Config:
        """Configuración adicional del modelo"""
        json_schema_extra = {
            "example": {
                "status": "healthy",
                "service": "flask-optimizer",
                "version": "1.0.0",
                "timestamp": "2025-10-15T14:30:45.123Z"
            }
        }

