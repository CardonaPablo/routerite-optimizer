"""
Schemas de compatibilidad para transformar payloads externos a formato interno.

Este módulo proporciona funciones de transformación entre distintos formatos
de datos para garantizar la compatibilidad con servicios externos.
"""

from typing import Dict, List, Any, Optional
from copy import deepcopy


def transform_external_to_internal(external_payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transforma un payload externo (formato TypeScript) al formato interno del optimizador.

    Args:
        external_payload: Diccionario con el payload en formato externo

    Returns:
        Dict[str, Any]: Payload transformado al formato interno
    """
    # Crear una copia para no modificar el original
    result = {}

    # Extraer componentes principales
    itinerary = external_payload.get("itinerary", {})
    candidates = external_payload.get("candidate_places", [])
    metadata = external_payload.get("metadata", {})

    # Transformar datos del itinerario
    result["itinerary"] = {
        "id": itinerary.get("id"),
        "date": itinerary.get("date"),
        "origin": itinerary.get("origin"),
        "time_window": itinerary.get("time_window"),
        "budget": itinerary.get("budget"),
        "constraints": itinerary.get("constraints"),
        "preferences": itinerary.get("preferences")
    }

    # Transformar lugares candidatos
    transformed_candidates = []
    for place in candidates:
        # Crear objeto compatible con el modelo CandidatePlace
        candidate = {
            "fsq_id": place.get("fsq_id"),
            "name": place.get("name"),
            "location": place.get("location"),
            "category": place.get("category", {
                "id": place.get("experience_type") or "default_category",
                "name": place.get("experience_type") or "Default"
            }),
            "rating": place.get("rating", 7.5),  # Valor por defecto
            "price_level": place.get("price_level", 2),  # Valor por defecto
            "distance_from_origin": place.get("distance_from_origin", 0),
            "score": place.get("score", 0),
            "estimated_cost": place.get("estimated_cost", 0),
            "estimated_duration": place.get("estimated_duration", place.get("visit_duration_minutes", 60)),
            "description": place.get("description", ""),
            "photos": place.get("photos", [])
        }

        # Añadir información de horarios si está disponible
        if "hours" in place:
            candidate["hours"] = place["hours"]
        elif place.get("opening_time") and place.get("closing_time"):
            candidate["hours"] = {
                "display": f"{place.get('opening_time')} - {place.get('closing_time')}",
                "is_open": True,
                "opening_time": place.get("opening_time"),
                "closing_time": place.get("closing_time")
            }

        transformed_candidates.append(candidate)

    result["candidate_places"] = transformed_candidates
    result["metadata"] = metadata

    return result


def transform_internal_to_external_response(internal_response: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transforma una respuesta interna del optimizador al formato externo esperado (TypeScript).

    Args:
        internal_response: Diccionario con la respuesta en formato interno

    Returns:
        Dict[str, Any]: Respuesta transformada al formato externo
    """
    # La estructura actual ya es compatible con la interfaz TypeScript esperada
    # Solo necesitamos asegurarnos de que todos los campos necesarios estén presentes

    result = {
        "success": internal_response.get("success", True),
        "request_id": internal_response.get("request_id", ""),
        "itinerary_id": internal_response.get("itinerary_id", 0),
        "optimized_activities": internal_response.get("optimized_activities", []),
        "summary": internal_response.get("summary", {}),
        "optimization_info": internal_response.get("optimization_info", {}),
        "metadata": internal_response.get("metadata", {})
    }

    return result


# Alias para mantener compatibilidad con código existente
transform_internal_to_external = transform_internal_to_external_response
