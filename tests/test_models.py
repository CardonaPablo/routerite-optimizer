"""
Tests para los modelos Pydantic utilizados en el optimizador de rutas.
Verifica que las validaciones funcionan correctamente para todos los modelos.
"""
import pytest
from pydantic import ValidationError

from app.models import (
    # Payload models
    OptimizationPayload,
    CandidatePlace,
    ItineraryData,
    LocationData,
    TimeWindowData,
    BudgetData,

    # Response models
    OptimizationResponse,
    OptimizationErrorResponse,
    OptimizedActivity,
    TimingData,

    # Helpers
    parse_payload,
    serialize_response,
    create_error_response
)

from tests.fixtures.sample_data import (
    SAMPLE_ORIGIN,
    SAMPLE_TIME_WINDOW,
    SAMPLE_BUDGET,
    SAMPLE_PLACE_1,
    SAMPLE_PLACES,
    SAMPLE_ACTIVITY,
    get_sample_payload,
    get_sample_success_response,
    get_sample_error_response
)


# ==== Test Suite: LocationData ====

def test_location_data_valid():
    """Test que LocationData acepta coordenadas válidas."""
    location = LocationData(lat=20.6736, lng=-103.3440)

    assert location.lat == 20.6736
    assert location.lng == -103.3440


def test_location_data_invalid_lat():
    """Test que LocationData rechaza latitudes fuera de rango."""
    with pytest.raises(ValidationError) as exc_info:
        LocationData(lat=100, lng=-103.3440)

    error_msg = str(exc_info.value)
    assert "lat" in error_msg
    assert "less than or equal to" in error_msg


def test_location_data_invalid_lng():
    """Test que LocationData rechaza longitudes fuera de rango."""
    with pytest.raises(ValidationError) as exc_info:
        LocationData(lat=20.6736, lng=200)

    error_msg = str(exc_info.value)
    assert "lng" in error_msg
    assert "less than or equal to" in error_msg


def test_location_data_zero_zero():
    """Test que LocationData rechaza coordenadas (0,0)."""
    with pytest.raises(ValidationError) as exc_info:
        LocationData(lat=0, lng=0)

    error_msg = str(exc_info.value)
    assert "coordenadas (0,0)" in error_msg.lower()


# ==== Test Suite: TimeWindowData ====

def test_time_window_valid():
    """Test que TimeWindowData acepta valores válidos."""
    time_window = TimeWindowData(start="09:00", end="18:00", total_minutes=540)

    assert time_window.start == "09:00"
    assert time_window.end == "18:00"
    assert time_window.total_minutes == 540


def test_time_window_invalid_format():
    """Test que TimeWindowData rechaza formatos de tiempo inválidos."""
    with pytest.raises(ValidationError) as exc_info:
        TimeWindowData(start="9:00", end="18:00", total_minutes=540)

    error_msg = str(exc_info.value)
    assert "formato de hora inválido" in error_msg.lower()


def test_time_window_inconsistent_minutes():
    """Test que TimeWindowData detecta inconsistencias en total_minutes."""
    # La diferencia real es 540 minutos, pero pasamos 300
    time_window = TimeWindowData(start="09:00", end="18:00", total_minutes=300)

    # Debería corregir automáticamente el valor
    assert time_window.total_minutes == 540


def test_time_window_end_before_start():
    """Test que TimeWindowData rechaza cuando end es anterior a start."""
    with pytest.raises(ValidationError) as exc_info:
        TimeWindowData(start="18:00", end="09:00", total_minutes=540)

    error_msg = str(exc_info.value)
    assert "debe ser posterior" in error_msg.lower()


def test_time_window_too_short():
    """Test que TimeWindowData rechaza ventanas demasiado cortas."""
    with pytest.raises(ValidationError) as exc_info:
        TimeWindowData(start="09:00", end="11:00", total_minutes=120)

    error_msg = str(exc_info.value)
    assert "120" in error_msg  # El valor proporcionado
    assert "ensure this value is greater than or equal to" in error_msg


# ==== Test Suite: CandidatePlace ====

def test_candidate_place_complete():
    """Test que CandidatePlace acepta un objeto completo."""
    place = CandidatePlace(**SAMPLE_PLACE_1)

    assert place.fsq_id == SAMPLE_PLACE_1["fsq_id"]
    assert place.name == SAMPLE_PLACE_1["name"]
    assert place.score == SAMPLE_PLACE_1["score"]
    assert place.photos == SAMPLE_PLACE_1["photos"]
    assert place.hours is not None
    assert place.hours.is_open == SAMPLE_PLACE_1["hours"]["is_open"]


