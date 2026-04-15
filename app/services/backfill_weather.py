import sqlite3
import requests
import pandas as pd
from datetime import datetime
from app.db.database import save_weather
from app.core.logger import logger
from app.core.config import DB_PATH, LAT, LON

def get_missing_intervals():
    """Знаходить дати, для яких є телеметрія, але немає погоди"""
    try:
        conn = sqlite3.connect(DB_PATH)
        
        # Беремо унікальні дні з телеметрії
        query = """
        SELECT DISTINCT date(timestamp) as day 
        FROM sensor_telemetry 
        WHERE date(timestamp) NOT IN (SELECT DISTINCT date(timestamp) FROM weather_log)
        """
        # Використовуємо .values.flatten(), це найнадійніший спосіб перетворити колонку в список
        missing_days = pd.read_sql_query(query, conn).values.flatten().tolist()
        conn.close()
        return missing_days
    except Exception as e:
        logger.error(f"❌ Помилка БД при пошуку пропусків погоди: {e}", exc_info=True)
        return []

def backfill_weather_for_day(day_str):
    """Завантажує історичну погоду за конкретний день і зберігає в базу"""
    logger.info(f"☁️ Завантаження історії погоди для: {day_str}...")
    
    # Параметри для Open-Meteo Historical API
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": LAT,
        "longitude": LON,
        "start_date": day_str,
        "end_date": day_str,
        "hourly": "temperature_2m,cloud_cover,shortwave_radiation"
    }
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        
        hourly = data.get('hourly', {})
        times = hourly.get('time', [])
        temps = hourly.get('temperature_2m', [])
        clouds = hourly.get('cloud_cover', [])
        solar = hourly.get('shortwave_radiation', [])
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Використовуємо zip для обходу проблеми з дужками
        for time_val, temp_val, cloud_val, solar_val in zip(times, temps, clouds, solar):
            dt_str = time_val.replace('T', ' ') + ":00"
            
            cursor.execute(
                """INSERT OR IGNORE INTO weather_log 
                   (timestamp, temperature_c, cloud_cover_pct, solar_radiation_w_m2) 
                   VALUES (?, ?, ?, ?)""",
                (dt_str, temp_val, cloud_val, solar_val)
            )
        
        conn.commit()
        conn.close()
        logger.info(f"✅ Дані за {day_str} успішно додано (24 записи).")
        
    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Помилка мережі при завантаженні історії для {day_str}: {e}", exc_info=True)
    except sqlite3.Error as e:
        logger.error(f"❌ Помилка бази даних при збереженні історії за {day_str}: {e}", exc_info=True)
    except Exception as e:
        logger.error(f"❌ Неочікувана помилка при завантаженні історії для {day_str}: {e}", exc_info=True)

def run_backfill():
    """Основний цикл заповнення пропусків"""
    logger.info("🔍 Пошук пропусків у даних погоди...")
    missing_days = get_missing_intervals()
    
    if not missing_days:
        logger.info("✨ Пропусків не знайдено. База погоди в нормі.")
        return

    logger.info(f"📈 Знайдено днів без погоди: {len(missing_days)}")
    for day in missing_days:
        backfill_weather_for_day(day)
    
    logger.info("🏁 Процес Backfill завершено.")

if __name__ == "__main__":
    run_backfill()