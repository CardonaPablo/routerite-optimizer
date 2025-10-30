"""
Modelos Pydantic para optimización de actividades existentes.

Estos modelos definen la estructura para el endpoint que optimiza el orden
y horarios de actividades ya seleccionadas en un itinerario.
"""

from typing import Optional, List, Dict, Any
from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
    ConfigDict
)
from app.utils.time_utils import is_valid_time_format, calculate_minutes_difference
from app.utils.validation import validate_date_format


# ============================================================================
# Modelos de Actividad a Optimizar
# ============================================================================

class ActivityLocation(BaseModel):
    """Ubicación de una actividad."""

    lat: float = Field(..., ge=-90, le=90, description="Latitud")
    lng: float = Field(..., ge=-180, le=180, description="Longitud")


class ActivityCategory(BaseModel):
    """Categoría de una actividad."""

    id: str = Field(..., min_length=1, description="ID de categoría")
    name: str = Field(..., min_length=1, description="Nombre de categoría")


class ActivityToOptimize(BaseModel):
    """Actividad existente a optimizar."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": 1,
                "name": "Zoológico Guadalajara",
                "description": "Zoológico con gran variedad de especies",
                "location": {"lat": 20.73277, "lng": -103.393265},
                "category": {"id": "4bf58dd8d48988d17b941735", "name": "Zoo"},
                "estimated_duration": 120,
                "estimated_cost": 300.0,
                "rating": 8.8,
                "current_sequence": 1,
                "place_data": {
                    "fsq_id": "4c1f85fd63750f47523cbb67",
                    "hours": {
                        "display": "09:00 - 18:00",
                        "is_open": True,
                        "opening_time": "09:00",
                        "closing_time": "18:00"
                    }
                }
            }
        }
    )

    id: int = Field(..., description="ID de la actividad")
    name: str = Field(..., min_length=1, description="Nombre del lugar")
    description: str = Field(default="", description="Descripción del lugar")
    location: ActivityLocation = Field(..., description="Ubicación del lugar")
    category: ActivityCategory = Field(..., description="Categoría")
    estimated_duration: int = Field(
        ...,
        description="Duración estimada en minutos"
    )
    estimated_cost: float = Field(..., ge=0, description="Costo estimado en MXN")
    rating: Optional[float] = Field(
        None,
        ge=0,
        le=10,
        description="Rating del lugar (0-10)"
    )
    current_sequence: Optional[int] = Field(
        None,
        ge=0,
        description="Secuencia actual (si existe)"
    )
    place_data: Dict[str, Any] = Field(
        ...,
        description="Datos completos del lugar (incluyendo horarios)"
    )


# ============================================================================
# Modelos de Configuración del Itinerario
# ============================================================================

class ItineraryOrigin(BaseModel):
    """Punto de origen del itinerario."""

    lat: float = Field(..., ge=-90, le=90, description="Latitud")
    lng: float = Field(..., ge=-180, le=180, description="Longitud")


class ItineraryTimeWindow(BaseModel):
    """Ventana de tiempo del itinerario."""

    start: str = Field(..., description="Hora de inicio en formato HH:MM")
    end: str = Field(..., description="Hora de fin en formato HH:MM")
    total_minutes: int = Field(
        ...,
        ge=60,
        description="Duración total en minutos"
    )

    @field_validator('start', 'end')
    @classmethod
    def validate_time_format(cls, v):
        """Validar formato de hora."""
        if not is_valid_time_format(v):
            raise ValueError(f'Formato de hora inválido: {v}. Usar HH:MM')
        return v

    @model_validator(mode='after')
    def validate_time_consistency(self):
        """Validar coherencia de tiempos."""
        calculated = calculate_minutes_difference(self.start, self.end)
        if calculated <= 0:
            raise ValueError('La hora de fin debe ser posterior a la de inicio')

        # Permitir tolerancia de ±5 minutos
        if abs(calculated - self.total_minutes) > 5:
            self.total_minutes = calculated

        return self


class ItineraryBudget(BaseModel):
    """Información de presupuesto del itinerario."""

    total: float = Field(..., gt=0, description="Presupuesto total en MXN")
    avg_per_activity: float = Field(
        ...,
        gt=0,
        description="Presupuesto promedio por actividad"
    )


class ItineraryInfo(BaseModel):
    """Información del itinerario a optimizar."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": 123,
                "date": "2025-10-25",
                "origin": {"lat": 20.6597, "lng": -103.3496},
                "time_window": {
                    "start": "09:00",
                    "end": "18:00",
                    "total_minutes": 540
                },
                "budget": {
                    "total": 1500.0,
                    "avg_per_activity": 300.0
                }
            }
        }
    )

    id: int = Field(..., description="ID del itinerario")
    date: str = Field(..., description="Fecha del itinerario (YYYY-MM-DD)")
    origin: ItineraryOrigin = Field(..., description="Punto de origen")
    time_window: ItineraryTimeWindow = Field(..., description="Ventana de tiempo")
    budget: ItineraryBudget = Field(..., description="Presupuesto")

    @field_validator('date')
    @classmethod
    def validate_date(cls, v):
        """Validar formato de fecha."""
        if not validate_date_format(v):
            raise ValueError(f'Formato de fecha inválido: {v}. Usar YYYY-MM-DD')
        return v


