
-- ----------------------------------------------------------------------------
-- QUERY 1: Contar vehículos por tipo

-- ----------------------------------------------------------------------------

EXPLAIN ANALYZE
SELECT 
    vehicle_type,
    COUNT(*) AS cantidad,
    ROUND(AVG(capacity_kg), 2) AS capacidad_promedio
FROM vehicles
GROUP BY vehicle_type
ORDER BY cantidad DESC;

-- ----------------------------------------------------------------------------
-- QUERY 2: Conductores con licencia próxima a vencer (30 días)
-- ----------------------------------------------------------------------------


EXPLAIN ANALYZE
SELECT 
    employee_code,
    first_name || ' ' || last_name AS nombre_completo,
    license_number,
    license_expiry,
    (license_expiry - CURRENT_DATE) AS dias_restantes
FROM drivers
WHERE license_expiry BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '30 days'
  AND status = 'active'
ORDER BY license_expiry;

-- ----------------------------------------------------------------------------
-- QUERY 3: Total de viajes por estado
-- ----------------------------------------------------------------------------


EXPLAIN ANALYZE
SELECT 
    status AS estado_viaje,
    COUNT(*) AS cantidad,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS porcentaje
FROM trips
GROUP BY status
ORDER BY cantidad DESC;



-- ----------------------------------------------------------------------------
-- QUERY 4: Total de entregas por ciudad (últimos 60 días)
-- ----------------------------------------------------------------------------


EXPLAIN ANALYZE
SELECT 
    r.origin_city AS ciudad,
    COUNT(d.delivery_id) AS total_entregas,
    COUNT(CASE WHEN d.delivery_status = 'delivered' THEN 1 END) AS entregas_completadas,
    COUNT(CASE WHEN d.delivery_status = 'failed' THEN 1 END) AS entregas_fallidas,
    ROUND(COUNT(CASE WHEN d.delivery_status = 'delivered' THEN 1 END)::decimal / 
          NULLIF(COUNT(*), 0) * 100, 2) AS tasa_exito
FROM deliveries d
INNER JOIN trips t ON d.trip_id = t.trip_id
INNER JOIN routes r ON t.route_id = r.route_id
WHERE d.scheduled_datetime >= CURRENT_DATE - INTERVAL '60 days'
GROUP BY r.origin_city
ORDER BY total_entregas DESC;

-- ----------------------------------------------------------------------------
-- QUERY 5: Conductores activos y carga de trabajo
-- ----------------------------------------------------------------------------

EXPLAIN ANALYZE
SELECT 
    d.employee_code,
    d.first_name || ' ' || d.last_name AS nombre_conductor,
    d.status,
    COUNT(t.trip_id) AS total_viajes,
    COUNT(CASE WHEN t.status = 'completed' THEN 1 END) AS viajes_completados,
    COUNT(CASE WHEN t.status = 'cancelled' THEN 1 END) AS viajes_cancelados,
    ROUND(AVG(t.fuel_consumed_liters), 2) AS promedio_combustible
FROM drivers d
LEFT JOIN trips t ON d.driver_id = t.driver_id
WHERE d.status = 'active'
GROUP BY d.driver_id, d.employee_code, d.first_name, d.last_name, d.status
ORDER BY total_viajes DESC;

-- ----------------------------------------------------------------------------
-- QUERY 7: Rutas con mayor consumo de combustible
-- ----------------------------------------------------------------------------
-----------------------------------------------------------------

EXPLAIN ANALYZE
SELECT 
    r.route_code,
    r.origin_city,
    r.destination_city,
    r.distance_km,
    COUNT(t.trip_id) AS total_viajes,
    ROUND(SUM(t.fuel_consumed_liters)::numeric, 2) AS combustible_total,
    ROUND((SUM(t.fuel_consumed_liters) / NULLIF(SUM(r.distance_km), 0) * 100)::numeric, 2) AS litros_por_100km
FROM routes r
INNER JOIN trips t ON r.route_id = t.route_id
WHERE t.status = 'completed'
GROUP BY r.route_id, r.route_code, r.origin_city, r.destination_city, r.distance_km
HAVING SUM(t.fuel_consumed_liters) > 100
ORDER BY combustible_total DESC
LIMIT 10;


