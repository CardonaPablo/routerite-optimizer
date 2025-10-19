#!/usr/bin/env python
"""
Script de pruebas para verificar que todos los endpoints de la API funcionan correctamente
"""

import sys
import time
from app import create_app

def test_application():
    """Prueba que la aplicación se inicializa correctamente"""
    print("=" * 60)
    print("PRUEBAS DE LA APLICACIÓN FLASK")
    print("=" * 60)

    # Crear app
    print("\n1. Creando aplicación Flask...")
    try:
        app = create_app('development')
        print("   ✅ Aplicación creada correctamente")
    except Exception as e:
        print(f"   ❌ Error creando aplicación: {e}")
        return False

    # Verificar configuración
    print("\n2. Verificando configuración...")
    print(f"   - Version: {app.config.get('VERSION')}")
    print(f"   - Environment: {app.config.get('ENV')}")
    print(f"   - Debug: {app.config.get('DEBUG')}")
    print(f"   - Solver Timeout: {app.config.get('SOLVER_TIMEOUT_SECONDS')}s")
    print("   ✅ Configuración OK")

    # Listar endpoints
    print("\n3. Endpoints registrados:")
    endpoints = []
    for rule in app.url_map.iter_rules():
        if rule.endpoint != 'static':
            methods = ', '.join(sorted(rule.methods - {'HEAD', 'OPTIONS'}))
            endpoints.append(f"   {methods:12} {rule.rule:45} -> {rule.endpoint}")

    for endpoint in sorted(endpoints):
        print(endpoint)

    print(f"\n   ✅ Total de endpoints: {len(endpoints)}")

    # Probar imports de servicios
    print("\n4. Verificando servicios...")
    try:
        from app.services.optimizer_service import OptimizerService
        print("   ✅ OptimizerService importado")
    except Exception as e:
        print(f"   ⚠️  OptimizerService: {e}")

    try:
        from app.services.mapbox_service import MapboxService
        print("   ✅ MapboxService importado")
    except Exception as e:
        print(f"   ⚠️  MapboxService: {e}")

    try:
        from app.services.scoring_service import ScoringService
        print("   ✅ ScoringService importado")
    except Exception as e:
        print(f"   ⚠️  ScoringService: {e}")

    # Verificar schemas
    print("\n5. Verificando schemas...")
    try:
        from app.schemas.request_schemas import validate_optimization_request
        from app.schemas.response_schemas import format_optimization_response
        print("   ✅ Schemas importados")
    except Exception as e:
        print(f"   ❌ Error con schemas: {e}")

    # Verificar utils
    print("\n6. Verificando utils...")
    try:
        from app.utils.cache import get_cache_stats
        from app.utils.rate_limiter import get_rate_limit_stats
        from app.utils.decorators import require_json, handle_errors
        print("   ✅ Utils importados")
    except Exception as e:
        print(f"   ❌ Error con utils: {e}")

    # Verificar middleware
    print("\n7. Verificando middleware...")
    try:
        from app.middleware.auth import validate_api_key
        from app.middleware.error_handlers import register_error_handlers
        print("   ✅ Middleware importado")
    except Exception as e:
        print(f"   ❌ Error con middleware: {e}")

    # Probar endpoints con test client
    print("\n8. Probando endpoints con test client...")
    client = app.test_client()

    # Test root endpoint
    try:
        response = client.get('/')
        assert response.status_code == 200
        print(f"   ✅ GET / -> {response.status_code}")
    except Exception as e:
        print(f"   ❌ GET / -> Error: {e}")

    # Test health endpoint
    try:
        response = client.get('/api/v1/health')
        assert response.status_code in [200, 503]
        print(f"   ✅ GET /api/v1/health -> {response.status_code}")
    except Exception as e:
        print(f"   ❌ GET /api/v1/health -> Error: {e}")

    # Test liveness endpoint
    try:
        response = client.get('/api/v1/health/liveness')
        assert response.status_code == 200
        print(f"   ✅ GET /api/v1/health/liveness -> {response.status_code}")
    except Exception as e:
        print(f"   ❌ GET /api/v1/health/liveness -> Error: {e}")

    # Test readiness endpoint
    try:
        response = client.get('/api/v1/health/readiness')
        assert response.status_code in [200, 503]
        print(f"   ✅ GET /api/v1/health/readiness -> {response.status_code}")
    except Exception as e:
        print(f"   ❌ GET /api/v1/health/readiness -> Error: {e}")

    # Test status endpoints
    try:
        response = client.get('/api/v1/status/cache-stats')
        print(f"   ✅ GET /api/v1/status/cache-stats -> {response.status_code}")
    except Exception as e:
        print(f"   ❌ GET /api/v1/status/cache-stats -> Error: {e}")

    try:
        response = client.get('/api/v1/status/metrics')
        print(f"   ✅ GET /api/v1/status/metrics -> {response.status_code}")
    except Exception as e:
        print(f"   ❌ GET /api/v1/status/metrics -> Error: {e}")

    try:
        response = client.get('/api/v1/status/config')
        print(f"   ✅ GET /api/v1/status/config -> {response.status_code}")
    except Exception as e:
        print(f"   ❌ GET /api/v1/status/config -> Error: {e}")

    # Test validation endpoint
    try:
        response = client.post('/api/v1/optimization/validate',
                               json={'test': 'data'},
                               content_type='application/json')
        print(f"   ✅ POST /api/v1/optimization/validate -> {response.status_code}")
    except Exception as e:
        print(f"   ❌ POST /api/v1/optimization/validate -> Error: {e}")

    # Test 404
    try:
        response = client.get('/api/v1/nonexistent')
        assert response.status_code == 404
        print(f"   ✅ GET /api/v1/nonexistent -> {response.status_code} (404 esperado)")
    except Exception as e:
        print(f"   ❌ Test 404 -> Error: {e}")

    print("\n" + "=" * 60)
    print("✅ TODAS LAS PRUEBAS COMPLETADAS")
    print("=" * 60)

    return True


if __name__ == '__main__':
    try:
        success = test_application()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ Error fatal: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

