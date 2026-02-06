"""
FleetLogix - Pipeline ETL Automático
Extrae de PostgreSQL, Transforma y Carga en Snowflake
Ejecución diaria automatizada
"""

import psycopg2
import snowflake.connector
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
import schedule
import time
import json
from typing import Dict, List, Tuple
from dotenv import load_dotenv
import os

# Cargar variables de entorno
load_dotenv()

# Configuración de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('etl_pipeline.log'),
        logging.StreamHandler()
    ]
)

# Configuración desde variables de entorno
POSTGRES_CONFIG = {
    'host': os.getenv('POSTGRES_HOST', 'localhost'),
    'database': os.getenv('POSTGRES_DATABASE', 'fleetlogix'),
    'user': os.getenv('POSTGRES_USER', 'postgres'),
    'password': os.getenv('POSTGRES_PASSWORD'),
    'port': int(os.getenv('POSTGRES_PORT', 5432))
}

SNOWFLAKE_CONFIG = {
    'user': os.getenv('SNOWFLAKE_USER'),
    'password': os.getenv('SNOWFLAKE_PASSWORD'),
    'account': os.getenv('SNOWFLAKE_ACCOUNT'),
    'warehouse': os.getenv('SNOWFLAKE_WAREHOUSE'),
    'database': os.getenv('SNOWFLAKE_DATABASE'),
    'schema': os.getenv('SNOWFLAKE_SCHEMA')
}

# Configuración ETL desde .env
DAYS_TO_LOAD = int(os.getenv('DAYS_TO_LOAD', 7))
FUEL_PRICE = float(os.getenv('FUEL_PRICE_PER_LITER', 280))  # Pesos dominicanos por litro
TOLL_COST_AVG = float(os.getenv('TOLL_COST_AVG', 150))  # Promedio de peajes
BASE_REVENUE = float(os.getenv('BASE_REVENUE', 20000))  # Revenue base por entrega
REVENUE_PER_KG = float(os.getenv('REVENUE_PER_KG', 500))  # Revenue adicional por kg

