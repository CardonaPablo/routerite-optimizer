"""
Modelos Pydantic para la respuesta de optimización de actividades.

Define la estructura de la respuesta que Flask envía de vuelta a NestJS
después de optimizar el orden y horarios de las actividades.
"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


# ============================================================================
# Resultado de Actividad Optimizada
# ============================================================================

class ActivityTiming(BaseModel):
    """Información de timing para una actividad optimizada."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "start_time": "09:00",
                "end_time": "11:00",
                "duration_minutes": 120,
                "travel_time_from_previous": 15,
                "travel_distance_from_previous": 5400
            }
        }
    )

    start_time: str = Field(..., description="Hora de inicio en formato HH:MM")
    end_time: str = Field(..., description="Hora de fin en formato HH:MM")
    duration_minutes: int = Field(..., ge=0, description="Duración en minutos")
    travel_time_from_previous: int = Field(
        ...,
        ge=0,
        description="Tiempo de viaje desde actividad anterior (minutos)"
    )
    travel_distance_from_previous: int = Field(
        ...,
        ge=0,
        description="Distancia desde actividad anterior (metros)"
    )


class OptimizedActivityResult(BaseModel):
    """Resultado de una actividad optimizada."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": 1,
                "sequence": 1,
                "timing": {
                    "start_time": "09:00",
                    "end_time": "11:00",
                    "duration_minutes": 120,
                    "travel_time_from_previous": 0,
                    "travel_distance_from_previous": 0
                }
            }
        }
    )

    id: int = Field(..., description="ID de la actividad original")
    sequence: int = Field(..., ge=0, description="Nueva secuencia en la ruta")
    timing: ActivityTiming = Field(..., description="Información de horarios")


# ============================================================================
# Estadísticas y Resumen
# ============================================================================

class TimeStats(BaseModel):
    """Estadísticas de tiempo del itinerario optimizado."""

    first_start: str = Field(..., description="Hora de inicio primera actividad (HH:MM)")
    last_end: str = Field(..., description="Hora de fin última actividad (HH:MM)")
    total_duration_minutes: int = Field(
        ...,
        ge=0,
        description="Duración total del itinerario (minutos)"
    )
    total_visit_time_minutes: int = Field(
        ...,
        ge=0,
        description="Tiempo total de visitas (minutos)"
    )
    total_travel_time_minutes: int = Field(
        ...,
        ge=0,
        description="Tiempo total de viajes (minutos)"
    )
    time_utilization: float = Field(
        ...,
        ge=0,
        le=100,
        description="Porcentaje de utilización del tiempo disponible"
    )


class TravelStats(BaseModel):
    """Estadísticas de viaje del itinerario optimizado."""

    total_distance_meters: int = Field(
        ...,
        ge=0,
        description="Distancia total recorrida (metros)"
    )
    average_travel_time_minutes: float = Field(
        ...,
        ge=0,
        description="Tiempo promedio de viaje entre actividades (minutos)"
    )
    max_travel_time_minutes: int = Field(
        ...,
        ge=0,
        description="Tiempo máximo de viaje entre actividades (minutos)"
    )


class OptimizationSummary(BaseModel):
    """Resumen del itinerario optimizado."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "activities_count": 5,
                "time_stats": {
                    "first_start": "09:00",
                    "last_end": "18:00",
                    "total_duration_minutes": 540,
                    "total_visit_time_minutes": 450,
                    "total_travel_time_minutes": 90,
                    "time_utilization": 95.5
                },
                "travel_stats": {
                    "total_distance_meters": 15000,
                    "average_travel_time_minutes": 18.0,
                    "max_travel_time_minutes": 30
                }
            }
        }
    )

    activities_count: int = Field(..., ge=0, description="Número de actividades")
    time_stats: TimeStats = Field(..., description="Estadísticas de tiempo")
    travel_stats: TravelStats = Field(..., description="Estadísticas de viaje")


# ============================================================================
# Información de Optimización
# ============================================================================

class OptimizationImprovements(BaseModel):
    """Mejoras logradas por la optimización."""

    travel_time_reduction: float = Field(
        ...,
        description="Reducción de tiempo de viaje (porcentaje)"
    )
    time_utilization_improvement: float = Field(
        ...,
        description="Mejora en utilización del tiempo (porcentaje)"
    )


