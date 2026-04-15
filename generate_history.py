import sqlite3
import random
from datetime import datetime, timedelta
import os

# ДОДАНО: Імпортуємо функцію ініціалізації бази
from app.db.database import init_db 

DB_PATH = "data/smart_lab.db"

def generate_history(days=30):
    print(f"📁 Точный шлях до бази: {os.path.abspath(DB_PATH)}") # <--- В начале функции
    print("🛠 Перевірка та створення таблиць у базі...")
    init_db() 
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    start_time = datetime.now().replace(minute=0, second=0, microsecond=0) - timedelta(days=days)
    current_time = start_time

    print(f"🧹 Очищення бази та генерація розумних даних за {days} днів...")
    cursor.execute("DELETE FROM sensor_telemetry")
    cursor.execute("DELETE FROM weather_log")
    cursor.execute("DELETE FROM future_weather")
    cursor.execute("DELETE FROM model_predictions")
    cursor.execute("DELETE FROM model_evaluations")

    while current_time < datetime.now():
        # 1. Генеруємо погоду (щогодини)
        if current_time.minute == 0:
            temp = round(random.uniform(5.0, 25.0), 1)
            cloud = random.randint(0, 100)
            is_day = 8 <= current_time.hour <= 18
            # Сонце є тільки вдень і якщо немає щільних хмар
            solar = round(random.uniform(100, 800) if is_day and cloud < 80 else 0, 2)

            cursor.execute(
                "INSERT INTO weather_log (timestamp, temp_c, cloud_cover_pct, solar_rad_w_m2) VALUES (?, ?, ?, ?)",
                (current_time.strftime('%Y-%m-%d %H:%M:%S'), temp, cloud, solar)
            )

        # 2. Генеруємо телеметрію з датчиків (кожні 15 хвилин)
        if current_time.minute in [0, 15, 30, 45]:
            is_day = 8 <= current_time.hour <= 18
            # Вдень споживання високе, вночі - лише чергове освітлення/сервери
            p_power = round(random.uniform(300, 800) if is_day else random.uniform(50, 150), 2)
            i_power = round(random.uniform(50, 300) if is_day else 0, 2)

            cursor.execute(
                "INSERT INTO sensor_telemetry (timestamp, pzem_power_w, pzem_voltage_v, ina_power_w, ina_voltage_v, battery_soc_est) VALUES (?, ?, ?, ?, ?, ?)",
                (current_time.strftime('%Y-%m-%d %H:%M:%S'), p_power, 230.0, i_power, 13.5, random.uniform(60.0, 100.0))
            )

        current_time += timedelta(minutes=15)

    conn.commit()
    conn.close()
    print("✅ Генерація успішно завершена! База наповнена патернами для навчання ML.")

if __name__ == "__main__":
    generate_history()