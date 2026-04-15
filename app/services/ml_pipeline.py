import sqlite3
import pandas as pd
import lightgbm as lgb
import joblib
import os
import glob
from datetime import datetime
from sklearn.metrics import mean_absolute_error, mean_squared_error
from datetime import timedelta
from app.core.config import DB_PATH, MODELS_DIR, EVALUATION_WINDOW_HOURS
from app.core.logger import logger


# 1. ЗАПОБІЖНИК: ЦЕНТРАЛЬНА БД (Заглушка)
def fetch_from_central_db():
    """Спроба завантажити історію з хмари, якщо локальна БД порожня"""
    logger.warning("🌐 Локальних даних немає. Спроба підключення до Центральної БД (Cloud)...")
    logger.warning("⚠️ Центральна БД поки недоступна (MVP версія).")
    return False


def get_latest_model():
    """Шукає найсвіжішу версію моделі в новій папці models/"""
    try:
        models = glob.glob(os.path.join(MODELS_DIR, "lgb_model_v*.pkl"))
        if not models:
            return None
        # Повертає файл з найновішим часом створення
        return max(models, key=os.path.getctime)
    except Exception as e:
        logger.error(f"❌ Помилка при пошуку моделі: {e}", exc_info=True)
        return None


def train_model():
    """Обучатор: Тренує модель на історичних даних і версіонує її"""
    logger.info("🧠 Запуск процесу навчання...")
    
    try:
        conn = sqlite3.connect(DB_PATH)
        df_telemetry = pd.read_sql_query("SELECT * FROM sensor_telemetry ORDER BY timestamp", conn)
        df_weather = pd.read_sql_query("SELECT * FROM weather_log ORDER BY timestamp", conn)
        conn.close()

        # Перевірка і запит до центральної бази даних, якщо локальних даних нема
        if len(df_telemetry) < 50 or len(df_weather) < 50:
            logger.warning("⚠️ Недостатньо локальних даних для навчання.")
            if not fetch_from_central_db():
                return False # Якщо і з хмари нічого не прийшло, відміняємо навчання
            else:
                # Якщо хмара віддала дані, треба заново їх витягти з SQLite
                pass
        
        if df_telemetry.empty or df_weather.empty:
            logger.warning("⚠️ Немає достатньо історичних даних для навчання.")
            return False

        # Вказуємо конкретну назву колонки 'timestamp'
        # ПРАВИЛЬНО: вказуємо назву колонки ['timestamp']
        df_telemetry['timestamp'] = pd.to_datetime(df_telemetry['timestamp'])
        df_weather['timestamp'] = pd.to_datetime(df_weather['timestamp'])

        df_merged = pd.merge_asof(
            df_telemetry.sort_values('timestamp'), 
            df_weather.sort_values('timestamp'), 
            on='timestamp', 
            direction='backward'
        )
        
        # ПРАВИЛЬНО: звертаємось до ['timestamp'].dt
        df_merged['hour'] = df_merged['timestamp'].dt.hour
        
        # Для прогнозу в майбутнє ми будемо знати ТІЛЬКИ час і погоду, тому вчимося тільки на них
        features = ['hour', 'temp_c', 'cloud_cover_pct', 'solar_rad_w_m2']
        
        X = df_merged[features].fillna(0)
        y = df_merged['pzem_power_w']  # Цільова змінна: Споживання
        
        model = lgb.LGBMRegressor(n_estimators=100, random_state=42)
        model.fit(X, y)
        
        # Версіонування моделі
        version = datetime.now().strftime("%Y%m%d_%H%M")
        model_name = f"lgb_model_v{version}.pkl"
        model_path = os.path.join(MODELS_DIR, model_name)
        
        joblib.dump(model, model_path)
        logger.info(f"✅ Модель успішно навчена та збережена як {model_name}!")
        return True
    
    except Exception as e:
        logger.error(f"❌ Помилка під час навчання моделі: {e}", exc_info=True)
        return False

