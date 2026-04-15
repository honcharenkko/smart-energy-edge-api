import sqlite3
from datetime import datetime

DB_PATH = "data/smart_lab.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1. Телеметрія (минуле та теперішнє)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sensor_telemetry (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            pzem_power_w REAL,
            pzem_voltage_v REAL,
            ina_power_w REAL,
            ina_voltage_v REAL,
            battery_soc_est REAL
        )
    """)

    # 2. Історична погода (для навчання)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS weather_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME UNIQUE,
            temp_c REAL,
            cloud_cover_pct REAL,
            solar_rad_w_m2 REAL
        )
    """)

    # 3. Прогноз погоди (майбутнє - для предиктора)
    #Fetched_at показує, коли ми востаннє оновлювали цей прогноз
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS future_weather (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_time DATETIME UNIQUE,
            temp_c REAL,
            cloud_cover_pct REAL,
            solar_rad_w_m2 REAL,
            fetched_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 4. Прогнози моделі (ковзне вікно)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS model_predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target_time DATETIME,
            predicted_power_w REAL,
            generated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            model_version TEXT
        )
    """)

    # 5. Журнал точності моделей (для MLOps оцінки)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS model_evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            model_version TEXT,
            evaluation_date DATETIME DEFAULT CURRENT_TIMESTAMP,
            mae_score REAL,
            mse_score REAL
        )
    """)

    conn.commit()
    conn.close()

# --- Функції запису ---

def save_telemetry(p_p, p_v, i_p, i_v, soc):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO sensor_telemetry (pzem_power_w, pzem_voltage_v, ina_power_w, ina_voltage_v, battery_soc_est)
        VALUES (?, ?, ?, ?, ?)
    """, (p_p, p_v, i_p, i_v, soc))
    conn.commit()
    conn.close()

def save_weather(timestamp, temp, cloud, solar):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR IGNORE INTO weather_log (timestamp, temp_c, cloud_cover_pct, solar_rad_w_m2)
        VALUES (?, ?, ?, ?)
    """, (timestamp, temp, cloud, solar))
    conn.commit()
    conn.close()

def save_future_weather(target_time, temp, cloud, solar):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR REPLACE INTO future_weather (target_time, temp_c, cloud_cover_pct, solar_rad_w_m2, fetched_at)
        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
    """, (target_time, temp, cloud, solar))
    conn.commit()
    conn.close()

def save_prediction(target_time, predicted_w, model_ver):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO model_predictions (target_time, predicted_power_w, model_version)
        VALUES (?, ?, ?)
    """, (target_time, predicted_w, model_ver))
    conn.commit()
    conn.close()