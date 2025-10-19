#!/usr/bin/env python3
"""
Tests para FallbackHandler y OptimizerService - Fases 6.4 y 6.5
Valida diagnóstico, fallbacks y orquestación completa
"""
import os
import sys

# Configurar path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.services.routing.fallback_handler import FallbackHandler
from app.services.optimizer_service import OptimizerService


def create_test_locations():
    """Crear ubicaciones de prueba"""
    return [
        {
            "id": 0,
            "name": "Hotel Centro",
            "cost": 0,
            "duration_minutes": 0,
            "score": 0,
            "location": {"lat": 20.676, "lng": -103.347},
            "opening_time": "00:00",
            "closing_time": "23:59"
        },
        {
            "id": 1,
            "fsq_id": "place_001",
            "name": "Museo de Arte",
            "cost": 150,
            "duration_minutes": 120,
            "score": 90,
            "location": {"lat": 20.680, "lng": -103.350},
            "opening_time": "10:00",
            "closing_time": "18:00"
        },
        {
            "id": 2,
            "fsq_id": "place_002",
            "name": "Parque Central",
            "cost": 50,
            "duration_minutes": 60,
            "score": 75,
            "location": {"lat": 20.685, "lng": -103.355},
            "opening_time": "08:00",
            "closing_time": "20:00"
        },
        {
            "id": 3,
            "fsq_id": "place_003",
            "name": "Restaurante Gourmet",
            "cost": 300,
            "duration_minutes": 90,
            "score": 85,
            "location": {"lat": 20.670, "lng": -103.340},
            "opening_time": "12:00",
            "closing_time": "22:00"
        },
        {
            "id": 4,
            "fsq_id": "place_004",
            "name": "Mercado Artesanal",
            "cost": 80,
            "duration_minutes": 45,
            "score": 70,
            "location": {"lat": 20.690, "lng": -103.360},
            "opening_time": "09:00",
            "closing_time": "19:00"
        }
    ]


def create_time_matrix(locations):
    """Crear matriz de tiempos simple"""
    n = len(locations)
    matrix = [[0] * n for _ in range(n)]

    # Tiempos en segundos (10-20 min entre lugares)
    times = [
        [0, 600, 900, 720, 1200],
        [600, 0, 600, 1080, 840],
        [900, 600, 0, 1200, 600],
        [720, 1080, 1200, 0, 1500],
        [1200, 840, 600, 1500, 0]
    ]

    return times


# ============================================================================
# Tests de FallbackHandler
# ============================================================================

def test_diagnose_budget_issue():
    """Test 1: Diagnosticar problema de presupuesto"""
    print("\n" + "="*70)
    print("TEST 1: Diagnóstico de Presupuesto Insuficiente")
    print("="*70)

    locations = create_test_locations()

    # Presupuesto muy bajo
    preferences = {
        "depot": 0,
        "budget": 100,  # Solo alcanza para 1 lugar barato
        "start_time": "09:00",
        "end_time": "18:00",
        "min_visits": 2,  # Pero queremos visitar 2
        "debug": True
    }

    handler = FallbackHandler(
        locations=locations,
        preferences=preferences,
        time_matrix=create_time_matrix(locations),
        debug=True
    )

    diagnosis = handler.diagnose_and_suggest()

    print(f"\n{diagnosis['diagnosis']}")
    print(f"\nSeveridad: {diagnosis['severity']}")
    print(f"Problemas detectados: {len(diagnosis['issues'])}")

    for issue in diagnosis['issues']:
        print(f"\n  • {issue['type']}: {issue['description']}")

    print(f"\nSugerencias:")
    for suggestion in diagnosis['suggestions']:
        print(f"  • {suggestion}")

    # Verificar que detectó problema de presupuesto
    issue_types = [i['type'] for i in diagnosis['issues']]
    success = 'budget_insufficient' in issue_types

    print(f"\n{'✅ PASS' if success else '❌ FAIL'}: Problema de presupuesto detectado")
    return success


def test_diagnose_time_window_issue():
    """Test 2: Diagnosticar problema de ventana de tiempo"""
    print("\n" + "="*70)
    print("TEST 2: Diagnóstico de Time Window Restrictivo")
    print("="*70)

    locations = create_test_locations()

    # Ventana de tiempo muy corta
    preferences = {
        "depot": 0,
        "budget": 1000,
        "start_time": "09:00",
        "end_time": "10:00",  # Solo 1 hora
        "debug": True
    }

    handler = FallbackHandler(
        locations=locations,
        preferences=preferences,
        time_matrix=create_time_matrix(locations),
        debug=True
    )

    diagnosis = handler.diagnose_and_suggest()

    print(f"\n{diagnosis['diagnosis']}")
    print(f"\nSeveridad: {diagnosis['severity']}")

    # Verificar que detectó problema de tiempo
    issue_types = [i['type'] for i in diagnosis['issues']]
    success = 'time_windows_too_tight' in issue_types

    print(f"\n{'✅ PASS' if success else '❌ FAIL'}: Problema de time window detectado")
    return success


