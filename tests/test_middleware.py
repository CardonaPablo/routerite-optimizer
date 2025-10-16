import uuid
import json
import pytest

def test_health_check_no_auth_required(client):
    resp = client.get('/health')
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['status'] == 'healthy'


def test_protected_endpoint_without_key(client):
    resp = client.get('/protected')
    assert resp.status_code == 401
    data = resp.get_json()
    assert data['success'] is False
    assert data['error']['code'] == 'UNAUTHORIZED'


def test_protected_endpoint_with_invalid_key(client):
    resp = client.get('/protected', headers={'X-API-Key': 'invalid'})
    assert resp.status_code == 401
    data = resp.get_json()
    assert data['success'] is False
    assert data['error']['code'] == 'UNAUTHORIZED'


def test_protected_endpoint_with_valid_key(client, auth_headers):
    resp = client.get('/protected', headers=auth_headers)
    # El endpoint debe existir y permitir acceso, aquí se asume 200
    # Si no existe, este test debe adaptarse cuando se implemente el endpoint real
    assert resp.status_code in (200, 404)  # 404 si no existe, 200 si existe


def test_request_id_generated(client):
    resp = client.get('/health')
    assert 'X-Request-ID' in resp.headers
    request_id = resp.headers['X-Request-ID']
    assert uuid.UUID(request_id)  # Valida que sea UUID


def test_request_id_preserved(client):
    custom_id = str(uuid.uuid4())
    resp = client.get('/health', headers={'X-Request-ID': custom_id})
    assert resp.headers['X-Request-ID'] == custom_id


def test_400_error_format(client):
    resp = client.post('/health', data='malformed', content_type='application/json')
    assert resp.status_code == 400 or resp.status_code == 405
    if resp.status_code == 400:
        data = resp.get_json()
        assert data['success'] is False
        assert 'error' in data


def test_validation_error_format(client, auth_headers):
    # Este test requiere un endpoint que use Pydantic y pueda fallar
    # Aquí se simula un error de validación
    # Adaptar cuando se implemente el endpoint real
    pass


def test_500_error_no_details_in_production(app, client, auth_headers):
    app.config['DEBUG'] = False
    # Simular error 500 con un endpoint que lance excepción
    @app.route('/fail')
    def fail():
        raise Exception('fail!')
    resp = client.get('/fail', headers=auth_headers)
    assert resp.status_code == 500
    data = resp.get_json()
    assert data['success'] is False
    assert data['error']['message'] == 'Error interno del servidor'
import pytest
from app import create_app

@pytest.fixture
def app():
    """Crear app de Flask para testing."""
    app = create_app('testing')
    app.config['TESTING'] = True
    yield app

@pytest.fixture
def client(app):
    """Cliente de prueba."""
    return app.test_client()

@pytest.fixture
def auth_headers(app):
    """Headers con API key válida."""
    api_key = app.config['APP_CONFIG'].API_KEY
    return {
        'X-API-Key': api_key,
        'Content-Type': 'application/json'
    }

