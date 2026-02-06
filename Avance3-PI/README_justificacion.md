# FleetLogix - Data Warehouse (Avance 3)

## Descripcion del Proyecto

Este proyecto implementa un Data Warehouse en Snowflake para el sistema de logistica FleetLogix, utilizando un esquema estrella con una tabla de hechos (FACT_DELIVERIES) y 6 dimensiones.

## Arquitectura

### Esquema Estrella

```
                    DIM_DATE
                       |
    DIM_DRIVER --- FACT_DELIVERIES --- DIM_VEHICLE
                       |
    DIM_ROUTE  --- FACT_DELIVERIES --- DIM_CUSTOMER
                       |
                    DIM_TIME
```

### Tablas

| Tabla | Tipo | Descripcion |
|-------|------|-------------|
| FACT_DELIVERIES | Fact | Metricas de entregas |
| DIM_VEHICLE | Dimension | Vehiculos + metricas de mantenimiento |
| DIM_DRIVER | Dimension | Conductores |
| DIM_ROUTE | Dimension | Rutas |
| DIM_CUSTOMER | Dimension | Clientes |
| DIM_DATE | Dimension | Fechas |
| DIM_TIME | Dimension | Horas |

---

## Diferencia de Registros: PostgreSQL vs Snowflake

### Conteo de Registros (90 dias)

| Base de Datos | Registros | Descripcion |
|---------------|-----------|-------------|
| PostgreSQL    | 40,604    | Datos transaccionales (incluye incompletos) |
| Snowflake     | 40,170  | Data Warehouse (solo datos de calidad) |
| Filtrados     | 434       | Entregas de viajes sin arrival_datetime |

### Por que se filtran 434 registros?

El ETL filtra entregas cuyos viajes tienen `arrival_datetime = NULL`. Esto ocurre porque no se puede calcular la metrica `delivery_duration_minutes` (duracion del viaje) sin una hora de llegada.

### Origen de los NULL en arrival_datetime

Los viajes sin hora de llegada corresponden a:

| Status | Trips | % del Total | Razon del NULL |
|--------|-------|-------------|----------------|
| in_progress | 2,985 | 3% | Viajes en curso que aun no han llegado |
| cancelled | 988 (de 2,004) | ~1% | Viajes cancelados antes de llegar al destino |

### Justificacion del Diseno

1. **Viajes "in_progress" (3%)**: Representan viajes que estan actualmente en transito. En un sistema real, estos viajes eventualmente se completaran y tendran su hora de llegada. Es realista que en cualquier momento dado, aproximadamente 3% de los viajes esten en curso.

2. **Viajes "cancelled" con NULL (1%)**: Representan viajes que fueron cancelados antes de llegar a su destino (por clima, fallas mecanicas, solicitud del cliente, etc.). El 50% de los viajes cancelados si llegaron a algun punto antes de cancelarse, por eso tienen arrival_datetime.

3. **Filtro de Calidad en ETL**: Es una practica estandar en Data Warehousing cargar unicamente datos completos y de calidad. Las entregas de viajes incompletos no aportan valor analitico porque no se pueden calcular metricas de rendimiento.

### Distribucion de Status en Trips (100,000 total)

| Status | Cantidad | Porcentaje | arrival_datetime |
|--------|----------|------------|------------------|
| completed | 95,011 | 95% | Siempre tiene valor |
| in_progress | 2,985 | 3% | Siempre NULL |
| cancelled | 2,004 | 2% | 50% NULL, 50% con valor |

### Conclusion

La diferencia de 434 registros entre PostgreSQL y Snowflake es **intencional** y representa una decision de diseno de calidad de datos. Solo se migran al Data Warehouse las entregas de viajes completados o con datos suficientes para calcular metricas de rendimiento.

---

## Metricas Calculadas en el ETL

| Metrica | Formula | Descripcion |
|---------|---------|-------------|
| delivery_duration_minutes | arrival - departure | Tiempo real del viaje |
| delay_minutes | delivered - scheduled (si > 0) | Retraso vs lo programado |
| is_on_time | delivered <= scheduled | Entrega a tiempo |
| fuel_cost | fuel_consumed * precio_litro | Costo de combustible |
| total_cost | fuel_cost + toll_cost | Costo total |
| revenue | base + (peso * tarifa_kg) | Ingreso estimado |
| profit | revenue - total_cost | Ganancia |

