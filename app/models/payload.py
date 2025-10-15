"""
Modelos Pydantic para la validación de datos de entrada (payload).
Define la estructura de datos que el servicio NestJS enviará al optimizador Flask.
"""
import re
import uuid
from datetime import datetime
from typing import List, Optional, Any, Dict
from pydantic import BaseModel, Field, validator, root_validator

from app.utils.time_utils import is_valid_time_format, calculate_minutes_difference


class LocationData(BaseModel):
    """
    Representa coordenadas geográficas para una ubicación.
    """
    lat: float = Field(..., ge=-90, le=90, description="Latitud en grados decimales")
    lng: float = Field(..., ge=-180, le=180, description="Longitud en grados decimales")

    @validator('lat', 'lng')
    def validate_coordinates(cls, v, values, **kwargs):
        """Valida que las coordenadas no sean exactamente (0,0)"""
        field_name = kwargs.get('field').name

        if field_name == 'lng' and 'lat' in values:
            if abs(values['lat']) < 1e-10 and abs(v) < 1e-10:
                raise ValueError("Las coordenadas (0,0) no son válidas para una ubicación")
        return v


class CategoryData(BaseModel):
    """
    Representa la categoría de un lugar.
    """
    id: str = Field(..., min_length=1, description="ID de categoría de Foursquare")
    name: str = Field(..., min_length=1, description="Nombre de la categoría")

    @validator('id', 'name')
    def strip_whitespace(cls, v):
        """Elimina espacios en blanco al inicio y final"""
        if isinstance(v, str):
            return v.strip()
        return v


class HoursData(BaseModel):
    """
    Representa los horarios de apertura de un lugar.
    """
    display: str = Field(..., description="Horario en formato legible")
    is_open: bool = Field(..., description="Indica si el lugar está abierto en la fecha/hora del itinerario")
    opening_time: Optional[str] = Field(None, description="Hora de apertura en formato HH:MM")
    closing_time: Optional[str] = Field(None, description="Hora de cierre en formato HH:MM")

    @validator('opening_time', 'closing_time')
    def validate_time_format(cls, v):
        """Valida que los horarios tengan formato HH:MM"""
        if v is not None and not is_valid_time_format(v):
            raise ValueError(f"Formato de hora inválido: {v}. Debe ser HH:MM")
        return v

    @root_validator
    def validate_hours_consistency(cls, values):
        """Valida consistencia entre is_open, opening_time y closing_time"""
        is_open = values.get('is_open')
        opening = values.get('opening_time')
        closing = values.get('closing_time')

        if is_open and (opening is None or closing is None):
            raise ValueError("Si el lugar está abierto, debe proporcionar horarios de apertura y cierre")

        if opening and closing:
            # Verificar que closing > opening (considerando cruce de medianoche)
            diff_minutes = calculate_minutes_difference(opening, closing)
            if diff_minutes <= 0:
                # Si la diferencia es negativa o cero, podría ser un lugar abierto 24h
                # o un error en los datos
                if diff_minutes == 0:
                    raise ValueError("Los horarios de apertura y cierre no pueden ser iguales")

        return values


