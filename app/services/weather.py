import requests
from datetime import datetime, timedelta
from app.db.database import save_weather, save_future_weather
from app.core.logger import logger  # Додали наш професійний логгер

# Глобальні координати (тепер вони точно доступні всім функціям)
LAT = 50.45
LON = 30.46

def fetch_and_save_weather():
    """Завантажує поточну погоду і зберігає в історичний лог (для навчання)"""
    logger.info("🌤 Отримання поточної погоди...")
    url = "https://api.open-meteo.com/v1/forecast"
    
    # Додали shortwave_radiation, щоб збирати дані про сонце
    params = {
        "latitude": LAT,
        "longitude": LON,
        "current": "temperature_2m,cloud_cover,shortwave_radiation",
        "timezone": "auto"
    }
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        data = response.json()
        
        current = data.get('current', {})
        temp = current.get('temperature_2m', 0.0)
        cloud = current.get('cloud_cover', 0.0)
        solar = current.get('shortwave_radiation', 0.0) # Забираємо сонце
        
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Передаємо всі 4 аргументи в базу даних
        save_weather(timestamp, temp, cloud, solar)
        logger.info(f"✅ Поточну погоду збережено: {temp}°C, хмари {cloud}%, сонце {solar} W/m2")
        
    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Помилка мережі при отриманні поточної погоди: {e}", exc_info=True)
    except Exception as e:
        logger.error(f"❌ Неочікувана помилка при обробці поточної погоди: {e}", exc_info=True)

def fetch_future_weather():
    """Завантажує прогноз погоди на найближчі 24 години і зберігає в future_weather"""
    logger.info("🌤 Завантаження прогнозу погоди на майбутнє...")
    url = "https://api.open-meteo.com/v1/forecast"
    
    params = {
        "latitude": LAT,
        "longitude": LON,
        "hourly": "temperature_2m,cloud_cover,shortwave_radiation",
        "forecast_days": 2, 
        "timezone": "auto"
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
        
        now = datetime.now()
        end_time = now + timedelta(hours=24)
        
        saved_count = 0
        # Використовуємо zip, щоб обійти баг з індексами
        for time_val, temp_val, cloud_val, solar_val in zip(times, temps, clouds, solar):
            dt_str = time_val.replace('T', ' ') + ":00"
            target_dt = datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S')
            
            if now <= target_dt <= end_time:
                save_future_weather(dt_str, temp_val, cloud_val, solar_val)
                saved_count += 1
                
        logger.info(f"✅ Прогноз погоди оновлено: локальний кеш майбутнього заповнено ({saved_count} точок).")
        
    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Помилка мережі при завантаженні прогнозу погоди на майбутнє: {e}", exc_info=True)
    except Exception as e:
        logger.error(f"❌ Неочікувана помилка при обробці прогнозу погоди: {e}", exc_info=True)