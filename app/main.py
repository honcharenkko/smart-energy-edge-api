from fastapi import FastAPI
from contextlib import asynccontextmanager
from apscheduler.schedulers.background import BackgroundScheduler
from app.core.logger import logger
from app.core.config import (
    INTERVAL_WEATHER_MIN, 
    INTERVAL_FUTURE_MIN, 
    INTERVAL_PREDICTION_MIN, 
    INTERVAL_BACKFILL_MIN,
    TEST_MODE,
    INTERVAL_EVALUATION_MIN
)
from app.db.database import init_db, save_prediction
from app.services.weather import fetch_and_save_weather, fetch_future_weather
from app.services.mqtt_client import start_mqtt
from app.services.ml_pipeline import train_model, make_prediction, evaluate_models
from app.services.backfill_weather import run_backfill
from app.api.routes import api_router, ui_router


scheduler = BackgroundScheduler()


# ==========================================
# ФОНОВІ ЗАДАЧІ (CRON JOBS)
# ==========================================

def prediction_job():
    logger.info("🔄 Запуск циклу прогнозування...")
    try:
        results = make_prediction() 
        
        if not results:
            logger.warning("⚠️ Даних для прогнозу немає. Можливий запуск навчання...")
            if train_model():
                results = make_prediction()
                
        if results:
            for res in results:
                target_time, predicted_power, model_ver = res
                save_prediction(target_time, predicted_power, model_ver)
                
            logger.info(f"🔮 Збережено {len(results)} точок прогнозу в майбутнє (Версія: {results}).")
    except Exception as e:
        logger.error(f"❌ Помилка під час прогнозування: {e}", exc_info=True)
        
def maintenance_job():
    logger.info("🛠 Запуск системної перевірки (Backfill)...")
    try:
        run_backfill()
    except Exception as e:
        logger.error(f"❌ Помилка під час Backfill: {e}", exc_info=True)

def weather_forecast_job():
    logger.info("🌤 Оновлення локального кешу погоди на майбутнє...")
    try:
        fetch_future_weather()
    except Exception as e:
        logger.error(f"❌ Помилка оновлення прогнозу погоди: {e}", exc_info=True)



# ==========================================
# ЖИТТЄВИЙ ЦИКЛ ДОДАТКУ
# ==========================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 Ініціалізація запуску сервера...")
    try:
        init_db()
        mode = "ТЕСТОВИЙ (Швидкий)" if TEST_MODE else "ПРОДАКШЕН (Реальний)"
        logger.info(f"✅ Базу даних ініціалізовано! Режим: {mode}")
        
        start_mqtt()
        fetch_and_save_weather()
        fetch_future_weather()
        maintenance_job()
        
        # 3. Додаємо misfire_grace_time (дозволяємо запізнюватись на 60 сек без помилок)
        scheduler.add_job(fetch_and_save_weather, 'interval', minutes=INTERVAL_WEATHER_MIN, misfire_grace_time=60)
        scheduler.add_job(weather_forecast_job, 'interval', minutes=INTERVAL_FUTURE_MIN, misfire_grace_time=60)
        scheduler.add_job(prediction_job, 'interval', minutes=INTERVAL_PREDICTION_MIN, misfire_grace_time=60)
        scheduler.add_job(maintenance_job, 'interval', minutes=INTERVAL_BACKFILL_MIN, misfire_grace_time=60)
        scheduler.add_job(evaluate_models, 'interval', minutes=INTERVAL_EVALUATION_MIN)
        
        scheduler.start()
        logger.info("⏱ Планувальник задач успішно запущено.")
    except Exception as e:
        logger.critical(f"🔥 КРИТИЧНА ПОМИЛКА під час запуску: {e}", exc_info=True)
    
    yield
    
    scheduler.shutdown()
    logger.info("🛑 Сервер зупинено. Планувальник вимкнено.")

# ==========================================
# ІНІЦІАЛІЗАЦІЯ FASTAPI ТА ПІДКЛЮЧЕННЯ РОУТІВ
# ==========================================

app = FastAPI(
    title="⚡ Smart Energy Edge API",
    lifespan=lifespan,
    description="""
    Публічний API для клієнтської частини (Frontend).
    
    Надає доступ до актуальних ML-прогнозів енергоспоживання лабораторії.
    """,
    version="1.0.0",
    contact={"name": "Гончаренко Микита ТВ-51МП (Backend & ML Engineer)"},
    openapi_tags=[{"name": "Client API", "description": "Методи для отримання даних на клієнтську частину"}]
)

# Підключаємо винесені роути (окремо API, окремо UI)
app.include_router(api_router, prefix="/api")
app.include_router(ui_router)