# ============================================================================
# Opciones de Optimización
# ============================================================================

class OptimizationOptions(BaseModel):
    """Opciones para la optimización de actividades."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "preserve_order": False,
                "minimize_travel_time": True,
                "balance_timing": True
            }
        }
    )

    preserve_order: bool = Field(
        default=False,
        description="Si debe preservar el orden actual (ignorado en implementación)"
    )
    minimize_travel_time: bool = Field(
        default=True,
        description="Si debe minimizar el tiempo de viaje"
    )
    balance_timing: bool = Field(
        default=True,
        description="Si debe respetar duraciones estimadas"
    )


# ============================================================================
# Metadata
# ============================================================================

class OptimizationMetadata(BaseModel):
    """Metadata de la solicitud."""

    request_id: str = Field(..., min_length=1, description="ID único de la solicitud")
    timestamp: str = Field(..., description="Timestamp ISO 8601")


# ============================================================================
# Payload Principal
# ============================================================================

class ActivityOptimizationPayload(BaseModel):
    """Payload completo para optimización de actividades."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "itinerary": {
                    "id": 123,
                    "date": "2025-10-25",
                    "origin": {"lat": 20.6597, "lng": -103.3496},
                    "time_window": {
                        "start": "09:00",
                        "end": "18:00",
                        "total_minutes": 540
                    },
                    "budget": {
                        "total": 1500.0,
                        "avg_per_activity": 300.0
                    }
                },
                "activities": [
                    {
                        "id": 1,
                        "name": "Actividad 1",
                        "description": "Descripción",
                        "location": {"lat": 20.73, "lng": -103.39},
                        "category": {"id": "cat1", "name": "Categoría 1"},
                        "estimated_duration": 120,
                        "estimated_cost": 300.0,
                        "rating": 8.8,
                        "current_sequence": 1,
                        "place_data": {}
                    }
                ],
                "options": {
                    "preserve_order": False,
                    "minimize_travel_time": True,
                    "balance_timing": True
                },
                "metadata": {
                    "request_id": "req_123456",
                    "timestamp": "2025-10-25T09:00:00Z"
                }
            }
        }
    )

    itinerary: ItineraryInfo = Field(..., description="Información del itinerario")
    activities: List[ActivityToOptimize] = Field(
        ...,
        min_length=2,
        description="Lista de actividades a optimizar (mínimo 2)"
    )
    options: OptimizationOptions = Field(
        default_factory=OptimizationOptions,
        description="Opciones de optimización"
    )
    metadata: OptimizationMetadata = Field(..., description="Metadata de la solicitud")

    @model_validator(mode='after')
    def validate_activities_consistency(self):
        """Validar consistencia de las actividades."""
        # Validar que el presupuesto sea suficiente
        total_cost = sum(activity.estimated_cost for activity in self.activities)
        if total_cost > self.itinerary.budget.total * 1.5:  # Margen del 50%
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(
                f'Costo total estimado ({total_cost}) excede significativamente '
                f'el presupuesto ({self.itinerary.budget.total})'
            )

        # Validar que la duración total sea razonable
        total_duration = sum(activity.estimated_duration for activity in self.activities)
        if total_duration > self.itinerary.time_window.total_minutes:
            raise ValueError(
                f'Duración total de actividades ({total_duration} min) excede '
                f'la ventana de tiempo ({self.itinerary.time_window.total_minutes} min). '
                'No hay suficiente tiempo para visitar todas las actividades.'
            )

        return self