class OptimizationInfo(BaseModel):
    """Información sobre el proceso de optimización."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "solution_status": "OPTIMAL",
                "objective_value": 12500,
                "solve_time_seconds": 2.5,
                "algorithm": "GUIDED_LOCAL_SEARCH",
                "improvements": {
                    "travel_time_reduction": 25.5,
                    "time_utilization_improvement": 15.2
                }
            }
        }
    )

    solution_status: str = Field(..., description="Estado de la solución")
    objective_value: float = Field(..., description="Valor objetivo alcanzado")
    solve_time_seconds: float = Field(..., ge=0, description="Tiempo de resolución")
    algorithm: str = Field(..., description="Algoritmo utilizado")
    improvements: OptimizationImprovements = Field(..., description="Mejoras logradas")


# ============================================================================
# Metadata de Respuesta
# ============================================================================

class ResponseMetadata(BaseModel):
    """Metadata de la respuesta."""

    generated_at: str = Field(..., description="Timestamp de generación (ISO 8601)")
    processor: str = Field(default="RouteRite Optimizer", description="Procesador")
    optimization_model: str = Field(
        default="OR-Tools TSP",
        description="Modelo de optimización usado"
    )


# ============================================================================
# Respuestas de Optimización
# ============================================================================

class ActivityOptimizationSuccessResponse(BaseModel):
    """Respuesta exitosa de optimización de actividades."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "request_id": "req_123456",
                "itinerary_id": 123,
                "optimized_activities": [
                    {
                        "id": 1,
                        "sequence": 0,
                        "timing": {
                            "start_time": "09:00",
                            "end_time": "11:00",
                            "duration_minutes": 120,
                            "travel_time_from_previous": 0,
                            "travel_distance_from_previous": 0
                        }
                    }
                ],
                "summary": {
                    "activities_count": 5,
                    "time_stats": {
                        "first_start": "09:00",
                        "last_end": "18:00",
                        "total_duration_minutes": 540,
                        "total_visit_time_minutes": 450,
                        "total_travel_time_minutes": 90,
                        "time_utilization": 95.5
                    },
                    "travel_stats": {
                        "total_distance_meters": 15000,
                        "average_travel_time_minutes": 18.0,
                        "max_travel_time_minutes": 30
                    }
                },
                "optimization_info": {
                    "solution_status": "OPTIMAL",
                    "objective_value": 12500,
                    "solve_time_seconds": 2.5,
                    "algorithm": "GUIDED_LOCAL_SEARCH",
                    "improvements": {
                        "travel_time_reduction": 25.5,
                        "time_utilization_improvement": 15.2
                    }
                },
                "metadata": {
                    "generated_at": "2025-10-25T09:00:00Z",
                    "processor": "RouteRite Optimizer",
                    "optimization_model": "OR-Tools TSP"
                }
            }
        }
    )

    success: bool = Field(default=True, description="Indica éxito")
    request_id: str = Field(..., description="ID de la solicitud")
    itinerary_id: int = Field(..., description="ID del itinerario")
    optimized_activities: List[OptimizedActivityResult] = Field(
        ...,
        description="Lista de actividades optimizadas"
    )
    summary: OptimizationSummary = Field(..., description="Resumen del itinerario")
    optimization_info: OptimizationInfo = Field(
        ...,
        description="Información del proceso de optimización"
    )
    metadata: ResponseMetadata = Field(..., description="Metadata de la respuesta")


# ============================================================================
# Respuesta de Error
# ============================================================================

class OptimizationError(BaseModel):
    """Información de error en la optimización."""

    code: str = Field(..., description="Código de error")
    message: str = Field(..., description="Mensaje de error")
    details: str = Field(..., description="Detalles adicionales")
    suggestions: List[str] = Field(
        default_factory=list,
        description="Sugerencias para resolver el error"
    )


class ActivityOptimizationErrorResponse(BaseModel):
    """Respuesta de error en optimización de actividades."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": False,
                "request_id": "req_123456",
                "itinerary_id": 123,
                "error": {
                    "code": "INSUFFICIENT_TIME",
                    "message": "No hay suficiente tiempo para completar todas las actividades",
                    "details": "La duración total de actividades (600 min) excede la ventana disponible (540 min)",
                    "suggestions": [
                        "Reducir la duración de algunas actividades",
                        "Extender la ventana de tiempo del itinerario",
                        "Eliminar algunas actividades del itinerario"
                    ]
                }
            }
        }
    )

    success: bool = Field(default=False, description="Indica fallo")
    request_id: str = Field(..., description="ID de la solicitud")
    itinerary_id: int = Field(..., description="ID del itinerario")
    error: OptimizationError = Field(..., description="Información del error")
