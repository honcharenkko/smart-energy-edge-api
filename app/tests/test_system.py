import pytest
import sqlite3
import pandas as pd
import json
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

# Імпортуємо модулі нашої системи
from app.main import app
from app.core.config import DB_PATH
from app.services.mqtt_client import on_message
from app.services.weather import fetch_future_weather
from app.services.ml_pipeline import evaluate_models

client = TestClient(app)

# ==========================================
# ТЕСТ 1: Інтеграційний тест API (Integration)
# ==========================================
def test_api_health_check():
    """Перевіряє не просто код 200, а структуру відповіді API"""
    response = client.get("/api/status")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "project" in data
    assert data["status"] == "Онлайн"

# ==========================================
# ТЕСТ 2: Перевірка цілісності схеми БД (Database Integrity)
# ==========================================
def test_database_schema_completeness():
    """Перевіряє, чи ініціалізовані всі 4 ключові таблиці для MLOps"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [row[0] for row in cursor.fetchall()]
    conn.close()
    
    required_tables = ['sensor_telemetry', 'weather_log', 'model_predictions', 'model_evaluations']
    for table in required_tables:
        assert table in tables, f"Критична помилка: відсутня таблиця {table}"

# ==========================================
# ТЕСТ 3: Стійкість MQTT до битих даних (Fault Tolerance)
# ==========================================
@patch("app.services.mqtt_client.sqlite3.connect")
def test_mqtt_invalid_json_handling(mock_db_connect, caplog):
    """
    Імітуємо прихід "битого" JSON від заліза (що часто буває в IoT).
    Система не повинна впасти, а має перехопити помилку і записати в лог.
    """
    # Створюємо фейкове MQTT-повідомлення з пошкодженим JSON
    mock_msg = MagicMock()
    mock_msg.payload.decode.return_value = "{broken_json: 123"
    
    # Викликаємо нашу функцію
    on_message(client=None, userdata=None, msg=mock_msg)
    
    # Перевіряємо, що база даних НЕ викликалась (бо дані биті)
    mock_db_connect.assert_not_called()
    # Перевіряємо, що в лог записалась помилка парсингу
    assert "Помилка парсингу JSON з MQTT" in caplog.text

# ==========================================
# ТЕСТ 4: Стійкість до падіння зовнішніх API (Mocking)
# ==========================================
@patch("app.services.weather.requests.get")
def test_weather_api_failure_handling(mock_get, caplog):
    """
    Імітуємо ситуацію, коли сервер Open-Meteo впав (повернув помилку 500).
    Наш код має це витримати і залогувати, а не зупинити весь Edge-вузол.
    """
    from requests.exceptions import RequestException
    # Налаштовуємо мок так, щоб він імітував обрив мережі
    mock_get.side_effect = RequestException("Network Timeout")
    
    # Запускаємо функцію
    fetch_future_weather()
    
    # Перевіряємо, що система коректно обробила обрив
    assert "Помилка мережі при завантаженні прогнозу погоди на майбутнє" in caplog.text

# ==========================================
# ТЕСТ 5: Логіка підготовки даних для ML (Feature Engineering)
# ==========================================
def test_ml_data_merging_logic():
    """
    Перевіряємо найважливіший математичний крок: чи правильно 
    pandas.merge_asof склеює телеметрію та погоду за часом.
    """
    # Створюємо тестові DataFrame
    df_telemetry = pd.DataFrame({
        'timestamp': pd.to_datetime(['2026-04-15 10:05:00']),
        'pzem_power_w': [500]
    })
    df_weather = pd.DataFrame({
        'timestamp': pd.to_datetime(['2026-04-15 10:00:00', '2026-04-15 11:00:00']),
        'temperature_c': [10.0, 12.0]
    })
    
    # Виконуємо злиття, як у нашому train_model
    df_merged = pd.merge_asof(
        df_telemetry.sort_values('timestamp'), 
        df_weather.sort_values('timestamp'), 
        on='timestamp', 
        direction='backward'
    )
    
    # Перевіряємо: для 10:05 система повинна була взяти погоду за 10:00 (10.0 градусів)
    assert df_merged.iloc[0]['temperature_c'] == 10.0
    # Перевіряємо генерацію фічі 'hour'
    df_merged['hour'] = df_merged['timestamp'].dt.hour
    assert df_merged.iloc[0]['hour'] == 10

# ==========================================
# ТЕСТ 6: MLOps логіка відкату моделі (Degradation Trigger)
# ==========================================
@patch("app.services.ml_pipeline.os.remove")
@patch("app.services.ml_pipeline.os.path.exists", return_value=True)
@patch("app.services.ml_pipeline.mean_absolute_error", return_value=505.0) # Емулюємо високу похибку
@patch("app.services.ml_pipeline.mean_squared_error", return_value=1000.0)
@patch("app.services.ml_pipeline.pd.read_sql_query")
@patch("app.services.ml_pipeline.sqlite3.connect")
def test_mlops_model_deletion_on_high_error(
    mock_db, mock_read_sql, mock_mse, mock_mae, mock_exists, mock_remove
):
    """
    Тестуємо автоматичну MLOps-систему: якщо середня похибка (MAE) 
    перевищує 500 Вт, система ПОВИННА видалити деградовану модель.
    """
    # Імітуємо, що у нас є дані для порівняння
    mock_read_sql.side_effect = [
        pd.DataFrame({'target_time': ['2026-04-14 10:00:00'], 'predicted_power_w': [1000], 'model_version': ['test_v1']}),
        pd.DataFrame({'timestamp': ['2026-04-14 10:00:00'], 'pzem_power_w': [400]})
    ]
    
    evaluate_models()
    
    # Оскільки mock_mae повернув 505.0 (більше за поріг 500), 
    # система повинна була викликати os.remove для видалення моделі.
    mock_remove.assert_called_once()
    assert "test_v1.pkl" in mock_remove.call_args[0][0]