def test_candidate_place_minimal():
    """Test que CandidatePlace acepta un objeto con campos mínimos."""
    minimal_place = {
        "fsq_id": "minimal123",
        "name": "Lugar Mínimo",
        "location": SAMPLE_ORIGIN,
        "category": {
            "id": "123",
            "name": "Categoría"
        },
        "distance_from_origin": 1000,
        "score": 75.0,
        "estimated_cost": 100.0,
        "estimated_duration": 60
    }

    place = CandidatePlace(**minimal_place)

    assert place.fsq_id == "minimal123"
    assert place.price_level == 2  # Default
    assert place.photos == []  # Default
    assert place.description == ""  # Default
    assert place.hours is None  # Default


def test_candidate_place_invalid_rating():
    """Test que CandidatePlace rechaza ratings fuera de rango."""
    invalid_place = SAMPLE_PLACE_1.copy()
    invalid_place["rating"] = 15.0

    with pytest.raises(ValidationError) as exc_info:
        CandidatePlace(**invalid_place)

    error_msg = str(exc_info.value)
    assert "rating" in error_msg
    assert "less than or equal to" in error_msg


def test_candidate_place_invalid_score():
    """Test que CandidatePlace rechaza scores fuera de rango."""
    invalid_place = SAMPLE_PLACE_1.copy()
    invalid_place["score"] = 150.0

    with pytest.raises(ValidationError) as exc_info:
        CandidatePlace(**invalid_place)

    error_msg = str(exc_info.value)
    assert "score" in error_msg
    assert "less than or equal to" in error_msg


def test_candidate_place_invalid_photos():
    """Test que CandidatePlace rechaza URLs de fotos inválidas."""
    invalid_place = SAMPLE_PLACE_1.copy()
    invalid_place["photos"] = ["not-a-url"]

    with pytest.raises(ValidationError) as exc_info:
        CandidatePlace(**invalid_place)

    error_msg = str(exc_info.value)
    assert "URL inválida" in error_msg


def test_candidate_place_negative_cost():
    """Test que CandidatePlace rechaza costos negativos."""
    invalid_place = SAMPLE_PLACE_1.copy()
    invalid_place["estimated_cost"] = -100.0

    with pytest.raises(ValidationError) as exc_info:
        CandidatePlace(**invalid_place)

    error_msg = str(exc_info.value)
    assert "estimated_cost" in error_msg
    assert "greater than or equal to" in error_msg


# ==== Test Suite: OptimizationPayload ====

@pytest.fixture
def valid_payload_dict():
    """Fixture que proporciona un payload válido completo."""
    return get_sample_payload()


def test_payload_valid(valid_payload_dict):
    """Test que OptimizationPayload acepta un payload completo válido."""
    payload = OptimizationPayload(**valid_payload_dict)

    assert payload.itinerary.id == valid_payload_dict["itinerary"]["id"]
    assert len(payload.candidate_places) == len(valid_payload_dict["candidate_places"])
    assert payload.metadata["request_id"] == valid_payload_dict["metadata"]["request_id"]

    # Verificar que los métodos helper funcionan
    assert payload.get_request_id() == valid_payload_dict["metadata"]["request_id"]

    # Verificar que get_place_by_fsq_id funciona
    place = payload.get_place_by_fsq_id(SAMPLE_PLACE_1["fsq_id"])
    assert place is not None
    assert place.name == SAMPLE_PLACE_1["name"]

    # Verificar que retorna None para un ID que no existe
    assert payload.get_place_by_fsq_id("nonexistent-id") is None


def test_payload_missing_fields():
    """Test que OptimizationPayload rechaza payloads incompletos."""
    # Eliminar campo 'itinerary'
    invalid_payload = get_sample_payload()
    del invalid_payload["itinerary"]

    with pytest.raises(ValidationError) as exc_info:
        OptimizationPayload(**invalid_payload)

    error_msg = str(exc_info.value)
    assert "itinerary" in error_msg
    assert "field required" in error_msg


def test_payload_too_few_candidates():
    """Test que OptimizationPayload rechaza payloads con pocos candidatos."""
    invalid_payload = get_sample_payload()
    invalid_payload["candidate_places"] = invalid_payload["candidate_places"][:2]  # Solo 2 lugares

    with pytest.raises(ValidationError) as exc_info:
        OptimizationPayload(**invalid_payload)

    error_msg = str(exc_info.value)
    assert "candidate_places" in error_msg
    assert "mínimo" in error_msg.lower() or "minimum" in error_msg.lower()


