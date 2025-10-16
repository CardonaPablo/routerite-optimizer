import pytest
from app.services.scoring_service import ScoringService

def test_calculate_rating_score():
    """Test cálculo de score de rating."""
    service = ScoringService()
    # Rating perfecto
    place = {'rating': 10.0}
    score = service._calculate_rating_score(place)
    assert score == 35.0
    # Rating medio
    place = {'rating': 5.0}
    score = service._calculate_rating_score(place)
    assert score == 17.5
    # Sin rating
    place = {}
    score = service._calculate_rating_score(place)
    assert score == 17.5  # 50% penalty

def test_calculate_category_score():
    """Test cálculo de score de categoría."""
    service = ScoringService()
    # Match exacto
    place = {'category': {'id': 'cat_123', 'name': 'Museum'}}
    context = {'experience_type_ids': ['cat_123']}
    score = service._calculate_category_score(place, context)
    assert score == 25.0
    # No match
    place = {'category': {'id': 'cat_456', 'name': 'Shop'}}
    context = {'experience_type_ids': ['cat_123']}
    score = service._calculate_category_score(place, context)
    assert score == 5.0  # Generic

def test_calculate_proximity_score():
    """Test cálculo de score de proximidad."""
    service = ScoringService()
    # Muy cerca (0 metros)
    place = {'distance_from_origin': 0}
    context = {}
    score = service._calculate_proximity_score(place, context)
    assert score == 20.0
    # Lejos (50km+)
    place = {'distance_from_origin': 50000}
    context = {}
    score = service._calculate_proximity_score(place, context)
    assert score < 5.0  # Muy bajo

def test_calculate_full_score():
    """Test cálculo de score completo."""
    service = ScoringService()
    place = {
        'name': 'Test Place',
        'rating': 8.5,
        'category': {'id': 'cat_123', 'name': 'Museum'},
        'distance_from_origin': 5000,
        'photos': ['url1', 'url2', 'url3'],
        'price_level': 2
    }
    context = {
        'experience_type_ids': ['cat_123'],
        'budget_avg_per_activity': 300
    }
    score = service.calculate_place_score(place, context)
    # Score debe estar en rango válido
    assert 0 <= score <= 100
    # Con estos datos, debería ser relativamente alto
    assert score > 70

def test_estimate_duration_restaurant():
    """Test estimación de duración para restaurante."""
    service = ScoringService()
    place = {
        'category': {'name': 'Restaurant'},
        'rating': 7.0,
        'photos': [],
        'price_level': 2
    }
    duration = service.estimate_visit_duration(place)
    # Duración base de restaurant: 75 min
    assert 70 <= duration <= 85

def test_estimate_duration_museum():
    """Test estimación de duración para museo."""
    service = ScoringService()
    place = {
        'category': {'name': 'Museum'},
        'rating': 9.5,  # Alto rating: +15 min
        'photos': ['url'] * 12,  # Muchas fotos: +10 min
        'price_level': 3
    }
    duration = service.estimate_visit_duration(place)
    # Base: 105, +15 (rating), +10 (photos) = 130
    assert 125 <= duration <= 135

def test_duration_limits():
    """Test que duración respeta límites."""
    service = ScoringService()
    # Caso que resultaría en muy corto
    place = {'category': {'name': 'Viewpoint'}, 'rating': 5.0}
    duration = service.estimate_visit_duration(place)
    assert duration >= 30  # Mínimo
    # Caso que resultaría en muy largo (no debería pasar con datos reales)
    # pero verificamos el límite
    assert duration <= 240  # Máximo

def test_estimate_cost_basic():
    """Test estimación de costo básica."""
    service = ScoringService()
    place = {
        'category': {'name': 'Museum'},
        'price_level': 2
    }
    cost = service.estimate_cost(place, travelers_count=1)
    # Museum price level 2: ~180 MXN
    assert 150 <= cost <= 200

def test_estimate_cost_multiple_travelers():
    """Test costo con múltiples viajeros."""
    service = ScoringService()
    place = {
        'category': {'name': 'Restaurant'},
        'price_level': 2
    }
    cost_1 = service.estimate_cost(place, travelers_count=1)
    cost_2 = service.estimate_cost(place, travelers_count=2)
    # Costo debe ser aproximadamente el doble
    assert cost_2 / cost_1 >= 1.8
    assert cost_2 / cost_1 <= 2.2

def test_estimate_cost_shareable():
    """Test costo para actividades compartibles."""
    service = ScoringService()
    place = {
        'category': {'name': 'Transport'},
        'price_level': 2
    }
    cost_1 = service.estimate_cost(place, travelers_count=1)
    cost_2 = service.estimate_cost(place, travelers_count=2)
    # Costo no debe ser el doble (es compartible)
    # Share factor: 0.7
    expected_ratio = 1.8
    actual_ratio = cost_2 / cost_1
    assert abs(actual_ratio - expected_ratio) < 0.3