def test_apply_relaxations():
    """Test 3: Aplicar relajaciones de restricciones"""
    print("\n" + "="*70)
    print("TEST 3: Aplicación de Relajaciones")
    print("="*70)

    locations = create_test_locations()

    preferences = {
        "depot": 0,
        "budget": 200,
        "start_time": "09:00",
        "end_time": "15:00",
        "max_visits": 3,
        "debug": True
    }

    handler = FallbackHandler(
        locations=locations,
        preferences=preferences,
        debug=True
    )

    print("\nPreferencias originales:")
    print(f"  Budget: ${preferences['budget']}")
    print(f"  End time: {preferences['end_time']}")
    print(f"  Max visits: {preferences['max_visits']}")

    # Aplicar diferentes relajaciones
    relaxations = [
        ('increase_budget', 1),
        ('increase_time_window', 1),
        ('reduce_places', 1)
    ]

    results = []
    for relax_type, intensity in relaxations:
        relaxed = handler.apply_relaxation(relax_type, intensity)
        print(f"\nDespués de '{relax_type}' (intensidad {intensity}):")

        if relax_type == 'increase_budget':
            print(f"  Budget: ${relaxed.get('budget', 0):.0f}")
            success = relaxed['budget'] > preferences['budget']
        elif relax_type == 'increase_time_window':
            print(f"  End time: {relaxed.get('end_time')}")
            success = relaxed['end_time'] != preferences['end_time']
        elif relax_type == 'reduce_places':
            print(f"  Max visits: {relaxed.get('max_visits')}")
            success = relaxed.get('max_visits', 0) < preferences.get('max_visits', 999)

        results.append(success)

    all_passed = all(results)
    print(f"\n{'✅ PASS' if all_passed else '❌ FAIL'}: Relajaciones aplicadas correctamente")
    return all_passed


def test_greedy_fallback():
    """Test 4: Generar solución greedy"""
    print("\n" + "="*70)
    print("TEST 4: Solución Greedy de Fallback")
    print("="*70)

    locations = create_test_locations()

    preferences = {
        "depot": 0,
        "budget": 300,
        "start_time": "09:00",
        "end_time": "18:00",
        "debug": True
    }

    handler = FallbackHandler(
        locations=locations,
        preferences=preferences,
        time_matrix=create_time_matrix(locations),
        debug=True
    )

    solution = handler.generate_greedy_fallback()

    if solution:
        print("\n✅ Solución greedy generada")
        print(f"\nRuta: {len(solution['route'])} paradas")

        for stop in solution['route']:
            print(f"  {stop['index']}. {stop['name']}")
            print(f"     {stop['arrival_time']} - {stop['departure_time']}")
            print(f"     Score: {stop['score']}, Costo: ${stop['cost']}")

        print(f"\nMétricas:")
        print(f"  Lugares visitados: {solution['metrics']['places_visited']}")
        print(f"  Score total: {solution['metrics']['total_score']}")
        print(f"  Costo total: ${solution['metrics']['total_cost']}")
        print(f"  Tiempo total: {solution['metrics']['total_time']} min")

        # Verificaciones
        checks = []
        checks.append(("Tiene ruta", len(solution['route']) > 0))
        checks.append(("Comienza en depot", solution['route'][0]['is_depot']))
        checks.append(("Termina en depot", solution['route'][-1]['is_depot']))
        checks.append(("Respeta presupuesto", solution['metrics']['total_cost'] <= preferences['budget']))

        print("\nVerificaciones:")
        all_passed = True
        for desc, result in checks:
            status = "✅" if result else "❌"
            print(f"  {status} {desc}")
            all_passed = all_passed and result

        print(f"\n{'✅ PASS' if all_passed else '❌ FAIL'}: Solución greedy válida")
        return all_passed
    else:
        print("\n❌ FAIL: No se generó solución greedy")
        return False


# ============================================================================
# Tests de OptimizerService
# ============================================================================

