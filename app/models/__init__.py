"""
Paquete de modelos para el servicio de optimización de itinerarios.
Proporciona modelos para validación de datos y serialización/deserialización.
"""
import logging
from typing import Dict, List, Any, Optional, Union
from pydantic import ValidationError

# Importar todos los modelos de entrada (payload)
from .payload import (
    OptimizationPayload,
    CandidatePlace,
    ItineraryData,
    OriginData,
    TimeWindowData,
    BudgetData,
    ConstraintsData,
    PreferencesData,
    ActivitiesConstraints,
    TravelConstraints,
    CategoryData,
    LocationData,
    HoursData
)

# Importar todos los modelos de salida (response)
from .response import (
    OptimizationResponse,
    OptimizationErrorResponse,
    OptimizedActivity,
    TimingData,
    CostData,
    PlaceInResponse,
    TimeStats,
    BudgetStats,
    QualityStats,
    SummaryData,
    OptimizationInfo,
    MetadataResponse,
    OptimizationStep,
    OptimizationStats,
    OptimizationMetadata,
    DiagnosisData,
    SuggestionData,
    AlternativeOptions,
    ErrorData,
    SolverStats,
    HealthResponse
)

# Importar constantes
from app.utils.constants import ERROR_CODES

logger = logging.getLogger('flask-optimizer')


def parse_payload(json_data: Dict[str, Any]) -> OptimizationPayload:
    """
    Parsea y valida el payload JSON recibido.

    Args:
        json_data: Diccionario JSON con los datos del payload

    Returns:
        OptimizationPayload: Instancia del modelo validado

    Raises:
        ValueError: Si el payload no cumple con la estructura esperada
    """
    try:
        payload = OptimizationPayload(**json_data)
        logger.info(
            f"Payload validado correctamente: {len(payload.candidate_places)} candidatos "
            f"para itinerario {payload.itinerary.id}"
        )
        return payload
    except ValidationError as e:
        # Capturar y mejorar el mensaje de error
        error_messages = []
        for error in e.errors():
            path = '.'.join(str(p) for p in error['loc'])
            message = error['msg']
            error_messages.append(f"{path}: {message}")

        error_summary = f"Error en validación del payload: {'; '.join(error_messages)}"
        logger.error(error_summary)
        raise ValueError(error_summary) from e


def serialize_response(response: Union[OptimizationResponse, OptimizationErrorResponse]) -> Dict[str, Any]:
    """
    Convierte una respuesta de optimización a un diccionario serializable a JSON.

    Args:
        response: Instancia de OptimizationResponse u OptimizationErrorResponse

    Returns:
        Dict[str, Any]: Diccionario listo para serializar a JSON
    """
    # Usar el método to_json si está disponible
    if hasattr(response, 'to_json') and callable(getattr(response, 'to_json')):
        result = response.to_json()
    else:
        # Fallback a model_dump si to_json no está disponible
        result = response.model_dump()

    # Formatear valores numéricos para mejorar la legibilidad
    _format_numeric_values(result)

    return result


def _format_numeric_values(data: Any, decimal_places: int = 2) -> None:
    """
    Formatea los valores float en un diccionario o estructura anidada,
    redondeando a un número específico de decimales.

    Args:
        data: Diccionario o estructura de datos a formatear
        decimal_places: Número de decimales a los que redondear
    """
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, float):
                data[key] = round(value, decimal_places)
            elif isinstance(value, (dict, list)):
                _format_numeric_values(value, decimal_places)
    elif isinstance(data, list):
        for i, item in enumerate(data):
            if isinstance(item, float):
                data[i] = round(item, decimal_places)
            elif isinstance(item, (dict, list)):
                _format_numeric_values(item, decimal_places)


def create_error_response(
    request_id: str,
    itinerary_id: int,
    error_code: str,
    message: str,
    diagnosis_details: str,
    suggestions: List[Dict[str, str]],
    solution_status: str = "INFEASIBLE",
    solve_time_seconds: float = 0.0,
    candidates_evaluated: int = 0,
    feasibility_checks: int = 0
) -> OptimizationErrorResponse:
    """
    Crea una respuesta de error estandarizada.

    Args:
        request_id: UUID del request original
        itinerary_id: ID del itinerario
        error_code: Código de error (de ERROR_CODES)
        message: Mensaje descriptivo del error
        diagnosis_details: Detalles del diagnóstico
        suggestions: Lista de sugerencias en formato [{action: "", description: "", ...}]
        solution_status: Estado del solver ("INFEASIBLE", "UNKNOWN", "TIMEOUT")
        solve_time_seconds: Tiempo de ejecución del solver
        candidates_evaluated: Número de candidatos evaluados
        feasibility_checks: Número de verificaciones de factibilidad

    Returns:
        OptimizationErrorResponse: Respuesta de error formateada
    """
    # Validar que el código de error es válido
    if error_code not in ERROR_CODES.values():
        logger.warning(f"Código de error desconocido: {error_code}, usando NO_FEASIBLE_SOLUTION")
        error_code = ERROR_CODES['NO_FEASIBLE_SOLUTION']

    # Crear objetos de sugerencia
    suggestion_objects = []
    for suggestion in suggestions:
        suggestion_obj = SuggestionData(
            action=suggestion.get('action', ''),
            description=suggestion.get('description', ''),
            example=suggestion.get('example'),
            impact=suggestion.get('impact'),
            reason=suggestion.get('reason')
        )
        suggestion_objects.append(suggestion_obj)

    # Si no hay sugerencias, agregar una genérica
    if not suggestion_objects:
        suggestion_objects.append(
            SuggestionData(
                action="contact_support",
                description="Contacte con soporte técnico si este problema persiste."
            )
        )

    # Crear respuesta de error
    return OptimizationErrorResponse(
        success=False,
        request_id=request_id,
        itinerary_id=itinerary_id,
        error=ErrorData(
            code=error_code,
            message=message,
            diagnosis=DiagnosisData(
                primary_issue=error_code,
                details=diagnosis_details
            ),
            suggestions=suggestion_objects,
            alternative_options=AlternativeOptions(
                relaxed_solution_available=False,
                retry_recommended=(solution_status == "TIMEOUT"),
                fallback_mode="manual_selection"
            )
        ),
        solver_stats=SolverStats(
            solution_status=solution_status,
            solve_time_seconds=solve_time_seconds,
            candidates_evaluated=candidates_evaluated,
            feasibility_checks_performed=feasibility_checks
        ),
        metadata=MetadataResponse.generate()
    )


# Exportar todos los modelos y funciones
__all__ = [
    # Payload models
    'OptimizationPayload',
    'CandidatePlace',
    'ItineraryData',
    'OriginData',
    'TimeWindowData',
    'BudgetData',
    'ConstraintsData',
    'PreferencesData',
    'ActivitiesConstraints',
    'TravelConstraints',
    'CategoryData',
    'LocationData',
    'HoursData',

    # Response models
    'OptimizationResponse',
    'OptimizationErrorResponse',
    'OptimizedActivity',
    'TimingData',
    'CostData',
    'PlaceInResponse',
    'TimeStats',
    'BudgetStats',
    'QualityStats',
    'SummaryData',
    'OptimizationInfo',
    'MetadataResponse',
    'OptimizationStep',
    'OptimizationStats',
    'OptimizationMetadata',
    'DiagnosisData',
    'SuggestionData',
    'AlternativeOptions',
    'ErrorData',
    'SolverStats',
    'HealthResponse',

    # Helpers
    'parse_payload',
    'serialize_response',
    'create_error_response'
]