---

## Configuracion del ETL

El ETL se configura mediante variables de entorno en `.env`:

```
DAYS_TO_LOAD=90           # Dias de datos a cargar
FUEL_PRICE_PER_LITER=280  # Precio combustible (DOP)
TOLL_COST_AVG=150         # Costo promedio peaje
BASE_REVENUE=20000        # Ingreso base por entrega
REVENUE_PER_KG=500        # Ingreso por kg
```

---

## Ejecucion

### Batch Processing (Programado 2:00 AM)

```bash
python A3-05_etl_pipeline_estudiantes.py
```

### Verificacion de Datos

```bash
python verificar_metricas.py
python verificar_coherencia_final.py
```

---

## Archivos del Proyecto

| Archivo | Descripcion |
|---------|-------------|
| A3-05_etl_pipeline_estudiantes.py | Pipeline ETL principal |
| verificar_metricas.py | Verifica metricas calculadas |
| verificar_coherencia_final.py | Verifica coherencia completa |
| .env | Variables de configuracion |

---

## Configuracion Nocturna (Batch Processing)

### Codigo de Programacion Automatica

```python
# Para programar ejecución diaria a las 2:00 AM, descomentar:
# schedule.every().day.at("02:00").do(job)
# while True:
#     schedule.run_pending()
#     time.sleep(60)
```

### Justificacion: Por que esta comentado en el codigo?

Este codigo esta **intencionalmente comentado** en `A3-05_etl_pipeline_estudiantes.py` por las siguientes razones:

#### 1. **Proposito Educativo y Demostrativo**
- Este es un proyecto academico para demostrar capacidades de ETL
- Se requiere ejecucion manual para observar el proceso en tiempo real durante presentaciones
- Permite validar cada paso del pipeline durante desarrollo y evaluacion

#### 2. **Control de Costos en Snowflake**
- Snowflake cobra por tiempo de warehouse activo (creditos por segundo)
- Un bucle `while True:` mantendria el proceso corriendo 24/7 innecesariamente
- Ejecucion manual permite controlar exactamente cuando se consumen creditos
- Evita costos inesperados en cuenta de prueba/estudiante

#### 3. **Flexibilidad de Pruebas y Debugging**
- Permite ejecutar el ETL bajo demanda para pruebas multiples
- Facilita debugging sin esperar al horario programado (2:00 AM)
- Posibilita recargar datos historicos varias veces durante desarrollo
- Ideal para experimentar con diferentes configuraciones

#### 4. **Evitar Consumo de Recursos del Sistema**
- El bucle infinito consumiria recursos de CPU y memoria constantemente
- En un ambiente de desarrollo/laptop esto es innecesario e ineficiente
- Solo en produccion empresarial se justifica un proceso daemon permanente

### Como se Usaria en Produccion Real

Si este sistema se desplegara en un ambiente productivo empresarial, se deberia:

1. **Descomentar las lineas del schedule** en el codigo Python
2. **Ejecutar como servicio del sistema operativo**:
   - Windows: Windows Service o Task Scheduler
   - Linux: systemd daemon o cron job
   - Cloud: AWS Lambda, Azure Functions, Google Cloud Functions, o Apache Airflow
3. **Implementar monitoreo y alertas** (email/Slack/PagerDuty si falla)
4. **Configurar logs centralizados** para auditoria de ejecuciones nocturnas
5. **Establecer retry logic** para reintentos automaticos en caso de fallas

### Ejecucion Manual Actual (Modo Educativo)

```bash
# Ejecutar ETL una sola vez
python A3-05_etl_pipeline_estudiantes.py
```

**Resultado**: El ETL carga automaticamente los ultimos 90 dias de datos desde PostgreSQL a Snowflake, calcula todas las metricas de negocio, enriquece dimensiones con datos de mantenimiento, y genera logs detallados en `etl_pipeline.log`.

**Ventajas del modo manual**: Control total del proceso, sin costos innecesarios, ideal para fines academicos, demostraciones y desarrollo. 