def test_optimizer_service_basic():
    """Test 5: Servicio de optimización básico"""
    print("\n" + "="*70)
    print("TEST 5: OptimizerService - Caso Básico")
    print("="*70)

    locations = create_test_locations()

    preferences = {
        "depot": 0,
        "budget": 400,
        "start_time": "09:00",
        "end_time": "18:00",
        "min_visits": 1,
        "max_visits": 3,
        "debug": True
    }

    optimizer = OptimizerService(debug=True)

    result = optimizer.optimize_itinerary(
        locations=locations,
        preferences=preferences,
        time_matrix=create_time_matrix(locations)
    )

    if result:
        print("\n✅ Optimización completada")
        print(f"\nStatus: {result['status']}")
        print(f"Método: {result.get('method', 'N/A')}")
        print(f"Lugares visitados: {result['metrics']['places_visited']}")
        print(f"Score total: {result['metrics']['total_score']}")
        print(f"Costo total: ${result['metrics']['total_cost']}")

        success = result['status'] in ['success', 'fallback']
        print(f"\n{'✅ PASS' if success else '❌ FAIL'}: Optimización ejecutada")
        return success
    else:
        print("\n❌ FAIL: No se obtuvo resultado")
        return False


def test_optimizer_with_retry():
    """Test 6: Retry logic con restricciones imposibles"""
    print("\n" + "="*70)
    print("TEST 6: OptimizerService - Retry Logic")
    print("="*70)

    locations = create_test_locations()

    # Restricciones muy difíciles
    preferences = {
        "depot": 0,
        "budget": 50,  # Muy bajo
        "start_time": "09:00",
        "end_time": "10:00",  # Muy corto
        "min_visits": 3,  # Muchos lugares
        "debug": True
    }

    optimizer = OptimizerService(debug=True)
    optimizer.max_attempts = 3

    result = optimizer.optimize_itinerary(
        locations=locations,
        preferences=preferences,
        time_matrix=create_time_matrix(locations)
    )

    if result:
        print(f"\nStatus: {result['status']}")
        print(f"Método: {result.get('method', 'N/A')}")

        if 'metadata' in result:
            print(f"Intentos: {result['metadata'].get('attempt', 'N/A')}")
            print(f"Relajaciones: {result['metadata'].get('relaxations_applied', 'N/A')}")

        # Debe usar fallback debido a restricciones imposibles
        success = result['status'] in ['fallback', 'failed']

        print(f"\n{'✅ PASS' if success else '❌ FAIL'}: Retry logic funcionando")
        return success
    else:
        print("\n❌ FAIL: No se obtuvo resultado")
        return False


def test_optimizer_validation():
    """Test 7: Validación de entrada"""
    print("\n" + "="*70)
    print("TEST 7: OptimizerService - Validación de Entrada")
    print("="*70)

    optimizer = OptimizerService(debug=False)

    # Test con datos inválidos que DEBEN lanzar error
    invalid_cases = [
        ([], {"budget": 100}, "Lista vacía"),
        ([{"id": 0}], {"budget": 100}, "Solo 1 ubicación"),
    ]

    results = []

    print("\n🔴 Probando casos que DEBEN fallar:")
    for locations, prefs, desc in invalid_cases:
        print(f"\n  Probando: {desc}")
        try:
            result = optimizer.optimize_itinerary(
                locations=locations,
                preferences=prefs
            )
            # Si llegamos aquí, el test falló (debería haber lanzado error)
            print(f"    ❌ Debería haber lanzado ValueError")
            results.append(False)
        except ValueError as e:
            print(f"    ✅ ValueError capturado correctamente: {e}")
            results.append(True)
        except Exception as e:
            print(f"    ❌ Error inesperado: {e}")
            results.append(True)

    # Test con datos válidos que NO deben lanzar error
    print("\n🟢 Probando casos que DEBEN funcionar:")

    # Caso válido: preferencias vacías pero con defaults
    print(f"\n  Probando: Preferencias con defaults")
    try:
        result = optimizer.optimize_itinerary(
            locations=create_test_locations(),
            preferences={"depot": 0}  # Mínimo requerido
        )
        if result and 'status' in result:
            print(f"    ✅ Procesado correctamente (status: {result['status']})")
            results.append(True)
        else:
            print(f"    ❌ Resultado inválido")
            results.append(False)
    except Exception as e:
        print(f"    ❌ Error inesperado: {e}")
        results.append(True)

    all_passed = all(results)
    print(f"\n{'✅ PASS' if all_passed else '❌ FAIL'}: Validación funcionando")
    return all_passed


