-- =====================================================
-- FLEETLOGIX - DATA WAREHOUSE DIMENSIONAL MODEL
-- Modelo estrella para análisis en Snowflake
-- =====================================================
-- Autor: Nassim
-- Fecha: Enero 2026
-- Descripción: Modelo dimensional para análisis de entregas
-- =====================================================

-- Crear warehouse y database en Snowflake
USE ROLE ACCOUNTADMIN;
CREATE WAREHOUSE IF NOT EXISTS FLEETLOGIX_WH WITH WAREHOUSE_SIZE = 'XSMALL' AUTO_SUSPEND = 60;
CREATE DATABASE IF NOT EXISTS FLEETLOGIX_DW;
USE DATABASE FLEETLOGIX_DW;
CREATE SCHEMA IF NOT EXISTS ANALYTICS;
USE SCHEMA ANALYTICS;

-- =====================================================
-- DIMENSIONES
-- =====================================================

-- Dimensión Fecha
CREATE OR REPLACE TABLE dim_date (
    date_key INT PRIMARY KEY,
    full_date DATE NOT NULL,
    day_of_week INT,
    day_name VARCHAR(10),
    day_of_month INT,
    day_of_year INT,
    week_of_year INT,
    month_num INT,
    month_name VARCHAR(10),
    quarter INT,
    year INT,
    is_weekend BOOLEAN,
    is_holiday BOOLEAN,
    holiday_name VARCHAR(50),
    fiscal_quarter INT,
    fiscal_year INT
);

-- Dimensión Tiempo (para análisis por hora)
CREATE OR REPLACE TABLE dim_time (
    time_key INT PRIMARY KEY,
    hour INT,
    minute INT,
    second INT,
    time_of_day VARCHAR(20),
    is_peak_hour BOOLEAN
);

-- Dimensión Vehículo
CREATE OR REPLACE TABLE dim_vehicle (
    vehicle_key INT AUTOINCREMENT PRIMARY KEY,
    vehicle_id INT NOT NULL,
    plate_number VARCHAR(20),
    vehicle_type VARCHAR(50),
    brand VARCHAR(50),
    model VARCHAR(50),
    year INT,
    capacity_kg FLOAT,
    fuel_type VARCHAR(20),
    status VARCHAR(20),
    -- Métricas de mantenimiento (calculadas desde tabla maintenance en PostgreSQL)
    total_maintenances INT DEFAULT 0 COMMENT 'Cantidad total de mantenimientos realizados',
    total_maintenance_cost DECIMAL(10,2) DEFAULT 0.00 COMMENT 'Costo total acumulado de mantenimientos',
    avg_maintenance_cost DECIMAL(10,2) DEFAULT 0.00 COMMENT 'Costo promedio por mantenimiento',
    last_maintenance_date DATE COMMENT 'Fecha del último mantenimiento realizado',
    days_since_last_maintenance INT COMMENT 'Días desde el último mantenimiento',
    effective_date DATE NOT NULL,
    expiry_date DATE,
    is_current BOOLEAN DEFAULT TRUE
);

-- Dimensión Conductor
CREATE OR REPLACE TABLE dim_driver (
    driver_key INT AUTOINCREMENT PRIMARY KEY,
    driver_id INT NOT NULL,
    driver_name VARCHAR(100),
    license_number VARCHAR(50),
    hire_date DATE,
    experience_years INT,
    rating FLOAT,
    status VARCHAR(20),
    effective_date DATE NOT NULL,
    expiry_date DATE,
    is_current BOOLEAN DEFAULT TRUE
);

-- Dimensión Cliente
CREATE OR REPLACE TABLE dim_customer (
    customer_key INT AUTOINCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    customer_name VARCHAR(100),
    customer_type VARCHAR(50),
    city VARCHAR(50),
    region VARCHAR(50),
    address VARCHAR(200),
    phone VARCHAR(20),
    email VARCHAR(100),
    segment VARCHAR(50),
    effective_date DATE NOT NULL,
    expiry_date DATE,
    is_current BOOLEAN DEFAULT TRUE
);

-- Dimensión Ruta
CREATE OR REPLACE TABLE dim_route (
    route_key INT AUTOINCREMENT PRIMARY KEY,
    route_id INT NOT NULL,
    origin_city VARCHAR(50),
    destination_city VARCHAR(50),
    distance_km FLOAT,
    estimated_time_hours FLOAT,
    route_type VARCHAR(50),
    region VARCHAR(50),
    effective_date DATE NOT NULL,
    expiry_date DATE,
    is_current BOOLEAN DEFAULT TRUE
);

-- =====================================================
-- TABLA DE HECHOS
-- =====================================================

