# 🎯 Revisión Fundamental: Algoritmo de Optimización con OR-Tools

## 📋 Análisis de la Documentación Oficial

### 🔗 Fuentes Consultadas
- [VRPTW (Vehicle Routing Problem with Time Windows)](https://developers.google.com/optimization/routing/vrptw)
- [Penalties for Optional Visits](https://developers.google.com/optimization/routing/penalties)

---

## 🧠 Algoritmo de Alto Nivel: TSP con Time Windows + Penalties

### 📊 Problema a Resolver
**Traveling Salesman Problem con Nodos Opcionales y Time Windows**

```
INPUT:
├── Depot (origen/destino obligatorio)
├── N lugares candidatos (opcionales)
├── Matriz de distancias/tiempo
├── Time windows por lugar
├── Costos por lugar
├── Scores/preferencias por lugar
└── Presupuesto total

OUTPUT:
└── Ruta óptima: depot → lugares_seleccionados → depot
    ├── Maximiza valor (scores)
    ├── Respeta time windows
    ├── Respeta presupuesto
    └── Minimiza tiempo/distancia total
```

---

## 🔧 Herramientas Específicas de OR-Tools

### 1. **RoutingIndexManager**
```python
# Convierte entre índices de routing y nodos del problema
manager = pywrapcp.RoutingIndexManager(
    num_nodes,      # Total de ubicaciones (depot + candidatos)
    num_vehicles,   # 1 (TSP)
    depot          # Índice del depot (0)
)
```

### 2. **RoutingModel**
```python
# Modelo principal del problema de routing
routing = pywrapcp.RoutingModel(manager)
```

### 3. **Transit Callback** ⭐
```python
# Función que calcula costo de ir del nodo i al nodo j
def transit_callback(from_index, to_index):
    from_node = manager.IndexToNode(from_index)
    to_node = manager.IndexToNode(to_index)
    return distance_matrix[from_node][to_node]

# Registrar y usar como función objetivo
callback_index = routing.RegisterTransitCallback(transit_callback)
routing.SetArcCostEvaluatorOfAllVehicles(callback_index)
```

### 4. **Dimensiones (Dimensions)** 🎯
```python
# Para Time Windows
routing.AddDimension(
    time_callback_index,
    slack_max,           # Tiempo de espera máximo
    time_max,           # Tiempo total máximo
    fix_start_cumul_to_zero=True,
    dimension_name="Time"
)

# Para Presupuesto
routing.AddDimension(
    cost_callback_index,
    0,                  # Sin slack en costo
    budget_max,         # Presupuesto máximo
    fix_start_cumul_to_zero=True,
    dimension_name="Cost"
)
```

### 5. **Time Windows** ⏰
```python
time_dimension = routing.GetDimensionOrDie("Time")
for location_idx in range(1, num_locations):
    index = manager.NodeToIndex(location_idx)
    time_dimension.CumulVar(index).SetRange(
        opening_time,   # Hora de apertura
        closing_time    # Hora de cierre
    )
```

### 6. **Penalties + AddDisjunction** 🏆
```python
# Hacer nodos opcionales con penalties
for location_idx in range(1, num_locations):
    node_index = manager.NodeToIndex(location_idx)
    penalty = calculate_penalty(location)
    
    # CLAVE: penalty alto = prioritario, penalty bajo = fácil de dropear
    routing.AddDisjunction([node_index], penalty)
```

---

## 🔍 Análisis de Nuestra Implementación Actual

### ✅ **Elementos Correctos**
1. **Estructura básica**: RoutingIndexManager + RoutingModel ✓
2. **Transit callback**: Registrado correctamente ✓
3. **AddDisjunction**: Implementado para nodos opcionales ✓
4. **Time dimension**: Estructura creada ✓
5. **Cost dimension**: Estructura creada ✓

### ❌ **Problemas Identificados**

#### 1. **Time Callback Incorrecto**
```python
# PROBLEMA ACTUAL:
def time_callback(from_index, to_index):
    # Incluye visit_duration en el callback de tránsito
    return travel_time + visit_duration  # ❌ INCORRECTO
```

**🔧 SOLUCIÓN**: Según la documentación oficial, el transit callback debe ser **solo tiempo de viaje**. La duración de visita se maneja con **Slack** en la dimensión.

#### 2. **Time Windows Demasiado Restrictivos**
```python
# PROBLEMA: Time windows muy estrictos causan infactibilidad
cumul_var.SetRange(opening_seconds, closing_seconds)  # Muy restrictivo
```

#### 3. **Penalties Mal Calculados**
```python
# PROBLEMA: Lógica de penalties invertida
penalty = score * weight * multiplier  # Alto score = Alto penalty ❌
```

**🔧 SOLUCIÓN**: Penalty alto significa "costoso de dropear" = "prioritario". Necesitamos penalties más altos para lugares con mejor score.

#### 4. **Falta Configuración de Slack**
```python
# FALTA: Slack para tiempo de visita
routing.AddDimension(
    time_callback_index,
    slack_max,  # ❌ No configurado correctamente
    # ...
)
```

---

## 🛠️ **Algoritmo Corregido de Alto Nivel**

### **FASE 1: Construcción del Modelo**
```
1. Crear RoutingIndexManager(num_locations, 1, depot=0)
2. Crear RoutingModel(manager)
3. Registrar transit_callback (SOLO tiempo de viaje)
4. SetArcCostEvaluatorOfAllVehicles(callback_index)
```

### **FASE 2: Agregar Dimensión de Tiempo**
```
1. Crear time_callback (solo travel time)
2. AddDimension con slack apropiado
3. Configurar time windows POR RANGO
4. Agregar visit duration como SLACK
```

### **FASE 3: Agregar Dimensión de Costo**
```
1. Crear cost_callback (costo por visita)
2. AddDimension con capacity = budget
3. Sin slack (costo exacto)
```

### **FASE 4: Configurar Penalties**
```
Para cada lugar candidato:
1. Calcular penalty = f(score, importance)
2. AddDisjunction([node], penalty)

FÓRMULA CORREGIDA:
penalty = (max_score - score + 1) * weight * base_multiplier
// Menor score = Mayor penalty = Más fácil de dropear
```

### **FASE 5: Resolver**
```
1. Configurar SearchParameters
2. SolveWithParameters()
3. Extraer solución si status == ROUTING_SUCCESS
```

---

## 🎯 **Implementación Corregida: Puntos Clave**

### 1. **Transit Callback Simplificado**
```python
def travel_time_callback(from_index, to_index):
    from_node = manager.IndexToNode(from_index)
    to_node = manager.IndexToNode(to_index)
    # SOLO tiempo de viaje, NO duración de visita
    return time_matrix[from_node][to_node]
```

### 2. **Slack para Duración de Visita**
```python
# Calcular slack máximo basado en duraciones de visita
max_visit_duration = max(loc.get('duration_minutes', 60) * 60 for loc in locations[1:])

routing.AddDimension(
    time_callback_index,
    max_visit_duration,  # Slack = duración máxima de visita
    total_time_budget,   # Capacity = tiempo total disponible
    True,
    "Time"
)
```

### 3. **Time Windows Graduales**
```python
# En lugar de ventanas estrictas, usar rangos amplios
# con penalization suave via solver parameters
for location_idx in range(1, num_locations):
    # Ventana más amplia: ±2 horas del horario nominal
    early_time = max(0, nominal_opening - 2*3600)
    late_time = min(24*3600, nominal_closing + 2*3600)
    
    cumul_var.SetRange(early_time, late_time)
```

### 4. **Penalty Invertido**
```python
def calculate_penalty(location):
    score = location.get('score', 50)
    # INVERTIR: menor score = mayor penalty (más fácil de dropear)
    inverted_score = 100 - score
    penalty = inverted_score * weight * multiplier
    return max(penalty, min_penalty)
```

---

## 📈 **Métricas de Éxito**

### **Indicadores de que la implementación es correcta:**
1. **Solver Status = 1** (ROUTING_SUCCESS) consistentemente
2. **Time Windows respetados** sin infactibilidad
3. **Penalties funcionando**: lugares con mayor score aparecen más frecuentemente en soluciones
4. **Presupuesto respetado** en todas las soluciones
5. **No segmentation faults** ni crashes

### **Casos de Prueba:**
1. **Problema trivial**: depot + 1 lugar → debe resolver siempre
2. **Problema simple**: depot + 2 lugares con time windows amplios → debe resolver
3. **Problema restrictivo**: presupuesto bajo → debe dropear lugares apropiados
4. **Problema con time windows estrictos**: debe encontrar solución factible

---

## 🚀 **Próximos Pasos**

1. **Refactorizar transit callback** para usar solo travel time
2. **Corregir configuración de slack** en time dimension
3. **Invertir lógica de penalties**
4. **Ampliar time windows** para evitar infactibilidad
5. **Implementar tests graduales** (trivial → complejo)

---

## 🎯 **Conclusión**

El problema principal no es la arquitectura, sino los **detalles de implementación** que no siguen las mejores prácticas de OR-Tools:

- **Transit callback** debe ser puro (solo travel time)
- **Visit duration** va en el slack, no en el callback
- **Penalties** están invertidos (alto score debería ser bajo penalty para ser prioritario)
- **Time windows** demasiado restrictivos

Con estas correcciones, el solver debería funcionar de manera consistente y encontrar soluciones óptimas.
