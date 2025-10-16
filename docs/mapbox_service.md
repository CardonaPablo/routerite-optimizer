# Mapbox Service Documentation

## Overview

El servicio de Mapbox se encarga de obtener matrices de distancia entre ubicaciones usando la Mapbox Distance Matrix API.

## Componentes

### MapboxClient

Cliente HTTP de bajo nivel para comunicación con Mapbox API.

**Métodos principales:**
- `get_distance_matrix(locations, profile)`: Obtener matriz para hasta 25 ubicaciones

### MapboxService

Servicio de alto nivel con lógica de batching.

**Métodos principales:**
- `get_full_distance_matrix(locations, profile)`: Obtener matriz para cualquier número de ubicaciones

## Batching Strategy

Cuando hay más de 25 ubicaciones:

1. Dividir en batches de 24 + origen
2. Hacer request por cada batch
3. Consolidar matrices
4. Aproximar valores faltantes con distancia euclidiana

### Detalles de Batching

- Cada batch incluye siempre la ubicación origen (índice 0)
- Se procesan las ubicaciones restantes en grupos de 24
- Para valores faltantes se usa aproximación con factor de corrección 1.3

## Rate Limiting

El servicio implementa rate limiting para respetar los límites de Mapbox:
- Free tier: ~600 requests/minuto
- Implementado con sliding window
- Configurable mediante `max_calls` y `period_seconds`

## Caching

Sistema de caché implementado para optimizar requests:
- Cache en memoria usando hashes MD5 como keys
- Keys generadas usando coordenadas ordenadas + perfil
- Preparado para expansión futura (ej: Redis, persistencia)

## Logging

Sistema especializado de logging para Mapbox:
- Log de requests con número de ubicaciones y perfil
- Log de responses con duración y status code
- Log de errores con detalles y request ID
- Integración con sistema general de logging

## Validación de Configuración

Validaciones implementadas:
- Token de Mapbox requerido y debe comenzar con 'pk.'
- Timeout debe ser positivo
- Valores numéricos dentro de rangos válidos

## Uso Típico

```python
from app.services import create_mapbox_service
from app.config import get_config

# Crear instancia del servicio
config = get_config()
mapbox_service = create_mapbox_service(config)

# Obtener matriz de distancias
result = mapbox_service.get_full_distance_matrix(
    locations=[
        {'lat': 20.6736, 'lng': -103.3440},
        {'lat': 20.7327, 'lng': -103.3932},
        # ... más ubicaciones ...
    ],
    profile='driving'
)

# El resultado incluye:
# - Matriz de duraciones (en minutos)
# - Matriz de distancias (en metros)
# - Metadatos sobre aproximaciones
```

## Consideraciones de Performance

- Use el caché cuando sea posible para requests frecuentes
- Considere el rate limiting al procesar grandes cantidades de ubicaciones
- Para matrices grandes, las aproximaciones pueden afectar la precisión
- Monitoree el porcentaje de aproximaciones en los logs