class CandidatePlace(BaseModel):
    """
    Representa un lugar candidato para incluir en el itinerario.
    """
    fsq_id: str = Field(..., description="Identificador único de Foursquare")
    name: str = Field(..., min_length=1, description="Nombre del lugar")
    location: LocationData = Field(..., description="Coordenadas geográficas")
    category: CategoryData = Field(..., description="Categoría principal del lugar")
    rating: Optional[float] = Field(None, ge=0, le=10, description="Calificación del lugar (0-10)")
    price_level: int = Field(2, ge=1, le=4, description="Nivel de precio (1-4)")
    distance_from_origin: float = Field(..., ge=0, description="Distancia desde el origen en metros")
    score: float = Field(..., ge=0, le=100, description="Puntuación calculada (0-100)")
    estimated_cost: float = Field(..., ge=0, description="Costo estimado en MXN")
    estimated_duration: int = Field(..., ge=15, description="Duración estimada de visita en minutos")
    photos: List[str] = Field(default_factory=list, description="URLs de fotos del lugar")
    hours: Optional[HoursData] = Field(None, description="Información de horarios")
    description: str = Field("", description="Descripción del lugar")

    @validator('photos')
    def validate_photo_urls(cls, v):
        """Valida que las URLs de fotos tengan formato correcto"""
        for url in v:
            if not url.startswith(('http://', 'https://')):
                raise ValueError(f"URL inválida: {url}. Debe comenzar con http:// o https://")
        return v

    class Config:
        """Configuración del modelo con ejemplo"""
        json_schema_extra = {
            "example": {
                "fsq_id": "4c1f85fd63750f47523cbb67",
                "name": "Zoológico Guadalajara",
                "location": {
                    "lat": 20.6736,
                    "lng": -103.3501
                },
                "category": {
                    "id": "16006",
                    "name": "Zoo"
                },
                "rating": 8.7,
                "price_level": 2,
                "distance_from_origin": 3500,
                "score": 85.5,
                "estimated_cost": 250,
                "estimated_duration": 120,
                "photos": [
                    "https://fastly.4sqi.net/img/general/612x612/655018_Zp5XXOiX4pe1rQd_7QF6Cdd-bKzJ5kLgKEPiH4KnmNE.jpg"
                ],
                "hours": {
                    "display": "10:00 - 18:00",
                    "is_open": True,
                    "opening_time": "10:00",
                    "closing_time": "18:00"
                },
                "description": "El Zoológico Guadalajara es uno de los más importantes de México."
            }
        }


class OriginData(BaseModel):
    """
    Punto de partida del itinerario.
    """
    lat: float = Field(..., ge=-90, le=90, description="Latitud en grados decimales")
    lng: float = Field(..., ge=-180, le=180, description="Longitud en grados decimales")

    @validator('lat', 'lng')
    def validate_coordinates(cls, v, values, **kwargs):
        """Valida que las coordenadas no sean exactamente (0,0)"""
        field_name = kwargs.get('field').name

        if field_name == 'lng' and 'lat' in values:
            if abs(values['lat']) < 1e-10 and abs(v) < 1e-10:
                raise ValueError("Las coordenadas (0,0) no son válidas como origen")
        return v


class TimeWindowData(BaseModel):
    """
    Ventana de tiempo disponible para el itinerario.
    """
    start: str = Field(..., description="Hora de inicio en formato HH:MM")
    end: str = Field(..., description="Hora de fin en formato HH:MM")
    total_minutes: int = Field(..., ge=180, description="Duración total en minutos (mínimo 3 horas)")

    @validator('start', 'end')
    def validate_time_format(cls, v):
        """Valida formato de hora HH:MM"""
        if not is_valid_time_format(v):
            raise ValueError(f"Formato de hora inválido: {v}. Debe ser HH:MM")
        return v

    @root_validator
    def validate_time_window_consistency(cls, values):
        """Valida consistencia entre start, end y total_minutes"""
        start = values.get('start')
        end = values.get('end')
        total_minutes = values.get('total_minutes')

        if not all([start, end, total_minutes]):
            return values  # Deja que otros validadores manejen los campos faltantes

        # Calcular minutos entre inicio y fin
        calculated_minutes = calculate_minutes_difference(start, end)

        # Verificar que end > start
        if calculated_minutes <= 0:
            raise ValueError(f"La hora de fin debe ser posterior a la hora de inicio")

        # Verificar que total_minutes es aproximadamente igual a la diferencia calculada
        # Permitir una tolerancia de ±5 minutos
        if abs(calculated_minutes - total_minutes) > 5:
            # Ajustar automáticamente el valor de total_minutes
            values['total_minutes'] = calculated_minutes

        return values


