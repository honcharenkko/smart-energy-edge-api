import requests
from datetime import datetime, timedelta
from app.db.database import save_weather, save_future_weather

# Глобальні координати (тепер вони точно доступні всім функціям)
LAT = 50.45
LON = 30.46

def fetch_and_save_weather():
    """Завантажує поточну погоду і зберігає в історичний лог (для навчання)"""
    print("🌤 Отримання поточної погоди...")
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
        
        # ВИПРАВЛЕНО: Тепер передаємо всі 4 аргументи в базу даних
        save_weather(timestamp, temp, cloud, solar)
        print(f"✅ Поточну погоду збережено: {temp}°C, хмари {cloud}%, сонце {solar} W/m2")
        
    except Exception as e:
        print(f"❌ Помилка отримання поточної погоди: {e}")

def fetch_future_weather():
    """Завантажує прогноз погоди на найближчі 24 години і зберігає в future_weather"""
    print("🌤 Завантаження прогнозу погоди на майбутнє...")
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
        for i in range(len(times)):
            dt_str = times[i].replace('T', ' ') + ":00"
            target_dt = datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S')
            
            if now <= target_dt <= end_time:
                save_future_weather(dt_str, temps[i], clouds[i], solar[i])
                saved_count += 1
                
        print(f"✅ Прогноз погоди оновлено: локальний кеш майбутнього заповнено ({saved_count} точок).")
        
    except Exception as e:
        print(f"❌ Помилка при завантаженні прогнозу погоди: {e}")