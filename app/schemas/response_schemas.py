# app/schemas/response_schemas.py - RESPONSE FORMATTING CON PYDANTIC

import json
from pydantic import BaseModel, Field
from typing import List, Dict, Optional, Any


class RoutePointModel(BaseModel):
    """Punto en la ruta"""
    sequence: int = Field(..., description="Orden en la ruta")
    place_id: str = Field(..., description="ID del lugar")
    name: str = Field(..., description="Nombre del lugar")
    location: Dict[str, float] = Field(..., description="Coordenadas del lugar")
    arrival_time: str = Field(default="", description="Hora de llegada")
    departure_time: str = Field(default="", description="Hora de salida")
    duration_minutes: int = Field(default=0, description="Duración de la visita")
    cost: float = Field(default=0, description="Costo de la visita")
    score: int = Field(default=0, description="Score del lugar")
    experience_type: str = Field(default="general", description="Tipo de experiencia")
    travel_from_previous: Optional[Dict[str, float]] = Field(default=None, description="Info de viaje desde el punto anterior")


class MetricsModel(BaseModel):
    """Métricas de la solución"""
    places_visited: int = Field(default=0, description="Número de lugares visitados")
    total_duration_minutes: int = Field(default=0, description="Duración total del itinerario")
    total_travel_time_minutes: int = Field(default=0, description="Tiempo total de viaje")
    total_visit_time_minutes: int = Field(default=0, description="Tiempo total de visitas")
    total_cost: float = Field(default=0, description="Costo total")
    total_score: int = Field(default=0, description="Score total")
    average_score: float = Field(default=0, description="Score promedio")
    total_distance_km: float = Field(default=0, description="Distancia total en km")
    experience_diversity: Dict[str, int] = Field(default_factory=dict, description="Diversidad de experiencias")


class MetadataModel(BaseModel):
    """Metadata de la optimización"""
    computation_time_ms: float = Field(default=0, description="Tiempo de cómputo en ms")
    from_cache: bool = Field(default=False, description="Si viene del cache")
    solver_status: str = Field(default="UNKNOWN", description="Estado del solver")
    relaxations_applied: int = Field(default=0, description="Relajaciones aplicadas")
    used_fallback: bool = Field(default=False, description="Si se usó fallback")
    version: str = Field(default="1.0.0", description="Versión de la API")


class DiagnosisModel(BaseModel):
    """Diagnóstico en caso de no solución"""
    issues: List[str] = Field(default_factory=list, description="Problemas encontrados")
    suggestions: List[str] = Field(default_factory=list, description="Sugerencias para resolver")
    relaxation_options: List[str] = Field(default_factory=list, description="Opciones de relajación")


class OptimizationResponseModel(BaseModel):
    """Response completo de optimización"""
    success: bool = Field(..., description="Si la optimización fue exitosa")
    itinerary: Optional[List[RoutePointModel]] = Field(default=None, description="Itinerario optimizado")
    metrics: Optional[MetricsModel] = Field(default=None, description="Métricas de la solución")
    metadata: MetadataModel = Field(..., description="Metadata de la optimización")
    diagnosis: Optional[DiagnosisModel] = Field(default=None, description="Diagnóstico en caso de fallo")
    error: Optional[str] = Field(default=None, description="Mensaje de error")


def _coerce_to_strings(items: Optional[List[Any]]) -> List[str]:
    """Convierte una lista de items a una lista de strings legibles.
    - Si el item ya es string, lo deja.
    - Si es dict/list u otro tipo, lo serializa a JSON (sin forzar ASCII) para preservar caracteres.
    - Si es None, devuelve lista vacía.
    """
    if not items:
        return []
    out = []
    for it in items:
        if isinstance(it, str):
            out.append(it)
        else:
            try:
                out.append(json.dumps(it, ensure_ascii=False))
            except Exception:
                out.append(str(it))
    return out


def format_optimization_response(result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Formatea resultado de optimización en response estandarizado usando Pydantic

    Args:
        result: Dict con resultado del OptimizerService

    Returns:
        Dict con response formateado
    """
    
    # Si hubo error en la optimización
    if not result.get('success', False):
        diagnosis_in = result.get('diagnosis', {}) if 'diagnosis' in result else None
        response = OptimizationResponseModel(
            success=False,
            error=result.get('error', 'Unknown error'),
            metadata=MetadataModel(
                computation_time_ms=result.get('computation_time_ms', 0),
                from_cache=False,
                solver_status=result.get('status', 'FAILED')
            ),
            diagnosis=DiagnosisModel(
                issues=_coerce_to_strings(diagnosis_in.get('issues') if diagnosis_in else []),
                suggestions=_coerce_to_strings(diagnosis_in.get('suggestions') if diagnosis_in else []),
                relaxation_options=_coerce_to_strings(diagnosis_in.get('relaxation_options') if diagnosis_in else [])
            ) if diagnosis_in else None
        )
        return response.model_dump(exclude_none=True)

    # Formatear itinerario
    itinerary = []
    for i, stop in enumerate(result.get('route', [])):
        route_point = RoutePointModel(
            sequence=i + 1,
            place_id=stop.get('id', f'place_{i}'),
            name=stop.get('name', 'Unknown'),
            location={
                'latitude': stop.get('latitude'),
                'longitude': stop.get('longitude')
            },
            arrival_time=stop.get('arrival_time', ''),
            departure_time=stop.get('departure_time', ''),
            duration_minutes=stop.get('duration_minutes', 0),
            cost=stop.get('cost', 0),
            score=stop.get('score', 0),
            experience_type=stop.get('experience_type', 'general')
        )

        # Agregar travel info si existe
        if 'travel_time' in stop:
            route_point.travel_from_previous = {
                'duration_minutes': stop.get('travel_time', 0),
                'distance_km': stop.get('distance', 0)
            }
        
        itinerary.append(route_point)

    # Respuesta exitosa
    response = OptimizationResponseModel(
        success=True,
        itinerary=itinerary,
        metrics=MetricsModel(**result.get('metrics', {})),
        metadata=MetadataModel(
            computation_time_ms=0,  # Se agregará después
            from_cache=False,  # Se agregará después
            solver_status=result.get('status', 'OPTIMAL'),
            version='1.0.0'
        )
    )

    return response.model_dump(exclude_none=True)