def test_payload_invalid_nested_data():
    """Test que OptimizationPayload valida correctamente datos anidados."""
    invalid_payload = get_sample_payload()
    invalid_payload["itinerary"]["budget"]["total"] = -100  # Presupuesto negativo

    with pytest.raises(ValidationError) as exc_info:
        OptimizationPayload(**invalid_payload)

    error_msg = str(exc_info.value)
    assert "budget" in error_msg
    assert "total" in error_msg
    assert "greater than" in error_msg


def test_payload_missing_metadata_field():
    """Test que OptimizationPayload valida los campos requeridos en metadata."""
    invalid_payload = get_sample_payload()
    del invalid_payload["metadata"]["request_id"]

    with pytest.raises(ValidationError) as exc_info:
        OptimizationPayload(**invalid_payload)

    error_msg = str(exc_info.value)
    assert "metadata" in error_msg
    assert "request_id" in error_msg


# ==== Test Suite: OptimizedActivity ====

def test_optimized_activity_valid():
    """Test que OptimizedActivity acepta datos válidos."""
    activity = OptimizedActivity(**SAMPLE_ACTIVITY)

    assert activity.sequence == SAMPLE_ACTIVITY["sequence"]
    assert activity.place.fsq_id == SAMPLE_ACTIVITY["place"]["fsq_id"]
    assert activity.timing.arrival_time == SAMPLE_ACTIVITY["timing"]["arrival_time"]
    assert activity.cost.estimated == SAMPLE_ACTIVITY["cost"]["estimated"]
    assert activity.notes == SAMPLE_ACTIVITY["notes"]


def test_timing_data_consistency():
    """Test que TimingData verifica la coherencia entre arrival, departure y duration."""
    timing_data = TimingData(
        arrival_time="09:00",
        departure_time="11:00",
        visit_duration_minutes=120,
        travel_time_from_previous=15,
        travel_distance_from_previous=1000
    )

    assert timing_data.arrival_time == "09:00"
    assert timing_data.departure_time == "11:00"
    assert timing_data.visit_duration_minutes == 120


def test_timing_data_invalid_order():
    """Test que TimingData rechaza cuando departure es anterior a arrival."""
    with pytest.raises(ValidationError) as exc_info:
        TimingData(
            arrival_time="11:00",
            departure_time="09:00",
            visit_duration_minutes=120,
            travel_time_from_previous=15,
            travel_distance_from_previous=1000
        )

    error_msg = str(exc_info.value)
    assert "posterior" in error_msg.lower()


# ==== Test Suite: OptimizationResponse ====

@pytest.fixture
def valid_response_data():
    """Fixture que proporciona una respuesta válida completa."""
    return get_sample_success_response()


def test_response_valid(valid_response_data):
    """Test que OptimizationResponse acepta una respuesta completa válida."""
    response = OptimizationResponse(**valid_response_data)

    assert response.success is True
    assert len(response.optimized_activities) == valid_response_data["summary"]["activities_count"]
    assert response.itinerary_id == valid_response_data["itinerary_id"]
    assert response.summary.time_stats.total_duration_minutes == valid_response_data["summary"]["time_stats"]["total_duration_minutes"]


def test_response_activities_ordered(valid_response_data):
    """Test que OptimizationResponse valida que las actividades estén ordenadas."""
    # Desordenar las actividades
    unordered_data = valid_response_data.copy()
    activities = unordered_data["optimized_activities"].copy()
    # Intercambiar las actividades 1 y 2
    activities[0]["sequence"], activities[1]["sequence"] = activities[1]["sequence"], activities[0]["sequence"]
    unordered_data["optimized_activities"] = activities

    with pytest.raises(ValidationError) as exc_info:
        OptimizationResponse(**unordered_data)

    error_msg = str(exc_info.value)
    assert "ordenadas" in error_msg.lower()


def test_response_inconsistent_count(valid_response_data):
    """Test que OptimizationResponse detecta inconsistencias en el conteo de actividades."""
    inconsistent_data = valid_response_data.copy()
    inconsistent_data["summary"] = valid_response_data["summary"].copy()
    inconsistent_data["summary"]["activities_count"] = 3  # Diferente del número real (5)

    with pytest.raises(ValidationError) as exc_info:
        OptimizationResponse(**inconsistent_data)

    error_msg = str(exc_info.value)
    assert "inconsistencia" in error_msg.lower()
    assert "activities_count" in error_msg


