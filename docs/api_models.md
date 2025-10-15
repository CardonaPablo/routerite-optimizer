# Documentación de Modelos API - RouteRite Optimizer

Este documento describe la estructura de los modelos de datos utilizados en el servicio optimizador de itinerarios RouteRite.

## 1. Overview

El optimizador de rutas está diseñado para recibir un conjunto de lugares candidatos y generar un itinerario optimizado basado en restricciones de tiempo, presupuesto y preferencias del usuario.

### Jerarquía de Modelos

```
Request Models                              Response Models
------------------                          ------------------
OptimizationPayload                         OptimizationResponse / OptimizationErrorResponse
├── ItineraryData                           ├── OptimizedActivity[] / ErrorData
│   ├── OriginData                          │   ├── PlaceInResponse / DiagnosisData
│   ├── TimeWindowData                      │   ├── TimingData / SuggestionData[]
│   ├── BudgetData                          │   └── CostData / AlternativeOptions
│   ├── ConstraintsData                     ├── SummaryData / SolverStats
│   │   ├── ActivitiesConstraints          │   ├── TimeStats
│   │   └── TravelConstraints              │   ├── BudgetStats
│   └── PreferencesData                     │   └── QualityStats
└── CandidatePlace[]                        └── MetadataResponse
    ├── LocationData                    
    ├── CategoryData                    
    └── HoursData (opcional)            
```

### Flujo de Datos

1. El cliente envía un `OptimizationPayload` al endpoint `/optimize-itinerary`
2. El servicio valida el payload y procesa la solicitud
3. Si tiene éxito, retorna un `OptimizationResponse` con actividades optimizadas
4. Si falla, retorna un `OptimizationErrorResponse` con diagnóstico y sugerencias

## 2. Request Models

### OptimizationPayload

Modelo principal que contiene toda la información para realizar la optimización.

| Campo | Tipo | Descripción | Requerido |
|-------|------|-------------|-----------|
| itinerary | ItineraryData | Datos del itinerario a optimizar | Sí |
| candidate_places | CandidatePlace[] | Lista de lugares candidatos (5-100) | Sí |
| metadata | Object | Metadatos de la solicitud | Sí |

#### Metadata del Payload

| Campo | Tipo | Descripción | Requerido |
|-------|------|-------------|-----------|
| request_id | UUID | Identificador único de la solicitud | Sí |
| destination | string | Nombre del destino | Sí |
| travelers_count | integer | Número de viajeros | Sí |
| timestamp | ISO8601 | Timestamp de la solicitud | Sí |

### ItineraryData

Contiene toda la información del itinerario a optimizar.

| Campo | Tipo | Descripción | Requerido |
|-------|------|-------------|-----------|
| id | integer | ID del itinerario en el sistema | Sí |
| date | string (YYYY-MM-DD) | Fecha del itinerario | Sí |
| origin | OriginData | Punto de origen del itinerario | Sí |
| time_window | TimeWindowData | Ventana de tiempo disponible | Sí |
| budget | BudgetData | Información de presupuesto | Sí |
| constraints | ConstraintsData | Restricciones del itinerario | Sí |
| preferences | PreferencesData | Preferencias del usuario | Sí |

### TimeWindowData

Define la ventana de tiempo disponible para el itinerario.

| Campo | Tipo | Descripción | Requerido | Validaciones |
|-------|------|-------------|-----------|-------------|
| start | string (HH:MM) | Hora de inicio | Sí | Formato HH:MM |
| end | string (HH:MM) | Hora de fin | Sí | Formato HH:MM, posterior a start |
| total_minutes | integer | Duración total en minutos | Sí | ≥ 180 (3 horas) |

**Validaciones adicionales:**
- Si total_minutes no coincide con la diferencia entre start y end (±5 min), se ajusta automáticamente.

### BudgetData

Define el presupuesto para el itinerario.

| Campo | Tipo | Descripción | Requerido | Validaciones |
|-------|------|-------------|-----------|-------------|
| total | float | Presupuesto total para el día (MXN) | Sí | > 0 |
| avg_per_activity | float | Presupuesto promedio por actividad | Sí | > 0 |
| max_per_activity | float | Presupuesto máximo por actividad | Sí | > 0, ≤ total |

