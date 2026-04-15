import os

# 1. Шляхи (Автоматичне визначення кореня проекту)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data")
LOGS_DIR = os.path.join(BASE_DIR, "logs")
MODELS_DIR = os.path.join(BASE_DIR, "models")

# Створюємо папки, якщо їх немає
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)
os.makedirs(MODELS_DIR, exist_ok=True)

# 2. База даних
DB_PATH = os.path.join(DATA_DIR, "smart_lab.db")

# 3. Гео-координати (Київ за замовчуванням)
LAT = 50.45
LON = 30.46

# 4. MQTT Налаштування
MQTT_BROKER = "127.0.0.1"
MQTT_PORT = 1883
MQTT_TOPIC = "smartlab/kpi/telemetry"

# 5. Режим роботи та інтервали
TEST_MODE = True

if TEST_MODE:
    # Швидкі налаштування для розробки (щоб не чекати)
    INTERVAL_WEATHER_MIN = 1       # Запит погоди кожну 1 хвилину
    INTERVAL_FUTURE_MIN = 2        # Прогноз на завтра кожні 2 хвилини
    INTERVAL_PREDICTION_MIN = 3    # ML-прогнозування кожні 3 хвилини
    INTERVAL_BACKFILL_MIN = 5      # Перевірка дірок кожні 5 хвилин
    INTERVAL_EVALUATION_MIN = 4    # Оцінка кожні 4 хвилини
    EVALUATION_WINDOW_HOURS = 1    # У тестах беремо дані за останню 1 годину
else:
    # Реальні налаштування для лабораторії
    INTERVAL_WEATHER_MIN = 60      # Запит погоди раз на годину
    INTERVAL_FUTURE_MIN = 120      # Прогноз на завтра раз на 2 години
    INTERVAL_PREDICTION_MIN = 15   # ML-прогнозування кожні 15 хвилин
    INTERVAL_BACKFILL_MIN = 720    # Перевірка дірок раз на 12 годин
    INTERVAL_EVALUATION_MIN = 1440 # Оцінка раз на добу (24 години)
    EVALUATION_WINDOW_HOURS = 24   # Беремо дані за 24 години