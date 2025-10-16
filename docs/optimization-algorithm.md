TSP with Time Windows + Dropped Visits + Capacity Constraints

Más específicamente:

## **"Selective TSP with Time Windows and Budget Constraints"**

---

## 📐 Definición Formal del Problema

### **Nombre Técnico:**

**"Prize-Collecting TSP with Time Windows"** (PC-TSP-TW)

También conocido como:
- **Orienteering Problem with Time Windows** (OPTW)
- **Team Orienteering Problem** (TOP) - variante con un vehículo

### **Características:**

| Característica | Nuestro Caso |
|----------------|--------------|
| **Tipo base** | TSP |
| **Vehículos** | 1 (single vehicle) |
| **Visitar todos** | ❌ No - solo subconjunto |
| **Selección** | Basada en "premio" (score) |
| **Time Windows** | ✅ Sí - globales y locales |
| **Capacidad** | ✅ Sí - presupuesto |
| **Objetivo** | Maximizar premio total (score) - Minimizar tiempo de viaje |

---

## 🔢 Formulación Matemática

### **Variables de Decisión:**

1. **`visited[i]`** ∈ {0,1}
   - 1 si visitamos el lugar i
   - 0 si no lo visitamos

2. **`x[i][j]`** ∈ {0,1}
   - 1 si viajamos directamente de i a j
   - 0 si no

3. **`arrival_time[i]`** ∈ ℝ
   - Tiempo de llegada al lugar i

4. **`departure_time[i]`** ∈ ℝ
   - Tiempo de salida del lugar i

### **Función Objetivo:**
```
Maximize: Σ(score[i] × visited[i]) - α × Σ(travel_time[i][j] × x[i][j])

Donde:
- score[i] = puntuación del lugar i (0-100)
- α = factor de penalización de tiempo de viaje (ej: 0.5)
```

**Interpretación:**
- Queremos maximizar la suma de scores de lugares visitados
- Pero penalizamos el tiempo total de viaje
- Balance entre calidad y eficiencia

### **Restricciones Principales:**

#### **1. Número de lugares a visitar:**
```
Σ(visited[i]) = 5  (para i = 1...50)
```

#### **2. Conservación de flujo:**
```
Para cada i donde visited[i] = 1:
Σ(x[j][i]) = 1  (una entrada)
Σ(x[i][k]) = 1  (una salida)
```

#### **3. Inicio y fin en origen:**
```
Σ(x[0][j]) = 1  (salir del origen)
Σ(x[i][0]) = 1  (regresar al origen)
```

#### **4. Time Windows (Global):**
```
Para cada i donde visited[i] = 1:
arrival_time[i] ≥ start_time_global
departure_time[i] ≤ end_time_global
```

#### **5. Time Windows (Local):**
```
Para cada i con horarios:
arrival_time[i] ≥ opening_time[i]
departure_time[i] ≤ closing_time[i]
```

#### **6. Secuencia temporal:**
```
Para cada x[i][j] = 1:
arrival_time[j] ≥ departure_time[i] + travel_time[i][j]
```

#### **7. Duración de visita:**
```
departure_time[i] = arrival_time[i] + visit_duration[i]
```

#### **8. Restricción de presupuesto:**
```
Σ(cost[i] × visited[i]) ≤ budget_total
```

#### **9. Eliminación de subtours:**
```
Usar variables auxiliares u[i] para posición en ruta
```

---

## 🛠️ Implementación en OR-Tools

### **Approach Recomendado:**

**Usar: CP-SAT Solver (Constraint Programming)**

**Por qué CP-SAT y no otros:**

| Solver | Ventaja | Desventaja | ¿Usar? |
|--------|---------|------------|--------|
| **CP-SAT** | ✅ Maneja well restricciones complejas<br>✅ Bueno con time windows<br>✅ Variables binarias e enteras | ⚠️ No es el más rápido para TSP puro | **✅ SÍ** |
| **Routing** | ✅ Optimizado para VRP/TSP<br>✅ Muy rápido | ❌ Menos flexible con "dropped visits"<br>❌ Más difícil agregar restricciones custom | ❌ No |
| **Linear Programming** | ✅ Muy rápido para problemas grandes | ❌ No maneja bien variables binarias<br>❌ Difícil modelar time windows | ❌ No |

**Conclusión:** CP-SAT es la mejor opción porque:
- Maneja naturalmente la selección de subconjuntos (dropped visits)
- Excelente con time windows
- Permite agregar restricciones complejas fácilmente
- Sintaxis relativamente simple

---

## 📊 Complejidad del Problema

### **Clase de Complejidad:**

**NP-Hard** (como TSP, pero más complejo)

**Por qué es difícil:**
- Tenemos que SELECCIONAR qué lugares visitar (combinatorio)
- Y ORDENAR los seleccionados (permutaciones)
- Con restricciones complejas (time windows)

**Número de soluciones posibles:**

Seleccionar 5 de 50: C(50,5) = 2,118,760 combinaciones
Ordenar 5 lugares: 5! = 120 permutaciones
Total: 2,118,760 × 120 = 254,251,200 posibles soluciones

Y eso sin considerar las restricciones de tiempo...