class BudgetData(BaseModel):
    """
    Información de presupuesto para el itinerario.
    """
    total: float = Field(..., gt=0, description="Presupuesto total para el día en MXN")
    avg_per_activity: float = Field(..., gt=0, description="Presupuesto promedio por actividad en MXN")
    max_per_activity: float = Field(..., gt=0, description="Presupuesto máximo por actividad individual en MXN")

    @root_validator
    def validate_budget_consistency(cls, values):
        """Valida consistencia entre total, avg_per_activity y max_per_activity"""
        total = values.get('total')
        avg = values.get('avg_per_activity')
        max_per = values.get('max_per_activity')

        if not all([total, avg, max_per]):
            return values  # Deja que otros validadores manejen los campos faltantes

        # Validar que max_per_activity <= total
        if max_per > total:
            raise ValueError(f"El presupuesto máximo por actividad ({max_per}) no puede ser mayor que el total ({total})")

        # Verificar que avg * 5 es aproximadamente total (asumiendo ~5 actividades)
        # Solo es una advertencia, no un error
        if abs(avg * 5 - total) / total > 0.3:  # Más de 30% de diferencia
            import logging
            logger = logging.getLogger('flask-optimizer')
            logger.warning(
                f"El presupuesto promedio por actividad ({avg}) multiplicado por un número razonable de actividades "
                f"no se aproxima al presupuesto total ({total}). Esto podría indicar un problema en los datos."
            )

        return values


class ActivitiesConstraints(BaseModel):
    """
    Restricciones sobre el número de actividades en el itinerario.
    """
    min: int = Field(3, ge=1, description="Número mínimo de actividades")
    max: int = Field(7, le=10, description="Número máximo de actividades")
    target: int = Field(5, description="Número objetivo de actividades")

    @root_validator
    def validate_constraints_order(cls, values):
        """Valida que min <= target <= max"""
        min_activities = values.get('min')
        max_activities = values.get('max')
        target = values.get('target')

        if not all([min_activities, max_activities, target]):
            return values  # Deja que otros validadores manejen los campos faltantes

        # Ajustar automáticamente si hay inconsistencias
        if min_activities > max_activities:
            # Intercambiar valores
            values['min'] = max_activities
            values['max'] = min_activities
            min_activities, max_activities = max_activities, min_activities

        # Ajustar target si está fuera de rango
        if target < min_activities:
            values['target'] = min_activities
        elif target > max_activities:
            values['target'] = max_activities

        return values


class TravelConstraints(BaseModel):
    """
    Restricciones sobre el tiempo de viaje entre lugares.
    """
    max_travel_time_between: int = Field(
        30, gt=0, le=120,
        description="Tiempo máximo de viaje entre dos lugares consecutivos (minutos)"
    )
    total_travel_time_budget: int = Field(
        ..., gt=0,
        description="Presupuesto total de tiempo de viaje para el día (minutos)"
    )

    @root_validator
    def validate_travel_constraints(cls, values):
        """Valida que las restricciones de viaje sean coherentes"""
        max_between = values.get('max_travel_time_between')
        total_budget = values.get('total_travel_time_budget')

        if not all([max_between, total_budget]):
            return values  # Deja que otros validadores manejen los campos faltantes

        # Verificar que el presupuesto total es suficiente para al menos 4 traslados
        # (Considerando un mínimo de 5 actividades = 4 traslados entre ellas)
        min_reasonable_budget = 4 * 10  # 4 traslados de mínimo 10 minutos cada uno

        if total_budget < min_reasonable_budget:
            import logging
            logger = logging.getLogger('flask-optimizer')
            logger.warning(
                f"El presupuesto total de tiempo de viaje ({total_budget} minutos) parece insuficiente "
                f"para un itinerario típico. Se recomienda al menos {min_reasonable_budget} minutos."
            )

        return values


class ConstraintsData(BaseModel):
    """
    Agrupa todas las restricciones para el itinerario.
    """
    activities: ActivitiesConstraints = Field(..., description="Restricciones sobre el número de actividades")
    travel: TravelConstraints = Field(..., description="Restricciones sobre tiempos de viaje")


class PreferencesData(BaseModel):
    """
    Preferencias del usuario para el itinerario.
    """
    experience_type_ids: List[str] = Field(
        ..., min_items=1,
        description="Lista de IDs de tipos de experiencia preferidos"
    )
    prioritize_quality: bool = Field(
        True,
        description="Si es True, prioriza calidad sobre cantidad"
    )
    balance_categories: bool = Field(
        True,
        description="Si es True, balancear tipos de experiencia"
    )

    @validator('experience_type_ids')
    def validate_experience_types(cls, v):
        """Valida que los IDs de tipo de experiencia no estén vacíos"""
        if not v:
            raise ValueError("Debe proporcionar al menos un tipo de experiencia")

        for type_id in v:
            if not type_id.strip():
                raise ValueError("Los IDs de tipo de experiencia no pueden estar vacíos")

        return v