### ConstraintsData

Agrupa las restricciones para el itinerario.

| Campo | Tipo | Descripción | Requerido |
|-------|------|-------------|-----------|
| activities | ActivitiesConstraints | Restricciones sobre número de actividades | Sí |
| travel | TravelConstraints | Restricciones sobre tiempos de viaje | Sí |

#### ActivitiesConstraints

| Campo | Tipo | Descripción | Default | Validaciones |
|-------|------|-------------|---------|-------------|
| min | integer | Número mínimo de actividades | 3 | ≥ 1 |
| max | integer | Número máximo de actividades | 7 | ≤ 10 |
| target | integer | Número objetivo de actividades | 5 | min ≤ target ≤ max |

#### TravelConstraints

| Campo | Tipo | Descripción | Default | Validaciones |
|-------|------|-------------|---------|-------------|
| max_travel_time_between | integer | Tiempo máximo entre actividades (minutos) | 30 | > 0, ≤ 120 |
| total_travel_time_budget | integer | Presupuesto total de tiempo de viaje (minutos) | - | > 0 |

### PreferencesData

Define las preferencias del usuario para el itinerario.

| Campo | Tipo | Descripción | Default | Validaciones |
|-------|------|-------------|---------|-------------|
| experience_type_ids | string[] | IDs de tipos de experiencia preferidos | - | min_items=1 |
| prioritize_quality | boolean | Si es True, prioriza calidad sobre cantidad | true | - |
| balance_categories | boolean | Si es True, balancear tipos de experiencia | true | - |

### CandidatePlace

Representa un lugar candidato para incluir en el itinerario.

| Campo | Tipo | Descripción | Requerido | Default | Validaciones |
|-------|------|-------------|-----------|---------|-------------|
| fsq_id | string | Identificador único de Foursquare | Sí | - | - |
| name | string | Nombre del lugar | Sí | - | min_length=1 |
| location | LocationData | Coordenadas geográficas | Sí | - | - |
| category | CategoryData | Categoría principal | Sí | - | - |
| rating | float | Calificación (0-10) | No | null | 0-10 |
| price_level | integer | Nivel de precio (1-4) | No | 2 | 1-4 |
| distance_from_origin | float | Distancia desde el origen (metros) | Sí | - | ≥ 0 |
| score | float | Puntuación calculada (0-100) | Sí | - | 0-100 |
| estimated_cost | float | Costo estimado en MXN | Sí | - | ≥ 0 |
| estimated_duration | integer | Duración estimada (minutos) | Sí | - | ≥ 15 |
| photos | string[] | URLs de fotos | No | [] | URLs válidas |
| hours | HoursData | Información de horarios | No | null | - |
| description | string | Descripción del lugar | No | "" | - |

### LocationData

Representa coordenadas geográficas.

| Campo | Tipo | Descripción | Validaciones |
|-------|------|-------------|-------------|
| lat | float | Latitud en grados decimales | -90 a 90 |
| lng | float | Longitud en grados decimales | -180 a 180 |

**Validaciones adicionales:**
- Las coordenadas (0,0) no son válidas

### CategoryData

Representa la categoría de un lugar.

| Campo | Tipo | Descripción | Validaciones |
|-------|------|-------------|-------------|
| id | string | ID de categoría | min_length=1 |
| name | string | Nombre de la categoría | min_length=1 |

### HoursData

Representa los horarios de apertura de un lugar.

| Campo | Tipo | Descripción | Requerido | Validaciones |
|-------|------|-------------|-----------|-------------|
| display | string | Horario en formato legible | Sí | - |
| is_open | boolean | Indica si está abierto en la fecha del itinerario | Sí | - |
| opening_time | string | Hora de apertura (HH:MM) | No | Formato HH:MM |
| closing_time | string | Hora de cierre (HH:MM) | No | Formato HH:MM |

**Validaciones adicionales:**
- Si is_open es True, opening_time y closing_time son requeridos
- closing_time debe ser posterior a opening_time (o cruce de medianoche)

## 3. Response Models

### OptimizationResponse (Éxito)