def evaluate_models():
    """Аналізує прогнози за вчорашній день і порівнює з фактом"""
    logger.info("⚖️ Запуск MLOps: Оцінка точності моделей...")
    
    try:    
        conn = sqlite3.connect(DB_PATH)
        
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        past_str = (datetime.now() - timedelta(hours=EVALUATION_WINDOW_HOURS)).strftime('%Y-%m-%d %H:%M:%S')

        # 2. Беремо прогнози
        df_preds = pd.read_sql_query(f"""
            SELECT target_time, predicted_power_w, model_version 
            FROM model_predictions 
            WHERE target_time >= '{past_str}' 
            AND target_time < '{now_str}'
        """, conn)
        
        # 3. Беремо реальну телеметрію
        df_actual = pd.read_sql_query(f"""
            SELECT timestamp, pzem_power_w 
            FROM sensor_telemetry 
            WHERE timestamp >= '{past_str}' 
            AND timestamp < '{now_str}'
        """, conn)

        if df_preds.empty or df_actual.empty:
            logger.info("ℹ️ Немає даних для порівняння (можливо, система працює менше доби).")
            conn.close()
            return

        # ПРАВИЛЬНО: Вказуємо конкретні колонки для перетворення часу
        df_preds['target_time'] = pd.to_datetime(df_preds['target_time'])
        df_actual['timestamp'] = pd.to_datetime(df_actual['timestamp'])

        df_merged = pd.merge_asof(
            df_preds.sort_values('target_time'), 
            df_actual.sort_values('timestamp'), 
            left_on='target_time', 
            right_on='timestamp', 
            direction='nearest',
            tolerance=pd.Timedelta('30min')
        ).dropna()

        if df_merged.empty:
            logger.info("ℹ️ Не вдалося зіставити прогнози з реальністю.")
            conn.close()
            return

        models_tested = df_merged['model_version'].unique()
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS model_evaluations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                model_version TEXT,
                mae_score REAL,
                mse_score REAL,
                evaluated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        for model_ver in models_tested:
            # ПРАВИЛЬНО: Фільтруємо по колонці
            df_model = df_merged[df_merged['model_version'] == model_ver]
            
            # ПРАВИЛЬНО: Вказуємо колонки для розрахунку похибки
            mae = mean_absolute_error(df_model['pzem_power_w'], df_model['predicted_power_w'])
            mse = mean_squared_error(df_model['pzem_power_w'], df_model['predicted_power_w'])
            
            cursor.execute("""
                INSERT INTO model_evaluations (model_version, mae_score, mse_score)
                VALUES (?, ?, ?)
            """, (model_ver, mae, mse))
            
            logger.info(f"📊 Модель {model_ver} перевірена. Похибка (MAE): {mae:.2f} Вт.")
            
            if mae > 500:
                logger.warning(f"🚨 УВАГА! Модель {model_ver} показала критичну похибку. Видаляю файл...")
                bad_model_path = os.path.join(MODELS_DIR, f"{model_ver}.pkl")
                if os.path.exists(bad_model_path):
                    os.remove(bad_model_path)
                    logger.info(f"🗑 Модель {model_ver} видалено.")

        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"❌ Помилка під час оцінки (MLOps): {e}", exc_info=True)

def make_prediction():
    """Предсказатель: Робить прогноз на 24 години вперед"""
    logger.info("🔮 Запуск Прогнозування...")
    
    try:
        
        model_path = get_latest_model()
        if not model_path:
            logger.warning("⚠️ Модель не знайдена. Спочатку потрібно запустити навчання.")
            return None
            
        model = joblib.load(model_path)
        model_version = os.path.basename(model_path).replace('.pkl', '')
        
        conn = sqlite3.connect(DB_PATH)
        now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Беремо 24 години майбутньої погоди з нашого локального кешу
        df_future = pd.read_sql_query(
            f"SELECT * FROM future_weather WHERE target_time >= '{now_str}' LIMIT 24", 
            conn
        )
        conn.close()
        
        if df_future.empty:
            logger.warning("⚠️ У базі немає прогнозу погоди на майбутнє.")
            return None
            
        # Вказуємо колонку 'target_time'
       # ПРАВИЛЬНО: вказуємо назву колонки ['target_time']
        df_future['target_time'] = pd.to_datetime(df_future['target_time'])
        
        # ПРАВИЛЬНО: звертаємось до колонки, а не до всього DataFrame
        df_future['hour'] = df_future['target_time'].dt.hour
        
        # ПРАВИЛЬНО: вибираємо колонки для моделі через список
        features = ['hour', 'temperature_c', 'cloud_cover_pct', 'solar_radiation_w_m2']
        
        # Перевірка на випадок старих назв у базі
        if 'temperature_c' not in df_future.columns:
            features = ['hour', 'temp_c', 'cloud_cover_pct', 'solar_rad_w_m2']

        X_future = df_future[features].fillna(0)
        
        # Генеруємо масив прогнозів
        predictions = model.predict(X_future)
        
        # Пакуємо результати у список
        results = []
        # Безпечний спосіб через zip
        for target_time_val, pred_val in zip(df_future['target_time'], predictions):
            target_t_str = target_time_val.strftime('%Y-%m-%d %H:%M:%S')
            results.append((target_t_str, float(pred_val), model_version))
            
        return results
    
    except Exception as e:
        logger.error(f"❌ Помилка під час генерації прогнозу: {e}", exc_info=True)
        return None