class ItineraryData(BaseModel):
    """
    Datos completos del itinerario a optimizar.
    """
    id: int = Field(..., description="ID del itinerario en el sistema")
    date: str = Field(..., description="Fecha del itinerario en formato YYYY-MM-DD")
    origin: OriginData = Field(..., description="Punto de origen del itinerario")
    time_window: TimeWindowData = Field(..., description="Ventana de tiempo disponible")
    budget: BudgetData = Field(..., description="Información de presupuesto")
    constraints: ConstraintsData = Field(..., description="Restricciones del itinerario")
    preferences: PreferencesData = Field(..., description="Preferencias del usuario")

    @validator('date')
    def validate_date_format(cls, v):
        """Valida que la fecha tenga formato YYYY-MM-DD"""
        try:
            date_obj = datetime.strptime(v, "%Y-%m-%d")

            # Validar que la fecha no es en el pasado (opcional)
            today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            if date_obj < today:
                import logging
                logger = logging.getLogger('flask-optimizer')
                logger.warning(f"La fecha del itinerario ({v}) está en el pasado")

            return v
        except ValueError:
            raise ValueError(f"Formato de fecha inválido: {v}. Debe ser YYYY-MM-DD")


class OptimizationPayload(BaseModel):
    """
    Payload completo para la optimización de itinerario.
    """
    itinerary: ItineraryData = Field(..., description="Datos del itinerario a optimizar")
    candidate_places: List[CandidatePlace] = Field(
        ..., min_items=5, max_items=100,
        description="Lista de lugares candidatos para incluir en el itinerario (entre 5 y 100)"
    )
    metadata: Dict[str, Any] = Field(
        ...,
        description="Metadatos adicionales sobre la solicitud"
    )

    @validator('candidate_places')
    def validate_candidate_count(cls, v):
        """Valida que haya suficientes candidatos para formar un itinerario"""
        if len(v) < 5:  # Mínimo requerido
            raise ValueError(f"Número insuficiente de candidatos: {len(v)}. Se requieren al menos 5.")
        if len(v) > 100:  # Máximo por performance
            raise ValueError(f"Demasiados lugares candidatos: {len(v)}. El máximo es 100.")
        return v

    @validator('metadata')
    def validate_metadata(cls, v):
        """Valida la estructura y contenido de los metadatos"""
        required_keys = ['request_id', 'destination', 'travelers_count', 'timestamp']

        # Verificar que estén todas las claves requeridas
        missing_keys = [key for key in required_keys if key not in v]
        if missing_keys:
            raise ValueError(f"Faltan campos requeridos en metadata: {', '.join(missing_keys)}")

        # Validar formato de request_id (debe ser UUID)
        request_id = v.get('request_id')
        try:
            uuid_obj = uuid.UUID(request_id)
            if str(uuid_obj) != request_id:
                raise ValueError()
        except (ValueError, AttributeError, TypeError):
            raise ValueError(f"request_id inválido: {request_id}. Debe ser un UUID válido.")

        # Validar formato de timestamp (ISO 8601)
        timestamp = v.get('timestamp')
        try:
            datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        except (ValueError, AttributeError):
            raise ValueError(f"timestamp inválido: {timestamp}. Debe tener formato ISO 8601.")

        # Validar travelers_count
        travelers = v.get('travelers_count')
        if not isinstance(travelers, int) or travelers < 1:
            raise ValueError(f"travelers_count inválido: {travelers}. Debe ser un entero positivo.")

        return v

    def get_request_id(self) -> str:
        """Método helper para obtener el ID de solicitud"""
        return self.metadata.get('request_id')

    def get_place_by_fsq_id(self, fsq_id: str) -> Optional[CandidatePlace]:
        """
        Búsqueda rápida de un lugar por su ID de Foursquare

        Args:
            fsq_id: ID de Foursquare del lugar

        Returns:
            CandidatePlace si se encuentra, None en caso contrario
        """
        for place in self.candidate_places:
            if place.fsq_id == fsq_id:
                return place
        return None

    class Config:
        """Configuración adicional del modelo"""
        json_schema_extra = {
            "title": "Optimization Request Payload",
            "description": "Complete payload for itinerary optimization"
        }