-- ----------------------------------------------------------------------------
-- QUERY 9: Costo de mantenimiento por kilómetro (usando CTEs)
-- ----------------------------------------------------------------------------


EXPLAIN ANALYZE
WITH costo_por_vehiculo AS (
    SELECT 
        v.vehicle_id,
        v.license_plate,
        v.vehicle_type,
        v.fuel_type,
        SUM(m.cost) AS costo_total_mantenimiento,
        COUNT(m.maintenance_id) AS total_mantenimientos
    FROM vehicles v
    INNER JOIN maintenance m ON v.vehicle_id = m.vehicle_id
    GROUP BY v.vehicle_id, v.license_plate, v.vehicle_type, v.fuel_type
),
km_por_vehiculo AS (
    SELECT 
        v.vehicle_id,
        SUM(r.distance_km) AS km_totales
    FROM vehicles v
    INNER JOIN trips t ON v.vehicle_id = t.vehicle_id
    INNER JOIN routes r ON t.route_id = r.route_id
    WHERE t.status = 'completed'
    GROUP BY v.vehicle_id
)
SELECT 
    cpv.license_plate,
    cpv.vehicle_type,
    cpv.fuel_type,
    cpv.costo_total_mantenimiento,
    cpv.total_mantenimientos,
    kpv.km_totales,
    CASE WHEN kpv.km_totales > 0 
         THEN ROUND((cpv.costo_total_mantenimiento / kpv.km_totales)::numeric, 4) 
         ELSE NULL 
    END AS costo_por_km,
    CASE WHEN kpv.km_totales > 0 
         THEN ROUND((cpv.costo_total_mantenimiento / kpv.km_totales * 1000)::numeric, 2) 
         ELSE NULL 
    END AS costo_por_1000km
FROM costo_por_vehiculo cpv
LEFT JOIN km_por_vehiculo kpv ON cpv.vehicle_id = kpv.vehicle_id
ORDER BY costo_por_km DESC NULLS LAST
LIMIT 20;

-- ----------------------------------------------------------------------------
-- QUERY 10: Ranking de conductores por eficiencia (usando RANK Window Function)
-- ----------------------------------------------------------------------------


EXPLAIN ANALYZE
WITH metricas_conductor AS (
    SELECT 
        d.driver_id,
        d.employee_code,
        d.first_name || ' ' || d.last_name AS nombre_completo,
        COUNT(t.trip_id) AS total_viajes,
        COUNT(CASE WHEN t.status = 'completed' THEN 1 END) AS viajes_completados,
        COUNT(CASE WHEN t.status = 'cancelled' THEN 1 END) AS viajes_cancelados,
        COALESCE(SUM(t.fuel_consumed_liters), 0) AS combustible_total,
        COALESCE(SUM(r.distance_km), 0) AS km_totales
    FROM drivers d
    LEFT JOIN trips t ON d.driver_id = t.driver_id
    LEFT JOIN routes r ON t.route_id = r.route_id
    WHERE d.status = 'active'
    GROUP BY d.driver_id, d.employee_code, d.first_name, d.last_name
)
SELECT 
    employee_code,
    nombre_completo,
    total_viajes,
    viajes_completados,
    viajes_cancelados,
    CASE WHEN total_viajes > 0 
         THEN ROUND((viajes_completados::decimal / total_viajes * 100), 2) 
         ELSE 0 
    END AS porcentaje_completados,
    combustible_total,
    km_totales,
    CASE WHEN km_totales > 0 
         THEN ROUND((combustible_total / km_totales * 100)::numeric, 2) 
         ELSE NULL 
    END AS litros_por_100km,
    RANK() OVER (ORDER BY viajes_completados DESC) AS ranking_viajes,
    RANK() OVER (ORDER BY CASE WHEN km_totales > 0 THEN combustible_total / km_totales ELSE 999 END ASC) AS ranking_eficiencia
FROM metricas_conductor
ORDER BY ranking_eficiencia, ranking_viajes
LIMIT 20;

