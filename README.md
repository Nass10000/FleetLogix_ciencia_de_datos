# FleetLogix - Ciencia de Datos 📊🚚

Proyecto Integrador del Módulo 2 de Ciencia de Datos - Sistema completo de gestión, análisis y optimización de datos para empresa de transporte y logística.

[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=flat&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Snowflake](https://img.shields.io/badge/Snowflake-29B5E8?style=flat&logo=snowflake&logoColor=white)](https://www.snowflake.com/)
[![Python](https://img.shields.io/badge/Python-3.8+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)

---

## 📋 Descripción del Proyecto

**FleetLogix** es un sistema integral de gestión de datos para operaciones de logística y transporte, que abarca desde la generación de datos sintéticos coherentes hasta el análisis avanzado mediante Data Warehouse con esquema estrella en Snowflake.

El proyecto demuestra competencias completas en:
- 🗄️ **Modelado de Bases de Datos** (PostgreSQL)
- 🔍 **Análisis y Optimización SQL** (Índices, Query Tuning)
- 📊 **Data Warehousing** (Esquema Estrella, Snowflake)
- 🔄 **ETL Pipelines** (Python, Batch Processing)
- 📈 **Business Intelligence** (Métricas, KPIs)

---

## 🏗️ Arquitectura del Sistema

```
┌─────────────────────────────────────────────────────────────┐
│                     FleetLogix System                        │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  Avance 1: Generación de Datos Sintéticos                   │
│  ├─ PostgreSQL (6 tablas, 505K registros)                   │
│  ├─ Modelo Relacional normalizado (3NF)                     │
│  └─ Coherencia temporal y referencial 100%                  │
│                                                               │
│  Avance 2: Análisis y Optimización SQL                      │
│  ├─ 15 Queries de negocio (Básicas/Intermedias/Complejas)  │
│  ├─ 5 Índices estratégicos (Mejora hasta 99.8%)            │
│  └─ Análisis de performance con EXPLAIN ANALYZE             │
│                                                               │
│  Avance 3: Data Warehouse (Snowflake)                       │
│  ├─ Esquema Estrella (1 Fact + 6 Dimensions)               │
│  ├─ ETL Pipeline automatizado (Python)                      │
│  ├─ Métricas de negocio (costos, ingresos, rentabilidad)   │
│  └─ Batch Processing nocturno (2:00 AM)                     │
│                                                               │
│  Avance 4: [En desarrollo]                                  │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```

---

## 📂 Estructura del Repositorio

```
FleetLogix_ciencia_de_datos/
│
├── Avance1-PI/                         # 🗄️ Base de Datos Transaccional
│   ├── fleetlogix_generator.py         # Generador de datos sintéticos (1,691 líneas)
│   ├── fleetlogix_schema_completo.sql  # Schema completo con constraints
│   ├── diagrama_er.svg                 # Diagrama Entidad-Relación
│   ├── Documentación.pdf               # Documentación completa del modelo
│   ├── Modelo_relacional.pdf           # Diagrama del modelo relacional
│   ├── README_justificacion.md         # Justificación y validaciones
│   └── .env.example                    # Template de configuración
│
├── Avance2-PI/                         # 🔍 Análisis y Optimización SQL
│   ├── 02_queries_analysis.sql         # 15 queries de análisis de negocio
│   ├── 03_optimization_indexes.sql     # 5 índices estratégicos
│   └── Manual_Consultas_SQL.md         # Análisis completo con benchmarks
│
├── Avance3-PI/                         # 📊 Data Warehouse ETL
│   ├── 04_dimensional_model.sql        # Esquema estrella (Snowflake)
│   ├── A3-05_etl_pipeline_estudiantes.py  # Pipeline ETL completo
│   └── README_justificacion.md         # Arquitectura y decisiones de diseño
│
├── Avance4-PI/                         # 🚧 [En desarrollo]
│
├── .gitignore                          # Exclusión de .env y logs
└── README.md                           # Este archivo
```

---

## 📊 Modelo de Datos

### Base de Datos Transaccional (PostgreSQL)

**6 Tablas Principales:**

```
vehicles (200) ──┐
                 ├─> trips (100,000) ──> deliveries (405,000)
drivers (500) ───┘                 │
                                   └─> routes (300)
customers (150) ────────────────────┘
```

| Tabla | Registros | Descripción |
|-------|-----------|-------------|
| **vehicles** | 200 | Flota de vehículos (Van, Truck, Semi-truck) |
| **drivers** | 500 | Conductores con licencias válidas |
| **routes** | 300 | Rutas entre ciudades (origen-destino) |
| **customers** | 150 | Clientes corporativos |
| **trips** | 100,000 | Viajes realizados (completed, in_progress, cancelled) |
| **deliveries** | 405,000 | Entregas individuales por viaje |
| **TOTAL** | **505,650** | Registros con coherencia 100% |

### Data Warehouse (Snowflake)

**Esquema Estrella:**

```
           DIM_DATE
              |
DIM_DRIVER ─ FACT_DELIVERIES ─ DIM_VEHICLE
              |
DIM_ROUTE ── FACT_DELIVERIES ── DIM_CUSTOMER
              |
           DIM_TIME
```

**Fact Table:** FACT_DELIVERIES (40,170 registros)  
**Dimensions:** 6 tablas dimensionales enriquecidas  
**Métricas:** 10+ KPIs calculados (costos, ingresos, rentabilidad, delays)

---

## 🚀 Guía de Uso Rápido

### Pre-requisitos

- PostgreSQL 12+
- Snowflake Account (Trial disponible)
- Python 3.8+
- Git

### Instalación

```bash
# Clonar el repositorio
git clone https://github.com/Nass10000/FleetLogix_ciencia_de_datos.git
cd FleetLogix_ciencia_de_datos

# Instalar dependencias Python
pip install -r requirements.txt
```

### Configuración

Cada avance requiere un archivo `.env` (usar `.env.example` como plantilla):

**Avance 1 - PostgreSQL:**
```bash
cd Avance1-PI
cp .env.example .env
# Editar .env con credenciales de PostgreSQL
```

**Avance 3 - Snowflake:**
```bash
cd Avance3-PI
cp .env.example .env
# Editar .env con credenciales de Snowflake
```

### Ejecución

**1️⃣ Generar Base de Datos Transaccional:**
```bash
cd Avance1-PI
python fleetlogix_generator.py
```

**2️⃣ Ejecutar Análisis SQL:**
```bash
cd Avance2-PI
psql -U usuario -d fleetlogix -f 02_queries_analysis.sql
psql -U usuario -d fleetlogix -f 03_optimization_indexes.sql
```

**3️⃣ Ejecutar ETL a Data Warehouse:**
```bash
cd Avance3-PI
python A3-05_etl_pipeline_estudiantes.py
```

---

## 📈 Resultados Destacados

### Optimización SQL (Avance 2)

| Query | Mejora | Antes | Después |
|-------|--------|-------|---------|
| Entregas por conductor | **99.8%** ⚡ | 158.8 ms | 0.3 ms |
| Viajes activos | **99.7%** ⚡ | 35.5 ms | 0.1 ms |
| Top rutas por ingresos | **99.6%** ⚡ | 242.4 ms | 0.9 ms |

**5 Índices Estratégicos Implementados:**
- `idx_trips_status_departure_id` (Queries de viajes activos)
- `idx_deliveries_trip_id` (Análisis por viaje)
- `idx_deliveries_customer_id` (Análisis por cliente)
- `idx_trips_driver_id` (Performance de conductores)
- `idx_trips_vehicle_id` (Utilización de vehículos)

### Data Warehouse (Avance 3)

**ETL Pipeline:**
- ✅ 40,170 entregas cargadas (90 días de datos)
- ✅ 434 registros filtrados por calidad (trips sin arrival_datetime)
- ✅ 10+ métricas calculadas (profit, delay, costs, revenue)
- ✅ 6 dimensiones enriquecidas
- ✅ Logs detallados y auditoría completa

**Métricas de Negocio Calculadas:**
- `delivery_duration_minutes` (tiempo real del viaje)
- `delay_minutes` (retraso vs programado)
- `is_on_time` (entrega puntual)
- `fuel_cost` (costo de combustible)
- `total_cost` (costo total operativo)
- `revenue` (ingreso estimado)
- `profit` (rentabilidad por entrega)

---

## 🛠️ Tecnologías Utilizadas

| Categoría | Tecnologías |
|-----------|-------------|
| **Bases de Datos** | PostgreSQL 14, Snowflake |
| **Lenguajes** | Python 3.8+, SQL |
| **Librerías Python** | psycopg2, snowflake-connector, Faker, python-dotenv, schedule |
| **Herramientas** | Git, dbdiagram.io, pgAdmin, SnowSQL |
| **Conceptos** | ETL, Data Warehousing, Star Schema, Query Optimization, Batch Processing |

---

## 📖 Documentación Adicional

- **Avance 1:** Ver [Avance1-PI/README_justificacion.md](Avance1-PI/README_justificacion.md) y `Documentación.pdf`
- **Avance 2:** Ver [Avance2-PI/Manual_Consultas_SQL.md](Avance2-PI/Manual_Consultas_SQL.md)
- **Avance 3:** Ver [Avance3-PI/README_justificacion.md](Avance3-PI/README_justificacion.md)

---

## 👤 Autor

**Nassim**  
📧 Contacto: [GitHub](https://github.com/Nass10000)

---

## 📄 Licencia

Este proyecto es parte de un trabajo académico del Módulo 2 de Ciencia de Datos.

---

## 🎯 Estado del Proyecto

- ✅ **Avance 1:** Completado (Generación de datos sintéticos)
- ✅ **Avance 2:** Completado (Análisis y optimización SQL)
- ✅ **Avance 3:** Completado (Data Warehouse ETL)
- 🚧 **Avance 4:** En desarrollo

---

## 🙏 Agradecimientos

Proyecto desarrollado como parte del Módulo 2 de Ciencia de Datos, demostrando competencias integrales en:
- Modelado y diseño de bases de datos
- Optimización de queries y análisis de performance
- Arquitectura de Data Warehouses
- Desarrollo de pipelines ETL
- Business Intelligence y métricas de negocio

**Última actualización:** Febrero 2026