def test_response_serialization(valid_response_data):
    """Test que OptimizationResponse se serializa correctamente."""
    response = OptimizationResponse(**valid_response_data)

    # Serializar
    json_dict = response.model_dump()

    # Verificar que contiene las claves principales
    assert "success" in json_dict
    assert "optimized_activities" in json_dict
    assert "summary" in json_dict
    assert "metadata" in json_dict

    # Verificar que to_json() también funciona
    json_dict2 = response.to_json()
    assert json_dict2["success"] == response.success
    assert len(json_dict2["optimized_activities"]) == len(response.optimized_activities)


# ==== Test Suite: OptimizationErrorResponse ====

@pytest.fixture
def valid_error_data():
    """Fixture que proporciona una respuesta de error válida."""
    return get_sample_error_response()


def test_error_response_valid(valid_error_data):
    """Test que OptimizationErrorResponse acepta una respuesta de error válida."""
    error_response = OptimizationErrorResponse(**valid_error_data)

    assert error_response.success is False
    assert error_response.error.code == valid_error_data["error"]["code"]
    assert len(error_response.error.suggestions) == len(valid_error_data["error"]["suggestions"])
    assert error_response.solver_stats.solution_status == "INFEASIBLE"


def test_error_response_invalid_code(valid_error_data):
    """Test que OptimizationErrorResponse valida los códigos de error."""
    invalid_data = valid_error_data.copy()
    invalid_data["error"] = valid_error_data["error"].copy()
    invalid_data["error"]["code"] = "INVALID_CODE"

    # Debería registrar una advertencia pero no fallar, ya que usamos un validador flexible
    with pytest.raises(ValidationError):
        OptimizationErrorResponse(**invalid_data)


def test_error_response_no_suggestions(valid_error_data):
    """Test que OptimizationErrorResponse requiere al menos una sugerencia."""
    invalid_data = valid_error_data.copy()
    invalid_data["error"] = valid_error_data["error"].copy()
    invalid_data["error"]["suggestions"] = []

    with pytest.raises(ValidationError) as exc_info:
        OptimizationErrorResponse(**invalid_data)

    error_msg = str(exc_info.value)
    assert "suggestions" in error_msg
    assert "al menos" in error_msg.lower() or "at least" in error_msg.lower()


# ==== Test Suite: Helpers ====

def test_parse_payload_valid(valid_payload_dict):
    """Test que parse_payload() procesa correctamente un payload válido."""
    payload = parse_payload(valid_payload_dict)

    assert isinstance(payload, OptimizationPayload)
    assert payload.itinerary.id == valid_payload_dict["itinerary"]["id"]
    assert len(payload.candidate_places) == len(valid_payload_dict["candidate_places"])


def test_parse_payload_invalid():
    """Test que parse_payload() maneja correctamente errores de validación."""
    invalid_payload = get_sample_payload()
    del invalid_payload["metadata"]

    with pytest.raises(ValueError) as exc_info:
        parse_payload(invalid_payload)

    error_msg = str(exc_info.value)
    assert "Error en validación" in error_msg
    assert "metadata" in error_msg


def test_serialize_response(valid_response_data):
    """Test que serialize_response() convierte correctamente una respuesta a diccionario."""
    response = OptimizationResponse(**valid_response_data)

    serialized = serialize_response(response)

    assert isinstance(serialized, dict)
    assert "success" in serialized
    assert serialized["success"] is True
    assert "optimized_activities" in serialized
    assert len(serialized["optimized_activities"]) == len(valid_response_data["optimized_activities"])


def test_create_error_response():
    """Test que create_error_response() crea una respuesta de error válida."""
    error_response = create_error_response(
        request_id="550e8400-e29b-41d4-a716-446655440000",
        itinerary_id=123,
        error_code="INSUFFICIENT_TIME",
        message="No hay suficiente tiempo disponible",
        diagnosis_details="La ventana de tiempo es demasiado corta",
        suggestions=[
            {
                "action": "extend_time_window",
                "description": "Ampliar la ventana de tiempo"
            }
        ]
    )

    assert isinstance(error_response, OptimizationErrorResponse)
    assert error_response.success is False
    assert error_response.request_id == "550e8400-e29b-41d4-a716-446655440000"
    assert error_response.error.code == "INSUFFICIENT_TIME"
    assert len(error_response.error.suggestions) == 1
    assert error_response.error.suggestions[0].action == "extend_time_window"
