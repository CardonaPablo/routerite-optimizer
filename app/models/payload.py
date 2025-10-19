"""
Modelos Pydantic para el payload de request (entrada).

Estos modelos definen la estructura del payload que NestJS envía a Flask
para la optimización de itinerarios.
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
from app.utils.validation import validate_url, validate_uuid, validate_date_format


# ============================================================================
# Modelos de Datos Básicos
# ============================================================================

class LocationData(BaseModel):
    """Coordenadas geográficas."""

    lat: float = Field(
        ...,
        ge=-90,
        le=90,
        description="Latitud en grados decimales"
    )
    lng: float = Field(
        ...,
        ge=-180,
        le=180,
        description="Longitud en grados decimales"
    )

    @model_validator(mode='after')
    def validate_not_zero_zero(self):
        """Validar que no sea exactamente (0, 0)."""
        if self.lat == 0 and self.lng == 0:
            raise ValueError('Coordenadas (0, 0) no son válidas')
        return self


class CategoryData(BaseModel):
    """Categoría de un lugar."""

    id: str = Field(..., min_length=1, description="ID de categoría Foursquare")
    name: str = Field(..., min_length=1, description="Nombre de la categoría")

    @field_validator('id', 'name')
    @classmethod
    def strip_whitespace(cls, v):
        """Eliminar espacios en blanco."""
        return v.strip() if isinstance(v, str) else v


class HoursData(BaseModel):
    """Horarios de apertura de un lugar."""

    display: str = Field(..., description="Horario en formato legible")
    is_open: bool = Field(..., description="Indica si está abierto")
    opening_time: Optional[str] = Field(
        None,
        description="Hora de apertura en formato HH:MM"
    )
    closing_time: Optional[str] = Field(
        None,
        description="Hora de cierre en formato HH:MM"
    )

    @field_validator('opening_time', 'closing_time')
    @classmethod
    def validate_time_format(cls, v):
        """Validar formato de hora."""
        if v is not None and not is_valid_time_format(v):
            raise ValueError(f'Formato de hora inválido: {v}. Usar HH:MM')
        return v

    @model_validator(mode='after')
    def validate_hours_consistency(self):
        """Validar coherencia de horarios."""
        if self.is_open:
            if not self.opening_time or not self.closing_time:
                raise ValueError(
                    'Cuando is_open=True, se requieren opening_time y closing_time'
                )
        return self


# ============================================================================
# Modelo de Lugar Candidato
# ============================================================================

class CandidatePlace(BaseModel):
    """Lugar candidato para el itinerario."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "fsq_id": "4c1f85fd63750f47523cbb67",
                "name": "Zoológico Guadalajara",
                "location": {"lat": 20.73277, "lng": -103.393265},
                "category": {"id": "4bf58dd8d48988d17b941735", "name": "Zoo"},
                "rating": 8.8,
                "price_level": 2,
                "distance_from_origin": 8542,
                "score": 87.5,
                "estimated_cost": 300.0,
                "estimated_duration": 120,
                "photos": ["https://example.com/photo1.jpg"],
                "hours": {
                    "display": "09:00 - 18:00",
                    "is_open": True,
                    "opening_time": "09:00",
                    "closing_time": "18:00"
                },
                "description": "Zoológico con gran variedad de especies"
            }
        }
    )

    fsq_id: str = Field(..., min_length=1, description="ID único de Foursquare")
    name: str = Field(..., min_length=1, description="Nombre del lugar")
    location: LocationData = Field(..., description="Ubicación del lugar")
    category: CategoryData = Field(..., description="Categoría principal")
    rating: Optional[float] = Field(
        None,
        ge=0,
        le=10,
        description="Rating del lugar (0-10)"
    )
    price_level: int = Field(
        default=2,
        ge=1,
        le=4,
        description="Nivel de precio (1-4)"
    )
    distance_from_origin: float = Field(
        ...,
        ge=0,
        description="Distancia desde origen en metros"
    )
    score: float = Field(
        ...,
        ge=0,
        le=100,
        description="Score calculado del lugar (0-100)"
    )
    estimated_cost: float = Field(
        ...,
        ge=0,
        description="Costo estimado en MXN"
    )
    estimated_duration: int = Field(
        ...,
        ge=15,
        description="Duración estimada de visita en minutos"
    )
    photos: List[str] = Field(
        default_factory=list,
        description="URLs de fotos del lugar"
    )
    hours: Optional[HoursData] = Field(
        None,
        description="Horarios de apertura"
    )
    description: str = Field(
        default="",
        description="Descripción del lugar"
    )

    @field_validator('photos')
    @classmethod
    def validate_photo_urls(cls, v):
        """Validar que las URLs de fotos son válidas."""
        for url in v:
            if not validate_url(url):
                raise ValueError(f'URL inválida en photos: {url}')
        return v


