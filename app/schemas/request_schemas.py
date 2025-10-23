# app/schemas/request_schemas.py - REQUEST VALIDATION CON PYDANTIC V2

from pydantic import BaseModel, Field, field_validator, ValidationError
from typing import List, Dict, Optional, Any, Tuple


class LocationModel(BaseModel):
    """Modelo para ubicación geográfica"""
    latitude: float = Field(..., ge=-90, le=90, description="Latitud")
    longitude: float = Field(..., ge=-180, le=180, description="Longitud")
    name: str = Field(..., min_length=1, max_length=200, description="Nombre del lugar")


class CandidateModel(BaseModel):
    """Modelo para lugar candidato"""
    id: str = Field(..., description="ID único del lugar")
    name: str = Field(..., min_length=1, max_length=200)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    score: int = Field(default=50, ge=0, le=100, description="Score del lugar (0-100)")
    cost: float = Field(default=0, ge=0, description="Costo en moneda local")
    duration_minutes: int = Field(default=60, ge=15, le=480, description="Duración de visita en minutos")
    opening_time: str = Field(default="00:00", pattern=r'^([01]\d|2[0-3]):([0-5]\d)$', description="Horario apertura HH:MM")
    closing_time: str = Field(default="23:59", pattern=r'^([01]\d|2[0-3]):([0-5]\d)$', description="Horario cierre HH:MM")
    experience_type: str = Field(default="general", description="Tipo de experiencia")

    @field_validator('closing_time')
    @classmethod
    def validate_closing_after_opening(cls, v: str, info) -> str:
        """
        Validar horarios de apertura/cierre.
        Permite casos especiales:
        - Lugares 24 horas (opening_time = "00:00", closing_time = "23:59")
        - Lugares que cierran después de medianoche (closing_time < opening_time)
        """
        if 'opening_time' in info.data:
            opening = info.data['opening_time']

            # Caso especial 1: Lugar 24 horas
            if opening == "00:00" and v == "23:59":
                return v

            # Caso especial 2: Cierra después de medianoche (ej: abre 22:00, cierra 02:00)
            # En este caso closing_time < opening_time es válido
            # No validar en este caso, dejar pasar

            # Caso normal: closing_time debe ser mayor que opening_time
            # Solo validar estrictamente si no es ninguno de los casos especiales
            if v == opening and not (opening == "00:00" and v == "23:59"):
                # Si son iguales y no es el caso 24h, rechazar
                raise ValueError('closing_time cannot be equal to opening_time (except for 24h places)')

        return v


class PreferencesModel(BaseModel):
    """Modelo para preferencias del viaje"""
    start_time: str = Field(default="08:00", pattern=r'^([01]\d|2[0-3]):([0-5]\d)$', description="Hora inicio HH:MM")
    end_time: str = Field(default="20:00", pattern=r'^([01]\d|2[0-3]):([0-5]\d)$', description="Hora fin HH:MM")
    max_visits: int = Field(default=6, ge=1, le=20, description="Número máximo de lugares a visitar")
    min_visits: int = Field(default=1, ge=0, le=20, description="Número mínimo de lugares a visitar")
    budget_total: float = Field(default=float('inf'), ge=0, description="Presupuesto total")
    experience_weights: Optional[Dict[str, float]] = Field(default={}, description="Pesos por tipo de experiencia")

    @field_validator('end_time')
    @classmethod
    def validate_end_after_start(cls, v: str, info) -> str:
        """Validar que end_time > start_time"""
        if 'start_time' in info.data:
            start = info.data['start_time']
            if v <= start:
                raise ValueError('end_time must be after start_time')
        return v

    @field_validator('min_visits')
    @classmethod
    def validate_min_visits(cls, v: int, info) -> int:
        """Validar que min_visits <= max_visits"""
        if 'max_visits' in info.data:
            max_visits = info.data['max_visits']
            if v > max_visits:
                raise ValueError(f'min_visits ({v}) must be <= max_visits ({max_visits})')
        return v

    @field_validator('experience_weights')
    @classmethod
    def validate_weights(cls, v: Optional[Dict[str, float]]) -> Optional[Dict[str, float]]:
        """Validar que los pesos sean válidos"""
        if not v:
            return v

        total = sum(v.values())
        if total > 1.0:
            raise ValueError(f'experience_weights sum ({total}) must be <= 1.0')

        # Validar que todos los valores sean entre 0 y 1
        for key, weight in v.items():
            if not 0 <= weight <= 1:
                raise ValueError(f'Weight for {key} must be between 0 and 1')

        return v


class OptimizationRequestModel(BaseModel):
    """Modelo completo para request de optimización"""
    origin: LocationModel
    candidates: List[CandidateModel] = Field(..., min_length=1, max_length=100)
    preferences: Optional[PreferencesModel] = Field(default_factory=PreferencesModel)

    @field_validator('candidates')
    @classmethod
    def validate_enough_candidates(cls, v: List[CandidateModel], info) -> List[CandidateModel]:
        """Validar que hay suficientes candidatos"""
        if 'preferences' in info.data and info.data['preferences']:
            max_visits = info.data['preferences'].max_visits
            if len(v) < max_visits:
                raise ValueError(
                    f'Number of candidates ({len(v)}) must be >= max_visits ({max_visits})'
                )
        return v


def validate_optimization_request(data: dict) -> Tuple[Optional[Dict], Optional[List[str]]]:
    """
    Valida request de optimización usando Pydantic V2

    Args:
        data: Dict con datos del request

    Returns:
        tuple: (validated_data, errors)
            - validated_data: Dict con datos validados (None si hay errores)
            - errors: Lista de errores de validación (None si no hay errores)
    """
    try:
        validated = OptimizationRequestModel(**data)
        return validated.model_dump(), None

    except ValidationError as e:
        # Formatear errores de manera amigable
        errors = []
        for error in e.errors():
            field = '.'.join(str(x) for x in error['loc'])
            message = error['msg']
            errors.append(f"{field}: {message}")

        return None, errors
    
    except Exception as e:
        return None, [f'Validation error: {str(e)}']