CREATE OR REPLACE TABLE fact_deliveries (
    delivery_key INT AUTOINCREMENT PRIMARY KEY,
    delivery_id INT NOT NULL,
    date_key INT NOT NULL,
    time_key INT NOT NULL,
    vehicle_key INT NOT NULL,
    driver_key INT NOT NULL,
    route_key INT NOT NULL,
    customer_key INT NOT NULL,
    
    -- Métricas
    delivery_duration_minutes FLOAT,
    distance_km FLOAT,
    fuel_consumption_liters FLOAT,
    delivery_cost_usd FLOAT,
    revenue_usd FLOAT,
    
    -- Indicadores
    is_on_time BOOLEAN,
    delay_minutes FLOAT,
    delivery_status VARCHAR(20),
    satisfaction_score FLOAT,
    
    -- Auditoría
    batch_id INT,
    load_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Relaciones
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key),
    FOREIGN KEY (time_key) REFERENCES dim_time(time_key),
    FOREIGN KEY (vehicle_key) REFERENCES dim_vehicle(vehicle_key),
    FOREIGN KEY (driver_key) REFERENCES dim_driver(driver_key),
    FOREIGN KEY (route_key) REFERENCES dim_route(route_key),
    FOREIGN KEY (customer_key) REFERENCES dim_customer(customer_key)
);

-- =====================================================
-- HABILITAR TIME TRAVEL (20 días)
-- =====================================================
-- Nota: Se configura a 20 días según requerimientos del proyecto
-- Permite consultar datos históricos y recuperar cambios

ALTER TABLE fact_deliveries SET DATA_RETENTION_TIME_IN_DAYS = 20;
ALTER TABLE dim_date SET DATA_RETENTION_TIME_IN_DAYS = 20;
ALTER TABLE dim_vehicle SET DATA_RETENTION_TIME_IN_DAYS = 20;
ALTER TABLE dim_driver SET DATA_RETENTION_TIME_IN_DAYS = 20;
ALTER TABLE dim_route SET DATA_RETENTION_TIME_IN_DAYS = 20;
ALTER TABLE dim_customer SET DATA_RETENTION_TIME_IN_DAYS = 20;
ALTER TABLE dim_time SET DATA_RETENTION_TIME_IN_DAYS = 20;

-- =====================================================
-- VISTAS SEGURAS PARA ANÁLISIS
-- =====================================================

-- Vista para análisis operativo
CREATE OR REPLACE SECURE VIEW vw_delivery_performance AS
SELECT 
    d.full_date,
    t.hour,
    v.vehicle_type,
    dr.driver_name,
    r.origin_city,
    r.destination_city,
    c.customer_name,
    f.delivery_duration_minutes,
    f.distance_km,
    f.delivery_cost_usd,
    f.revenue_usd,
    f.is_on_time,
    f.delay_minutes,
    f.satisfaction_score
FROM fact_deliveries f
JOIN dim_date d ON f.date_key = d.date_key
JOIN dim_time t ON f.time_key = t.time_key
JOIN dim_vehicle v ON f.vehicle_key = v.vehicle_key
JOIN dim_driver dr ON f.driver_key = dr.driver_key
JOIN dim_route r ON f.route_key = r.route_key
JOIN dim_customer c ON f.customer_key = c.customer_key;

-- Vista para análisis financiero
CREATE OR REPLACE SECURE VIEW vw_financial_summary AS
SELECT 
    d.year,
    d.month_name,
    r.region,
    SUM(f.revenue_usd) as total_revenue,
    SUM(f.delivery_cost_usd) as total_cost,
    SUM(f.revenue_usd - f.delivery_cost_usd) as profit,
    AVG(f.satisfaction_score) as avg_satisfaction
FROM fact_deliveries f
JOIN dim_date d ON f.date_key = d.date_key
JOIN dim_route r ON f.route_key = r.route_key
GROUP BY d.year, d.month_name, r.region;

-- =====================================================
-- ROLES Y PERMISOS
-- =====================================================

-- Crear roles para diferentes tipos de usuarios
CREATE ROLE IF NOT EXISTS OPERATIONS_ANALYST;
CREATE ROLE IF NOT EXISTS SALES_ANALYST;

-- Conceder permisos a roles
GRANT USAGE ON WAREHOUSE FLEETLOGIX_WH TO ROLE OPERATIONS_ANALYST;
GRANT USAGE ON DATABASE FLEETLOGIX_DW TO ROLE OPERATIONS_ANALYST;
GRANT USAGE ON SCHEMA FLEETLOGIX_DW.ANALYTICS TO ROLE OPERATIONS_ANALYST;
GRANT SELECT ON ALL TABLES IN SCHEMA FLEETLOGIX_DW.ANALYTICS TO ROLE OPERATIONS_ANALYST;
GRANT SELECT ON ALL VIEWS IN SCHEMA FLEETLOGIX_DW.ANALYTICS TO ROLE OPERATIONS_ANALYST;

GRANT USAGE ON WAREHOUSE FLEETLOGIX_WH TO ROLE SALES_ANALYST;
GRANT USAGE ON DATABASE FLEETLOGIX_DW TO ROLE SALES_ANALYST;
GRANT USAGE ON SCHEMA FLEETLOGIX_DW.ANALYTICS TO ROLE SALES_ANALYST;
GRANT SELECT ON VIEW vw_financial_summary TO ROLE SALES_ANALYST;