Respuesta cuando la optimización es exitosa.

| Campo | Tipo | Descripción |
|-------|------|-------------|
| success | boolean | Siempre true para respuestas exitosas |
| request_id | string | UUID del request original |
| itinerary_id | integer | ID del itinerario |
| optimized_activities | OptimizedActivity[] | Lista de actividades optimizadas |
| summary | SummaryData | Resumen estadístico del itinerario |
| optimization_info | OptimizationInfo | Información del proceso de optimización |
| metadata | MetadataResponse | Metadatos de la respuesta |

### OptimizedActivity

Representa una actividad optimizada en el itinerario.

| Campo | Tipo | Descripción | Validaciones |
|-------|------|-------------|-------------|
| sequence | integer | Orden en el itinerario (1-N) | ≥ 1 |
| place | PlaceInResponse | Información del lugar | - |
| timing | TimingData | Información de horarios | - |
| cost | CostData | Información de costo | - |
| score | float | Score del lugar (0-100) | 0-100 |
| notes | string[] | Notas y recomendaciones | Default: [] |

### TimingData

Información de horarios de una actividad.

| Campo | Tipo | Descripción | Validaciones |
|-------|------|-------------|-------------|
| arrival_time | string | Hora de llegada (HH:MM) | Formato HH:MM |
| departure_time | string | Hora de salida (HH:MM) | Formato HH:MM, posterior a arrival |
| visit_duration_minutes | integer | Duración de la visita | ≥ 15 |
| travel_time_from_previous | integer | Minutos de viaje desde actividad anterior | ≥ 0 |
| travel_distance_from_previous | integer | Metros de distancia desde actividad anterior | ≥ 0 |

### CostData

Información de costo de una actividad.

| Campo | Tipo | Descripción | Default | Validaciones |
|-------|------|-------------|---------|-------------|
| estimated | float | Costo estimado | - | ≥ 0 |
| currency | string | Código de moneda | "MXN" | 3 letras mayúsculas |

### SummaryData

Resumen completo del itinerario generado.

| Campo | Tipo | Descripción |
|-------|------|-------------|
| activities_count | integer | Número de actividades en el itinerario |
| time_stats | TimeStats | Estadísticas de tiempo |
| budget_stats | BudgetStats | Estadísticas de presupuesto |
| quality_stats | QualityStats | Estadísticas de calidad |

### OptimizationErrorResponse (Error)

Respuesta cuando la optimización falla.

| Campo | Tipo | Descripción |
|-------|------|-------------|
| success | boolean | Siempre false para respuestas de error |
| request_id | string | UUID del request original |
| itinerary_id | integer | ID del itinerario |
| error | ErrorData | Información completa del error |
| solver_stats | SolverStats | Estadísticas del solver |
| metadata | MetadataResponse | Metadatos de la respuesta |

### ErrorData

Información completa del error.

| Campo | Tipo | Descripción | Validaciones |
|-------|------|-------------|-------------|
| code | string | Código de error | De ERROR_CODES |
| message | string | Mensaje descriptivo | No vacío |
| diagnosis | DiagnosisData | Diagnóstico detallado | - |
| suggestions | SuggestionData[] | Lista de sugerencias | min_items=1 |
| alternative_options | AlternativeOptions | Opciones alternativas | - |

### DiagnosisData

Diagnóstico del problema.

| Campo | Tipo | Descripción | Default | Validaciones |
|-------|------|-------------|---------|-------------|
| primary_issue | string | Código del problema | - | De ERROR_CODES |
| details | string | Descripción detallada | - | No vacío |
| constraints_violated | string[] | Restricciones violadas | [] | - |

### SuggestionData

Sugerencia para resolver el problema.

| Campo | Tipo | Descripción | Requerido | Validaciones |
|-------|------|-------------|-----------|-------------|
| action | string | Acción recomendada | Sí | No vacío |
| description | string | Descripción de la acción | Sí | No vacío |
| example | string | Ejemplo concreto | No | - |
| impact | string | Impacto esperado | No | - |
| reason | string | Razón de la sugerencia | No | - |

## 4. Validation Rules

El sistema implementa las siguientes reglas de validación:

