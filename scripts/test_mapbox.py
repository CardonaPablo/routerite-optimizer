"""Script para pruebas manuales de Mapbox."""

import os
import sys
from typing import List, Dict

from app.config import get_config
from app.services import create_mapbox_service

# Ubicaciones de prueba
LOCATIONS_SMALL = [
    {'lat': 20.6736, 'lng': -103.3440},  # Centro de Guadalajara
    {'lat': 20.7327, 'lng': -103.3932},  # Zoológico
    {'lat': 20.6785, 'lng': -103.3471},  # Minerva
    {'lat': 20.6597, 'lng': -103.3496},  # Centro Histórico
    {'lat': 20.6883, 'lng': -103.3284}   # Agua Azul
]

def print_section(title: str):
    """Imprimir separador con título."""
    print("\n" + "="*80)
    print(title)
    print("="*80)


def test_driving_traffic_profile(service):
    """Test específico para perfil driving-traffic (límite 10)."""
    print_section("TEST: Driving-Traffic Profile (límite 10)")

    # Solo 5 ubicaciones para estar dentro del límite
    locations = LOCATIONS_SMALL.copy()

    try:
        print("⏳ Testing con driving-traffic profile...")
        clean_locations = [{'lat': l['lat'], 'lng': l['lng']} for l in locations]
        result = service.get_full_distance_matrix(
            clean_locations,
            profile='driving-traffic'
        )
        print("✅ Success con driving-traffic")
        print(f"  - Durations matrix: {len(result['durations'])}x{len(result['durations'][0])}")
        print(f"  - Profile usado: {result['profile']}")
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def test_limit_validation(service):
    """Test de validación de límites."""
    print_section("TEST: Validación de Límites")
    success = True

    # Test 1: 26 ubicaciones con driving (debe fallar)
    print("\n📍 Test 1: 26 ubicaciones con 'driving' (debe fallar)")
    locations_26 = [
        {'lat': 20.0 + i*0.01, 'lng': -103.0}
        for i in range(26)
    ]

    try:
        service.get_full_distance_matrix(locations_26, profile='driving')
        print("❌ Error: No falló con 26 ubicaciones")
        success = False
    except ValueError as e:
        if 'Maximum 25 locations' in str(e):
            print("✅ Success: Falló correctamente con mensaje apropiado")
        else:
            print(f"❌ Error: Mensaje incorrecto: {e}")
            success = False

    # Test 2: 11 ubicaciones con driving-traffic (debe fallar)
    print("\n📍 Test 2: 11 ubicaciones con 'driving-traffic' (debe fallar)")
    locations_11 = [
        {'lat': 20.0 + i*0.01, 'lng': -103.0}
        for i in range(11)
    ]

    try:
        service.get_full_distance_matrix(locations_11, profile='driving-traffic')
        print("❌ Error: No falló con 11 ubicaciones")
        success = False
    except ValueError as e:
        if 'Maximum 10 locations' in str(e):
            print("✅ Success: Falló correctamente con mensaje apropiado")
        else:
            print(f"❌ Error: Mensaje incorrecto: {e}")
            success = False

    return success


def run_all_tests():
    """Ejecutar todos los tests."""
    try:
        config = get_config()
        service = create_mapbox_service(config)
    except Exception as e:
        print(f"❌ Error inicializando servicio: {e}")
        return False

    tests = [
        ("Driving Traffic Profile", test_driving_traffic_profile),
        ("Limit Validation", test_limit_validation)
    ]

    results = []
    for name, test_func in tests:
        print_section(f"Running: {name}")
        try:
            success = test_func(service)
            results.append((name, success))
        except Exception as e:
            print(f"❌ Error inesperado en {name}: {e}")
            results.append((name, False))

    # Resumen final
    print_section("RESUMEN DE TESTS")
    all_passed = True
    for name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} - {name}")
        all_passed = all_passed and success

    return all_passed


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