class FleetLogixETL:
    def __init__(self):
        self.pg_conn = None
        self.sf_conn = None
        self.batch_id = int(datetime.now().timestamp())
        self.metrics = {
            'records_extracted': 0,
            'records_transformed': 0,
            'records_loaded': 0,
            'errors': 0
        }
    
    def connect_databases(self):
        """Establecer conexiones con PostgreSQL y Snowflake"""
        try:
            # PostgreSQL
            self.pg_conn = psycopg2.connect(**POSTGRES_CONFIG)
            logging.info("Conectado a PostgreSQL")
            
            # Snowflake
            self.sf_conn = snowflake.connector.connect(**SNOWFLAKE_CONFIG)
            logging.info("Conectado a Snowflake")
            
            return True
        except Exception as e:
            logging.error(f"Error en conexion: {e}")
            return False
    
    def extract_maintenance_metrics(self) -> pd.DataFrame:
        """Extraer métricas de mantenimiento por vehículo desde PostgreSQL"""
        logging.info("Extrayendo métricas de mantenimiento...")
        
        query = """
        SELECT 
            vehicle_id,
            COUNT(*) as total_maintenances,
            COALESCE(SUM(cost), 0) as total_maintenance_cost,
            COALESCE(AVG(cost), 0) as avg_maintenance_cost,
            MAX(maintenance_date) as last_maintenance_date,
            CURRENT_DATE - MAX(maintenance_date) as days_since_last_maintenance
        FROM maintenance
        GROUP BY vehicle_id
        """
        
        try:
            df = pd.read_sql(query, self.pg_conn)
            logging.info(f"Métricas de mantenimiento extraídas para {len(df)} vehículos")
            return df
        except Exception as e:
            logging.error(f"Error extrayendo métricas de mantenimiento: {e}")
            return pd.DataFrame()
    
    def extract_daily_data(self) -> pd.DataFrame:
        """Extraer datos del día anterior de PostgreSQL"""
        logging.info("Iniciando extraccion de datos...")
        
        query = """
        SELECT 
            d.delivery_id,
            d.trip_id,
            d.tracking_number,
            d.customer_name,
            d.delivery_address,
            d.package_weight_kg,
            d.scheduled_datetime,
            d.delivered_datetime,
            d.delivery_status,
            d.recipient_signature,
            t.vehicle_id,
            t.driver_id,
            t.route_id,
            t.departure_datetime,
            t.arrival_datetime,
            t.fuel_consumed_liters,
            t.status AS trip_status,
            r.origin_city,
            r.destination_city,
            r.distance_km,
            r.estimated_duration_hours,
            r.toll_cost,
            r.route_code,
            v.license_plate,
            v.vehicle_type,
            v.capacity_kg,
            v.fuel_type,
            dr.first_name AS driver_first_name,
            dr.last_name AS driver_last_name,
            dr.license_number
        FROM deliveries d
        INNER JOIN trips t ON d.trip_id = t.trip_id
        INNER JOIN routes r ON t.route_id = r.route_id
        INNER JOIN vehicles v ON t.vehicle_id = v.vehicle_id
        INNER JOIN drivers dr ON t.driver_id = dr.driver_id
        WHERE d.delivered_datetime >= (SELECT MAX(delivered_datetime) FROM deliveries WHERE delivery_status = 'delivered') - INTERVAL '90 days'
        AND d.delivery_status = 'delivered'
        AND d.delivered_datetime IS NOT NULL
        AND d.scheduled_datetime IS NOT NULL
        """
        
        try:
            df = pd.read_sql(query, self.pg_conn)
            self.metrics['records_extracted'] = len(df)
            logging.info(f"Extraidos {len(df)} registros")
            return df
        except Exception as e:
            logging.error(f"Error en extraccion: {e}")
            self.metrics['errors'] += 1
            return pd.DataFrame()
    
    def transform_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Transformar datos para el modelo dimensional"""
        logging.info("Iniciando transformacion de datos...")

        try:
            # =====================================================
            # METRICAS CORREGIDAS PARA COHERENCIA
            # =====================================================

            # 1. DELIVERY_DURATION_MINUTES: Tiempo real del viaje (arrival - departure)
            #    Representa cuanto tiempo tomo el viaje completo
            df['delivery_duration_minutes'] = (
                (pd.to_datetime(df['arrival_datetime']) -
                 pd.to_datetime(df['departure_datetime'])).dt.total_seconds() / 60
            ).round(2)

            # 2. DELAY_MINUTES: Retraso vs lo programado (delivered - scheduled)
            #    Solo si es positivo (entrega tardía), sino es 0
            df['delay_minutes'] = (
                (pd.to_datetime(df['delivered_datetime']) -
                 pd.to_datetime(df['scheduled_datetime'])).dt.total_seconds() / 60
            ).round(2)
            df['delay_minutes'] = df['delay_minutes'].apply(lambda x: max(0, x))

            # 3. IS_ON_TIME: True si se entrego a tiempo o antes
            #    (delivered <= scheduled, es decir, delay <= 0 antes del max)
            df['is_on_time'] = (
                pd.to_datetime(df['delivered_datetime']) <= pd.to_datetime(df['scheduled_datetime'])
            )

            # Calcular entregas por hora
            df['trip_duration_hours'] = (
                (pd.to_datetime(df['arrival_datetime']) -
                 pd.to_datetime(df['departure_datetime'])).dt.total_seconds() / 3600
            ).round(2)
            
            # Agrupar entregas por trip para calcular entregas/hora
            deliveries_per_trip = df.groupby('trip_id').size()
            df['deliveries_in_trip'] = df['trip_id'].map(deliveries_per_trip)
            df['deliveries_per_hour'] = (
                df['deliveries_in_trip'] / df['trip_duration_hours'].replace(0, np.nan)
            ).round(2).fillna(0)
            
            # Eficiencia de combustible
            df['fuel_efficiency_km_per_liter'] = (
                df['distance_km'] / df['fuel_consumed_liters'].replace(0, np.nan)
            ).round(2).fillna(0)
            
            # Costo estimado por entrega (combustible real + peajes)
            df['cost_per_delivery'] = (
                (df['fuel_consumed_liters'] * FUEL_PRICE + df['toll_cost']) / 
                df['deliveries_in_trip']
            ).round(2)
            
            # Revenue estimado (base + costo por kg)
            df['revenue_per_delivery'] = (BASE_REVENUE + df['package_weight_kg'].fillna(0) * REVENUE_PER_KG).round(2)
            
            # Validaciones de calidad
            # No permitir duraciones negativas
            df = df[df['delivery_duration_minutes'] >= 0]
            
            # No permitir pesos fuera de rango
            df = df[(df['package_weight_kg'] > 0) & (df['package_weight_kg'] < 12000)]
            
            # Manejar cambios históricos (SCD Type 2 para conductor/vehículo)
            df['valid_from'] = pd.to_datetime(df['scheduled_datetime']).dt.date
            df['valid_to'] = pd.to_datetime('9999-12-31')
            df['is_current'] = True
            
            self.metrics['records_transformed'] = len(df)
            logging.info(f"Transformados {len(df)} registros")
            
            return df
            
        except Exception as e:
            logging.error(f"Error en transformacion: {e}")
            self.metrics['errors'] += 1
            return pd.DataFrame()
    
    def load_dimensions(self, df: pd.DataFrame):
        """Cargar o actualizar dimensiones en Snowflake desde PostgreSQL - OPTIMIZADO BATCH"""
        logging.info("Cargando dimensiones desde PostgreSQL (BATCH)...")
        
        cursor = self.sf_conn.cursor()
        pg_cursor = self.pg_conn.cursor()
        
        try:
            # ============== DIM_VEHICLE ==============
            # IMPORTANTE: vehicle_key = vehicle_id de PostgreSQL para match directo
            logging.info("Cargando dim_vehicle con métricas de mantenimiento...")
            cursor.execute("DELETE FROM dim_vehicle")
            
            # Extraer métricas de mantenimiento
            maintenance_df = self.extract_maintenance_metrics()
            maintenance_dict = {}
            if not maintenance_df.empty:
                for _, row in maintenance_df.iterrows():
                    maintenance_dict[row['vehicle_id']] = {
                        'total_maintenances': row['total_maintenances'],
                        'total_maintenance_cost': row['total_maintenance_cost'],
                        'avg_maintenance_cost': row['avg_maintenance_cost'],
                        'last_maintenance_date': row['last_maintenance_date'],
                        'days_since_last_maintenance': row['days_since_last_maintenance']
                    }
            
            pg_cursor.execute("""
                SELECT vehicle_id, license_plate, vehicle_type, capacity_kg, 
                       fuel_type, status
                FROM vehicles
            """)
            vehicles = pg_cursor.fetchall()
            
            # Preparar datos con métricas de mantenimiento
            vehicle_data = []
            for v in vehicles:
                vehicle_id = v[0]
                maint = maintenance_dict.get(vehicle_id, {
                    'total_maintenances': 0,
                    'total_maintenance_cost': 0.0,
                    'avg_maintenance_cost': 0.0,
                    'last_maintenance_date': None,
                    'days_since_last_maintenance': None
                })
                vehicle_data.append((
                    v[0],  # vehicle_key
                    v[0],  # vehicle_id
                    v[1],  # plate_number
                    v[2],  # vehicle_type
                    'N/A', # brand
                    'N/A', # model
                    2024,  # year
                    v[3],  # capacity_kg
                    v[4],  # fuel_type
                    v[5],  # status
                    maint['total_maintenances'],
                    maint['total_maintenance_cost'],
                    maint['avg_maintenance_cost'],
                    maint['last_maintenance_date'],
                    maint['days_since_last_maintenance']
                ))
            
            cursor.executemany("""
                INSERT INTO dim_vehicle (vehicle_key, vehicle_id, plate_number, vehicle_type, 
                    brand, model, year, capacity_kg, fuel_type, status, 
                    total_maintenances, total_maintenance_cost, avg_maintenance_cost,
                    last_maintenance_date, days_since_last_maintenance,
                    effective_date, is_current)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_DATE, TRUE)
            """, vehicle_data)
            logging.info(f"  -> {len(vehicles)} vehículos cargados con métricas de mantenimiento")
            
            # ============== DIM_DRIVER ==============
            # IMPORTANTE: driver_key = driver_id de PostgreSQL para match directo
            logging.info("Cargando dim_driver...")
            cursor.execute("DELETE FROM dim_driver")
            pg_cursor.execute("""
                SELECT driver_id, first_name, last_name, license_number, 
                       hire_date, status
                FROM drivers
            """)
            drivers = pg_cursor.fetchall()
            # Preparar datos: (driver_key, driver_id, name, license, hire_date, exp, rating, status)
            driver_data = [(d[0], d[0], f"{d[1]} {d[2]}", d[3], d[4], 1, 4.5, d[5]) for d in drivers]
            cursor.executemany("""
                INSERT INTO dim_driver (driver_key, driver_id, driver_name, license_number,
                    hire_date, experience_years, rating, status, effective_date, is_current)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, CURRENT_DATE, TRUE)
            """, driver_data)
            logging.info(f"  -> {len(drivers)} conductores cargados")
            
            # ============== DIM_ROUTE ==============
            # IMPORTANTE: route_key = route_id de PostgreSQL para match directo
            logging.info("Cargando dim_route...")
            cursor.execute("DELETE FROM dim_route")
            pg_cursor.execute("""
                SELECT route_id, origin_city, destination_city, 
                       distance_km, estimated_duration_hours
                FROM routes
            """)
            routes = pg_cursor.fetchall()
            # Preparar datos: (route_key, route_id, origin, destination, distance, time, type, region)
            route_data = [(r[0], r[0], r[1], r[2], r[3], r[4], 'Standard', 'República Dominicana') for r in routes]
            cursor.executemany("""
                INSERT INTO dim_route (route_key, route_id, origin_city, destination_city,
                    distance_km, estimated_time_hours, route_type, region, effective_date, is_current)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, CURRENT_DATE, TRUE)
            """, route_data)
            logging.info(f"  -> {len(routes)} rutas cargadas")
            
            # ============== DIM_DATE ==============
            logging.info("Cargando dim_date...")
            cursor.execute("TRUNCATE TABLE IF EXISTS dim_date")
            pg_cursor.execute("""
                SELECT DISTINCT DATE(delivered_datetime) as fecha
                FROM deliveries 
                WHERE delivered_datetime IS NOT NULL
                ORDER BY fecha
            """)
            dates = pg_cursor.fetchall()
            date_data = []
            for date_row in dates:
                fecha = date_row[0]
                date_data.append((
                    int(fecha.strftime('%Y%m%d')),
                    fecha,
                    fecha.weekday() + 1,
                    fecha.strftime('%A'),
                    fecha.day,
                    fecha.timetuple().tm_yday,
                    fecha.isocalendar()[1],
                    fecha.month,
                    fecha.strftime('%B'),
                    (fecha.month - 1) // 3 + 1,
                    fecha.year,
                    fecha.weekday() >= 5
                ))
            cursor.executemany("""
                INSERT INTO dim_date (date_key, full_date, day_of_week, day_name, 
                    day_of_month, day_of_year, week_of_year, month_num, month_name, 
                    quarter, year, is_weekend, is_holiday)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, FALSE)
            """, date_data)
            logging.info(f"  -> {len(dates)} fechas cargadas")
            
            # ============== DIM_TIME ==============
            logging.info("Cargando dim_time...")
            cursor.execute("TRUNCATE TABLE IF EXISTS dim_time")
            time_data = []
            for hour in range(24):
                for minute in range(60):
                    time_key = hour * 100 + minute
                    time_of_day = 'Morning' if hour < 12 else ('Afternoon' if hour < 18 else 'Evening')
                    is_peak = hour in [7, 8, 9, 17, 18, 19]
                    time_data.append((time_key, hour, minute, 0, time_of_day, is_peak))
            cursor.executemany("""
                INSERT INTO dim_time (time_key, hour, minute, second, time_of_day, is_peak_hour)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, time_data)
            logging.info(f"  -> 1440 registros de tiempo cargados")
            
            # ============== DIM_CUSTOMER ==============
            # IMPORTANTE: customer_key = customer_id para match directo
            # Cargar solo clientes que tienen entregas en el período
            logging.info("Cargando dim_customer...")
            cursor.execute("DELETE FROM dim_customer")
            pg_cursor.execute("""
                SELECT DISTINCT d.customer_name
                FROM deliveries d
                INNER JOIN trips t ON d.trip_id = t.trip_id
                WHERE d.delivered_datetime >= (
                    SELECT MAX(delivered_datetime) 
                    FROM deliveries 
                    WHERE delivery_status = 'delivered'
                ) - INTERVAL '90 days'
                AND d.delivery_status = 'delivered'
                AND d.delivered_datetime IS NOT NULL
                AND d.scheduled_datetime IS NOT NULL
                AND d.customer_name IS NOT NULL
                ORDER BY d.customer_name
            """)
            customers = pg_cursor.fetchall()
            # Preparar datos: (customer_key, customer_id, name, type, city, region, address, segment)
            customer_data = [(idx, idx, c[0], 'Regular', 'República Dominicana', 'National', 'N/A', 'Standard') 
                           for idx, c in enumerate(customers, 1)]
            batch_size = 5000
            for i in range(0, len(customer_data), batch_size):
                batch = customer_data[i:i+batch_size]
                cursor.executemany("""
                    INSERT INTO dim_customer (customer_key, customer_id, customer_name, customer_type, city, region, address, segment, effective_date, is_current)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, CURRENT_DATE, TRUE)
                """, batch)
            logging.info(f"  -> {len(customers)} clientes cargados")
            
            self.sf_conn.commit()
            logging.info("Todas las dimensiones cargadas exitosamente")
            
        except Exception as e:
            logging.error(f"Error cargando dimensiones: {e}")
            self.metrics['errors'] += 1
    
    def load_facts(self, df: pd.DataFrame):
        """Cargar hechos en Snowflake"""
        logging.info("Cargando tabla de hechos...")
        
        cursor = self.sf_conn.cursor()
        
        try:
            # Truncar tabla antes de cargar
            cursor.execute("TRUNCATE TABLE IF EXISTS fact_deliveries")
            logging.info("Tabla fact_deliveries truncada")
            
            # Crear mapeo de customer_name -> customer_key desde dim_customer
            logging.info("Creando mapeo de clientes...")
            cursor.execute("SELECT customer_key, customer_name FROM dim_customer")
            customer_map = {row[1]: row[0] for row in cursor.fetchall()}
            logging.info(f"Mapeados {len(customer_map)} clientes únicos")
            
            # Preparar datos para inserción
            fact_data = []
            for _, row in df.iterrows():
                # Obtener keys de dimensiones
                date_key = int(pd.to_datetime(row['scheduled_datetime']).strftime('%Y%m%d'))
                time_key = pd.to_datetime(row['delivered_datetime']).hour * 100 + pd.to_datetime(row['delivered_datetime']).minute
                
                # Buscar customer_key basado en customer_name
                customer_name = row['customer_name']
                customer_key = customer_map.get(customer_name, 1)  # Default 1 si no se encuentra
                
                fact_data.append((
                    row['delivery_id'],
                    date_key,
                    time_key,
                    row['vehicle_id'],
                    row['driver_id'],
                    row['route_id'],
                    customer_key,  # Usar customer_key mapeado desde dim_customer
                    float(row['delivery_duration_minutes']),  # Duracion real del viaje
                    float(row['distance_km']) if row['distance_km'] is not None else 0,
                    float(row['fuel_consumed_liters']) if row['fuel_consumed_liters'] is not None else 0,
                    float(row['cost_per_delivery']),
                    float(row['revenue_per_delivery']),
                    bool(row['is_on_time']),
                    float(row['delay_minutes']),  # Retraso vs programado
                    row['delivery_status'],
                    min(5.0, max(1.0, 5.0 - (float(row['delay_minutes']) / 30.0))),  # satisfaction_score: 5 si sin delay, baja con delay
                    self.batch_id
                ))
            
            # Insertar en batch
            cursor.executemany("""
                INSERT INTO fact_deliveries (
                    delivery_id, date_key, time_key,
                    vehicle_key, driver_key, route_key, customer_key,
                    delivery_duration_minutes, distance_km, fuel_consumption_liters,
                    delivery_cost_usd, revenue_usd,
                    is_on_time, delay_minutes, delivery_status, satisfaction_score,
                    batch_id
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, fact_data)
            
            self.sf_conn.commit()
            self.metrics['records_loaded'] = len(fact_data)
            logging.info(f"Cargados {len(fact_data)} registros en fact_deliveries")
            
        except Exception as e:
            logging.error(f"Error cargando hechos: {e}")
            self.sf_conn.rollback()
            self.metrics['errors'] += 1
    
    def run_etl(self):
        """Ejecutar pipeline ETL completo"""
        start_time = datetime.now()
        logging.info(f"Iniciando ETL - Batch ID: {self.batch_id}")
        
        try:
            # Conectar
            if not self.connect_databases():
                return
            
            # ETL
            df = self.extract_daily_data()
            if not df.empty:
                df_transformed = self.transform_data(df)
                if not df_transformed.empty:
                    self.load_dimensions(df_transformed)
                    self.load_facts(df_transformed)
            
            # Calcular totales para reportes
            self._calculate_daily_totals()
            
            # Cerrar conexiones
            self.close_connections()
            
            # Log final
            duration = (datetime.now() - start_time).total_seconds()
            logging.info(f"ETL completado en {duration:.2f} segundos")
            logging.info(f"Metricas: {json.dumps(self.metrics, indent=2)}")
            
        except Exception as e:
            logging.error(f"Error fatal en ETL: {e}")
            self.metrics['errors'] += 1
            self.close_connections()
    
    def _calculate_daily_totals(self):
        """Pre-calcular totales para reportes rápidos"""
        cursor = self.sf_conn.cursor()
        
        try:
            # Crear tabla de totales si no existe
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS daily_totals (
                    total_id INT AUTOINCREMENT PRIMARY KEY,
                    report_date DATE NOT NULL,
                    total_deliveries INT,
                    total_on_time INT,
                    total_delayed INT,
                    avg_delivery_time_minutes FLOAT,
                    avg_delay_minutes FLOAT,
                    total_distance_km FLOAT,
                    total_fuel_liters FLOAT,
                    total_cost FLOAT,
                    total_revenue FLOAT,
                    batch_id BIGINT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
                )
            """)
            
            # Insertar totales del día
            cursor.execute("""
                INSERT INTO daily_totals (
                    report_date, total_deliveries, total_on_time, total_delayed,
                    avg_delivery_time_minutes, avg_delay_minutes, total_distance_km,
                    total_fuel_liters, total_cost, total_revenue, batch_id
                )
                SELECT 
                    CURRENT_DATE() AS report_date,
                    COUNT(*) AS total_deliveries,
                    SUM(CASE WHEN is_on_time = TRUE THEN 1 ELSE 0 END) AS total_on_time,
                    SUM(CASE WHEN is_on_time = FALSE THEN 1 ELSE 0 END) AS total_delayed,
                    AVG(delivery_duration_minutes) AS avg_delivery_time_minutes,
                    AVG(delay_minutes) AS avg_delay_minutes,
                    SUM(distance_km) AS total_distance_km,
                    SUM(fuel_consumption_liters) AS total_fuel_liters,
                    SUM(delivery_cost_usd) AS total_cost,
                    SUM(revenue_usd) AS total_revenue,
                    %s AS batch_id
                FROM fact_deliveries
                WHERE batch_id = %s
            """, (self.batch_id, self.batch_id))
            
            self.sf_conn.commit()
            logging.info("Totales diarios calculados")
            
        except Exception as e:
            logging.error(f"Error calculando totales: {e}")
    
    def close_connections(self):
        """Cerrar conexiones a bases de datos"""
        if self.pg_conn:
            self.pg_conn.close()
        if self.sf_conn:
            self.sf_conn.close()
        logging.info("Conexiones cerradas")

def job():
    """Función para programar con schedule"""
    etl = FleetLogixETL()
    etl.run_etl()

def main():
    """Función principal - Ejecución única para pruebas"""
    logging.info("Pipeline ETL FleetLogix iniciado")
    
    # Ejecutar ETL una vez
    job()
    
    logging.info("ETL finalizado")
    
    # Para programar ejecución diaria a las 2:00 AM, descomentar:
    # schedule.every().day.at("02:00").do(job)
    # while True:
    #     schedule.run_pending()
    #     time.sleep(60)

if __name__ == "__main__":
    main()