### Reglas Generales
- Todos los campos marcados como requeridos deben estar presentes
- Los tipos deben coincidir con lo especificado (string, integer, etc.)
- Los arrays deben respetar sus restricciones de longitud mínima/máxima

### Validaciones Específicas
- **Coordenadas geográficas**: Latitud entre -90 y 90, Longitud entre -180 y 180
- **Formatos de tiempo**: Todas las horas deben estar en formato "HH:MM"
- **Formatos de fecha**: Las fechas deben estar en formato "YYYY-MM-DD"
- **URLs**: Las URLs de fotos deben comenzar con http:// o https://
- **Códigos de moneda**: 3 letras mayúsculas (ej: MXN, USD)
- **UUID**: Debe ser un UUID válido

### Validaciones de Coherencia
- En TimeWindowData: El total_minutes debe coincidir aproximadamente con la diferencia entre start y end
- En TimingData: La duración de visita debe coincidir con la diferencia entre arrival_time y departure_time
- En BudgetStats: budget_remaining debe ser budget_available - total_estimated_cost
- En OptimizationResponse: El número de actividades debe coincidir con summary.activities_count

## 5. Error Codes

| Código | Descripción | Uso |
|--------|-------------|-----|
| NO_FEASIBLE_SOLUTION | No se encontró solución factible | Cuando no es posible satisfacer todas las restricciones |
| INSUFFICIENT_TIME | Tiempo insuficiente | Cuando la ventana de tiempo es muy corta para las actividades requeridas |
| INSUFFICIENT_BUDGET | Presupuesto insuficiente | Cuando el presupuesto no cubre el mínimo de actividades |
| NOT_ENOUGH_PLACES | Lugares insuficientes | Cuando no hay suficientes lugares candidatos que cumplan los criterios |
| ALL_PLACES_TOO_FAR | Lugares demasiado lejanos | Cuando todos los lugares están fuera del alcance máximo |
| SOLVER_TIMEOUT | Timeout del solver | Cuando el optimizador agota el tiempo máximo sin encontrar solución |
| INVALID_PARAMETERS | Parámetros inválidos | Cuando hay problemas con los parámetros de entrada |

## Ejemplos

### Ejemplo de Request

```json
{
  "itinerary": {
    "id": 123,
    "date": "2025-11-15",
    "origin": {
      "lat": 20.6736,
      "lng": -103.3440
    },
    "time_window": {
      "start": "09:00",
      "end": "18:00",
      "total_minutes": 540
    },
    "budget": {
      "total": 1500.0,
      "avg_per_activity": 300.0,
      "max_per_activity": 750.0
    },
    "constraints": {
      "activities": {
        "min": 3,
        "max": 7,
        "target": 5
      },
      "travel": {
        "max_travel_time_between": 30,
        "total_travel_time_budget": 135
      }
    },
    "preferences": {
      "experience_type_ids": ["4bf58dd8d48988d17b941735"],
      "prioritize_quality": true,
      "balance_categories": true
    }
  },
  "candidate_places": [
    {
      "fsq_id": "4c1f85fd63750f47523cbb67",
      "name": "Zoológico Guadalajara",
      "location": {
        "lat": 20.73277,
        "lng": -103.393265
      },
      "category": {
        "id": "4bf58dd8d48988d17b941735",
        "name": "Zoo"
      },
      "rating": 8.8,
      "price_level": 2,
      "distance_from_origin": 8542,
      "score": 87.5,
      "estimated_cost": 300.0,
      "estimated_duration": 120,
      "photos": [
        "https://example.com/photo1.jpg",
        "https://example.com/photo2.jpg"
      ],
      "hours": {
        "display": "09:00 - 18:00",
        "is_open": true,
        "opening_time": "09:00",
        "closing_time": "18:00"
      },
      "description": "Zoológico con gran variedad de especies"
    }
    // ... más lugares
  ],
  "metadata": {
    "request_id": "550e8400-e29b-41d4-a716-446655440000",
    "destination": "Guadalajara",
    "travelers_count": 2,
    "timestamp": "2025-10-15T14:30:00Z"
  }
}
```