# ============================================================================
# Modelos de Configuración del Itinerario
# ============================================================================

class OriginData(BaseModel):
    """Punto de partida del itinerario."""

    lat: float = Field(..., ge=-90, le=90, description="Latitud")
    lng: float = Field(..., ge=-180, le=180, description="Longitud")


class TimeWindowData(BaseModel):
    """Ventana de tiempo disponible."""

    start: str = Field(..., description="Hora de inicio en formato HH:MM")
    end: str = Field(..., description="Hora de fin en formato HH:MM")
    total_minutes: int = Field(
        ...,
        ge=180,
        description="Duración total en minutos (mínimo 3 horas)"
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
        """Validar coherencia entre start, end y total_minutes."""
        calculated_minutes = calculate_minutes_difference(self.start, self.end)
        print(f"Calculated minutes: {calculated_minutes}, Provided total_minutes: {self.total_minutes}")

        # Validar que end sea posterior a start
        if calculated_minutes <= 0:
            raise ValueError('La hora de fin debe ser posterior a la de inicio')

        # Permitir tolerancia de ±5 minutos
        if abs(calculated_minutes - self.total_minutes) > 5:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(
                f'total_minutes ({self.total_minutes}) difiere de diferencia calculada '
                f'({calculated_minutes}). Ajustando automáticamente.'
            )
            # Ajustar al valor calculado
            self.total_minutes = calculated_minutes

        return self


class BudgetData(BaseModel):
    """Información de presupuesto."""

    total: float = Field(..., gt=0, description="Presupuesto total del día en MXN")
    avg_per_activity: float = Field(
        ...,
        gt=0,
        description="Presupuesto promedio por actividad"
    )
    max_per_activity: float = Field(
        ...,
        gt=0,
        description="Máximo por actividad individual"
    )

    @model_validator(mode='after')
    def validate_budget_consistency(self):
        """Validar coherencia de presupuesto."""
        if self.max_per_activity > self.total:
            raise ValueError(
                f'max_per_activity ({self.max_per_activity}) no puede ser mayor '
                f'que total ({self.total})'
            )

        # Warning si avg * 5 no es cercano a total
        expected_total = self.avg_per_activity * 5
        if abs(expected_total - self.total) > self.total * 0.2:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(
                f'avg_per_activity * 5 ({expected_total:.2f}) difiere '
                f'significativamente de total ({self.total:.2f})'
            )

        return self


class ActivitiesConstraints(BaseModel):
    """Restricciones sobre número de actividades."""

    min: int = Field(default=3, ge=1, description="Mínimo de actividades")
    max: int = Field(default=7, le=10, description="Máximo de actividades")
    target: int = Field(default=5, description="Número objetivo de actividades")

    @model_validator(mode='after')
    def validate_order(self):
        """Validar que min <= target <= max."""
        if not (self.min <= self.target <= self.max):
            raise ValueError(
                f'Debe cumplirse: min ({self.min}) <= target ({self.target}) '
                f'<= max ({self.max})'
            )
        return self


class TravelConstraints(BaseModel):
    """Restricciones sobre tiempo de viaje."""

    max_travel_time_between: int = Field(
        default=30,
        gt=0,
        le=120,
        description="Minutos máximos entre dos lugares consecutivos"
    )
    total_travel_time_budget: int = Field(
        ...,
        gt=0,
        description="Minutos totales máximos de viaje en el día"
    )


class ConstraintsData(BaseModel):
    """Todas las restricciones del itinerario."""

    activities: ActivitiesConstraints
    travel: TravelConstraints


class PreferencesData(BaseModel):
    """Preferencias del usuario."""

    experience_type_ids: List[str] = Field(
        ...,
        min_length=1,
        description="IDs de tipos de experiencia deseados"
    )
    prioritize_quality: bool = Field(
        default=True,
        description="Priorizar calidad sobre cantidad"
    )
    balance_categories: bool = Field(
        default=True,
        description="Balancear entre tipos de experiencia"
    )

    @field_validator('experience_type_ids')
    @classmethod
    def validate_experience_ids(cls, v):
        """Validar que los IDs no estén vacíos."""
        cleaned = [id.strip() for id in v if id.strip()]
        if not cleaned:
            raise ValueError('experience_type_ids no puede estar vacío')
        return cleaned


class ItineraryData(BaseModel):
    """Información completa del itinerario."""

    id: int = Field(..., description="ID del itinerario en la base de datos")
    date: str = Field(..., description="Fecha del itinerario en formato YYYY-MM-DD")
    origin: OriginData = Field(..., description="Punto de partida")
    time_window: TimeWindowData = Field(..., description="Ventana de tiempo")
    budget: BudgetData = Field(..., description="Información de presupuesto")
    constraints: ConstraintsData = Field(..., description="Restricciones")
    preferences: PreferencesData = Field(..., description="Preferencias")

    @field_validator('date')
    @classmethod
    def validate_date_format(cls, v):
        """Validar formato de fecha."""
        if not validate_date_format(v):
            raise ValueError(f'Formato de fecha inválido: {v}. Usar YYYY-MM-DD')
        return v


# ============================================================================
# Modelo Principal de Request
# ============================================================================

class OptimizationPayload(BaseModel):
    """Payload completo para optimización de itinerario."""

    model_config = ConfigDict(
        json_schema_extra={
            "title": "Optimization Request Payload",
            "description": "Payload completo para solicitud de optimización de itinerario"
        }
    )

    itinerary: ItineraryData = Field(..., description="Datos del itinerario")
    candidate_places: List[CandidatePlace] = Field(
        ...,
        min_length=5,
        max_length=100,
        description="Lista de lugares candidatos (5-100)"
    )
    metadata: Dict[str, Any] = Field(..., description="Metadata del request")

    @field_validator('candidate_places')
    @classmethod
    def validate_candidates_count(cls, v):
        """Validar número de candidatos."""
        if len(v) < 5:
            raise ValueError('Se requieren al menos 5 lugares candidatos')
        if len(v) > 100:
            raise ValueError('Máximo 100 lugares candidatos permitidos')
        return v

    @model_validator(mode='after')
    def validate_metadata_structure(self):
        """Validar estructura de metadata."""
        required_fields = ['request_id', 'destination', 'travelers_count', 'timestamp']

        for field in required_fields:
            if field not in self.metadata:
                raise ValueError(f'metadata debe incluir campo requerido: {field}')

        # Validar request_id - puede ser UUID o string regular
        # Nota: Adaptado para compatibilidad con la interfaz TypeScript que espera string
        if not isinstance(self.metadata['request_id'], str) or not self.metadata['request_id'].strip():
            raise ValueError('metadata.request_id debe ser un string válido')

        # Validar travelers_count
        if not isinstance(self.metadata['travelers_count'], int) or \
                self.metadata['travelers_count'] < 1:
            raise ValueError('metadata.travelers_count debe ser entero >= 1')

        return self

    def get_request_id(self) -> str:
        """Obtener request_id del metadata."""
        return self.metadata['request_id']

    def get_place_by_fsq_id(self, fsq_id: str) -> Optional[CandidatePlace]:
        """Buscar lugar por fsq_id."""
        for place in self.candidate_places:
            if place.fsq_id == fsq_id:
                return place
        return None

    def get_destination(self) -> str:
        """Obtener destino del metadata."""
        return self.metadata['destination']

    def get_travelers_count(self) -> int:
        """Obtener número de viajeros del metadata."""
        return self.metadata['travelers_count']