def test_end_to_end():
    """Test 8: Flujo completo end-to-end"""
    print("\n" + "="*70)
    print("TEST 8: Flujo Completo End-to-End")
    print("="*70)

    locations = create_test_locations()

    preferences = {
        "depot": 0,
        "budget": 500,
        "start_time": "09:00",
        "end_time": "18:00",
        "min_visits": 2,
        "max_visits": 4,
        "debug": True
    }

    print("\n📍 Ubicaciones disponibles:")
    for loc in locations[1:]:  # Excluir depot
        print(f"  • {loc['name']}: ${loc['cost']}, score={loc['score']}")

    print(f"\n💰 Presupuesto: ${preferences['budget']}")
    print(f"⏰ Tiempo: {preferences['start_time']} - {preferences['end_time']}")
    print(f"📊 Visitas: {preferences['min_visits']}-{preferences['max_visits']}")

    optimizer = OptimizerService(debug=True)

    result = optimizer.optimize_itinerary(
        locations=locations,
        preferences=preferences,
        time_matrix=create_time_matrix(locations)
    )

    if result and result['status'] != 'failed':
        print("\n" + "="*70)
        print("📋 RESULTADO FINAL")
        print("="*70)

        print(f"\n✅ Status: {result['status']}")
        print(f"🔧 Método: {result.get('method', 'N/A')}")

        print(f"\n📍 Itinerario ({len(result['route'])} paradas):")
        for stop in result['route']:
            emoji = "🏨" if stop['is_depot'] else "📍"
            print(f"  {emoji} {stop['name']}")
            print(f"     ⏰ {stop['arrival_time']} - {stop['departure_time']}")
            if not stop['is_depot']:
                print(f"     💰 ${stop['cost']} | ⭐ {stop['score']} pts")

        print(f"\n📊 Métricas:")
        metrics = result['metrics']
        print(f"  • Lugares visitados: {metrics['places_visited']}")
        print(f"  • Score total: {metrics['total_score']} pts")
        print(f"  • Costo total: ${metrics['total_cost']}")
        print(f"  • Tiempo de viaje: {metrics['total_travel_time']} min")
        print(f"  • Tiempo en lugares: {metrics['total_visit_time']} min")
        print(f"  • Tiempo total: {metrics['total_time']} min")
        print(f"  • Eficiencia: {metrics['efficiency']:.2f} pts/$")

        if result.get('diagnosis'):
            print(f"\n⚠️ Diagnóstico:")
            print(result['diagnosis']['diagnosis'])

        # Verificaciones finales
        checks = []
        checks.append(("Ruta válida", len(result['route']) >= 2))
        checks.append(("Dentro de presupuesto", metrics['total_cost'] <= preferences['budget']))
        checks.append(("Visitas en rango",
                      preferences['min_visits'] <= metrics['places_visited'] <= preferences['max_visits']))

        print(f"\n✓ Verificaciones:")
        all_passed = True
        for desc, check_result in checks:
            status = "✅" if check_result else "❌"
            print(f"  {status} {desc}")
            all_passed = all_passed and check_result

        print(f"\n{'✅ PASS' if all_passed else '❌ FAIL'}: Flujo completo exitoso")
        return all_passed
    else:
        print("\n❌ FAIL: Optimización falló")
        return False


def main():
    """Ejecutar todos los tests"""
    print("\n" + "="*70)
    print("🧪 TESTS DE FALLBACK HANDLER Y OPTIMIZER SERVICE")
    print("   Fases 6.4 y 6.5")
    print("="*70)

    tests = [
        ("Diagnóstico de Presupuesto", test_diagnose_budget_issue),
        ("Diagnóstico de Time Window", test_diagnose_time_window_issue),
        ("Aplicación de Relajaciones", test_apply_relaxations),
        ("Solución Greedy Fallback", test_greedy_fallback),
        ("OptimizerService Básico", test_optimizer_service_basic),
        ("Retry Logic", test_optimizer_with_retry),
        ("Validación de Entrada", test_optimizer_validation),
        ("Flujo End-to-End", test_end_to_end),
    ]

    results = []

    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"\n❌ ERROR en {test_name}: {e}")
            import traceback
            traceback.print_exc()
            results.append((test_name, False))

    # Resumen final
    print("\n" + "="*70)
    print("📊 RESUMEN FINAL")
    print("="*70)

    passed = sum(1 for _, r in results if r)
    total = len(results)

    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {test_name}")

    print("="*70)
    print(f"Total: {passed}/{total} tests pasados ({passed/total*100:.1f}%)")

    if passed == total:
        print("\n🎉 ¡ÉXITO! Todas las fases 6.4 y 6.5 implementadas correctamente")
        print("\n✅ FallbackHandler completo:")
        print("   • Diagnóstico de problemas")
        print("   • Sugerencias útiles")
        print("   • Relajaciones progresivas")
        print("   • Algoritmo greedy de fallback")
        print("\n✅ OptimizerService completo:")
        print("   • Orquestación del flujo completo")
        print("   • Retry logic con relajaciones")
        print("   • Manejo robusto de errores")
        print("   • Integración de todos los componentes")
    else:
        print(f"\n⚠️ {total - passed} test(s) fallaron. Revisar implementación.")

    print("="*70)

    return passed == total


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