### Ejemplo de Response (Éxito)

```json
{
  "success": true,
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "itinerary_id": 123,
  "optimized_activities": [
    {
      "sequence": 1,
      "place": {
        "fsq_id": "4c1f85fd63750f47523cbb67",
        "name": "Zoológico Guadalajara",
        "location": {
          "lat": 20.73277,
          "lng": -103.393265
        },
        "category": {
          "id": "4bf58dd8d48988d17b941735",
          "name": "Zoo"
        },
        "rating": 8.8,
        "price_level": 2,
        "photos": [
          "https://example.com/photo1.jpg"
        ],
        "description": "Zoológico con gran variedad de especies"
      },
      "timing": {
        "arrival_time": "09:15",
        "departure_time": "11:15",
        "visit_duration_minutes": 120,
        "travel_time_from_previous": 15,
        "travel_distance_from_previous": 8542
      },
      "cost": {
        "estimated": 300.0,
        "currency": "MXN"
      },
      "score": 87.5,
      "notes": [
        "Lugar altamente recomendado",
        "Horario: 09:00 - 18:00"
      ]
    }
    // ... más actividades
  ],
  "summary": {
    "activities_count": 5,
    "time_stats": {
      "first_arrival": "09:15",
      "last_departure": "18:00",
      "total_duration_minutes": 525,
      "total_visit_time_minutes": 435,
      "total_travel_time_minutes": 90,
      "time_utilization": 0.97
    },
    "budget_stats": {
      "total_estimated_cost": 1180.0,
      "budget_available": 1500.0,
      "budget_remaining": 320.0,
      "budget_utilization": 0.79,
      "currency": "MXN"
    },
    "quality_stats": {
      "average_score": 88.0,
      "average_rating": 8.96,
      "categories_distribution": {
        "Museum": 1,
        "Landmark": 1,
        "Market": 1,
        "Restaurant": 1,
        "Zoo": 1
      }
    }
  },
  "optimization_info": {
    "solution_status": "OPTIMAL",
    "objective_value": 1234.56,
    "solve_time_seconds": 0.85,
    "candidates_provided": 5,
    "candidates_selected": 5,
    "selection_ratio": 1.0,
    "algorithm": "CP-SAT"
  },
  "metadata": {
    "generated_at": "2025-10-15T14:35:42.123Z",
    "processor": "flask-optimizer-v1.0",
    "optimization_model": "TSP-with-time-windows"
  }
}
```

### Ejemplo de Response (Error)

```json
{
  "success": false,
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "itinerary_id": 123,
  "error": {
    "code": "INSUFFICIENT_TIME",
    "message": "No es posible crear un itinerario con el tiempo disponible",
    "diagnosis": {
      "primary_issue": "INSUFFICIENT_TIME",
      "details": "La ventana de tiempo disponible es insuficiente para visitar al menos 3 lugares con sus tiempos mínimos de visita y traslado.",
      "constraints_violated": [
        "min_activities",
        "visit_duration"
      ]
    },
    "suggestions": [
      {
        "action": "extend_time_window",
        "description": "Ampliar la ventana de tiempo disponible",
        "example": "Considerar un horario de 08:00 a 18:00 (10 horas)",
        "impact": "Permitiría incluir más actividades o duraciones más extensas",
        "reason": "La ventana actual es demasiado corta para las actividades solicitadas"
      },
      {
        "action": "reduce_min_activities",
        "description": "Reducir el número mínimo de actividades",
        "example": "Cambiar de 3 a 2 actividades mínimas",
        "impact": "Permitiría crear un itinerario menos denso pero factible"
      }
    ],
    "alternative_options": {
      "relaxed_solution_available": true,
      "retry_recommended": false,
      "fallback_mode": "manual_selection"
    }
  },
  "solver_stats": {
    "solution_status": "INFEASIBLE",
    "solve_time_seconds": 0.35,
    "candidates_evaluated": 5,
    "feasibility_checks_performed": 24
  },
  "metadata": {
    "generated_at": "2025-10-15T14:32:18Z",
    "processor": "flask-optimizer-v1.0",
    "optimization_model": "TSP-with-time-windows"
  }
}
```
