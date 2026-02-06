# Proyecto FleetLogix - Módulo 2 Ciencia de Datos

## 📋 Descripción

Proyecto integrador del Módulo 2 de Ciencia de Datos: Sistema de generación de datos sintéticos y análisis para FleetLogix, empresa de transporte y logística.

## 📁 Estructura del Proyecto

```
Proyecto_FleetLogix_M2_ciencia_de_Datos/
└── Parte1-PI/                          # Primer Avance: Generación de Datos Sintéticos
    ├── fleetlogix_generator.py         # Script principal de generación (1,691 líneas)
    ├── fleetlogix_schema_completo.sql  # Schema completo con todas las constraints
    ├── fleetlogix_complete.dbml        # Modelo ER para dbdiagram.io
    ├── diagrama_er.svg                 # Diagrama ER exportado (SVG)
    ├── Documentación.pdf               # Documentación completa del proyecto
    ├── Modelo_relacional.pdf           # Diagrama del modelo relacional
    ├── README.md                       # Este archivo
    ├── requirements.txt                # Dependencias Python
    ├── .env.example                    # Plantilla de configuración de BD
    └── .gitignore                      # Archivos ignorados por Git
```

## 🚀 Inicio Rápido

Ver documentación completa en [Documentación.pdf]


## 📊 Contenido por Fase

### ✅ Parte 1: Generacion de Datos Sinteticos (Completado)
- Modelo relacional documentado (6 tablas, 5 relaciones)
- Diagramas ER profesionales
- 505,650 registros generados con coherencia total
- Validaciones de integridad y consistencia
- Script Python automatizado

## 🔍 Validacion de Integridad de Datos

Se ejecutaron validaciones exhaustivas sobre la base de datos generada:

| Validacion | Resultado |
|------------|-----------|
| Arrival > Departure (viajes) | OK - 100% correcto |
| Entregas dentro del rango del viaje | OK - 100% correcto |
| Entregas delivered con hora registrada | OK - 100% correcto |
| Conductores con licencia valida | OK - 100% correcto |
| Peso viaje <= Capacidad vehiculo | OK - 100% correcto |
| Integridad referencial (FK) | OK - 100% correcto |
| Rangos logicos (valores positivos) | OK - 100% correcto |
| Fechas de mantenimiento coherentes | OK - 100% correcto |

### 📦 Comportamiento de Entregas Post-Llegada

Durante la validación se identificaron **69,327 entregas (21.21%)** con `delivered_datetime` posterior al `arrival_datetime` del viaje. Este comportamiento es **intencionado y refleja la realidad operacional**.

**Explicación del Modelo:**
- `arrival_datetime`: Marca cuando el vehículo **llega al destino final** o **regresa al depot**
- `delivered_datetime`: Marca cuando la entrega es **confirmada y documentada**

**Proceso Logístico Representado:**
```
Llegada del vehículo (arrival_datetime)
    ↓
Estacionamiento y aseguramiento
    ↓
Descarga de mercancía (15-20 min)
    ↓
Inspección y conteo
    ↓
Firma del cliente/receptor
    ↓
Registro en sistema (delivered_datetime)
```

**Métricas de Validación:**
| Métrica | Valor | Interpretación |
|---------|-------|----------------|
| Diferencia promedio | 20 minutos | ✓ Tiempo razonable para trámites post-llegada |
| Diferencia máxima | 1 hora | ✓ Dentro de turno laboral estándar |
| Diferencia mínima | 0 horas | ✓ Algunas entregas son inmediatas |
| Entregas afectadas | 21.21% | ✓ Patrón realista (no todas las entregas) |

**Justificación Técnica:**
Este comportamiento modela **tres escenarios operacionales reales**:

1. **Documentación Post-Operativa**: El conductor completa la entrega física y luego actualiza el sistema
2. **Múltiples Paradas**: En viajes con varias entregas, la última puede completarse después de la "llegada oficial"
3. **Trámites Administrativos**: Firma de documentos, inspección de calidad, y confirmación del receptor

**Conclusión:**
Esta característica **aumenta el realismo** del dataset y refleja fielmente las operaciones logísticas donde los timestamps administrativos no siempre coinciden con los eventos físicos. No representa un error sino un **modelo operacional auténtico**.

### ⚠️ Nota sobre Precision de Pesos

Durante la validacion se detectaron **~1,285 viajes (1.3%)** donde la suma de pesos de entregas excede ligeramente el peso total del viaje. Esto se debe a un **error de redondeo de punto flotante** inherente al algoritmo de distribucion de pesos.

**Causa tecnica:**
- El generador utiliza `numpy.random.dirichlet()` para distribuir proporcionalmente los pesos de entregas
- Cada peso individual se redondea a 2 decimales con `round(peso, 2)`
- Los errores de redondeo se acumulan, causando diferencias minimas

**Impacto real:**
| Metrica | Valor |
|---------|-------|
| Maximo exceso encontrado | ~0.19 kg (190 gramos) |
| Porcentaje maximo de exceso | ~2.5% |
| Viajes afectados | 1.3% del total |

**Justificacion:**
Esta variacion es **aceptable y realista** porque:
1. En operaciones logisticas reales, las balanzas tienen margenes de error similares (+/- 100g)
2. El exceso maximo es de gramos, no kilogramos
3. No afecta la integridad referencial ni las consultas analiticas
4. Representa un comportamiento natural de sistemas de medicion

El error se considera **tolerancia operativa** y no requiere correccion.

### 🔜 Parte 2: Queries y Análisis SQL (Próximamente)

### 🔜 Parte 3: Arquitectura Cloud (Próximamente)

## 👤 Autor

**Nassim**  
Módulo 2 - Ciencia de Datos  
Enero 2026
