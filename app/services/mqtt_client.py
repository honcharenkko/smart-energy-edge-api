import json
import sqlite3
import paho.mqtt.client as mqtt
from datetime import datetime

# Імпортуємо наш логгер та налаштування
from app.core.logger import logger
from app.core.config import MQTT_BROKER, MQTT_PORT, MQTT_TOPIC, DB_PATH

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        logger.info(f"📡 Підключено до MQTT брокера. Слухаємо топік: {MQTT_TOPIC}")
        client.subscribe(MQTT_TOPIC)
    else:
        logger.error(f"❌ Помилка підключення до брокера. Код: {rc}")

def on_disconnect(client, userdata, rc):
    if rc != 0:
        logger.warning("⚠️ Неочікувано втрачено зв'язок з MQTT брокером. Спроба автоматичного перепідключення...")
    else:
        logger.info("🔌 Відключено від MQTT брокера.")

def on_message(client, userdata, msg):
    try:
        # 1. Розпаковуємо JSON, який прийшов від симулятора
        payload_str = msg.payload.decode('utf-8')
        data = json.loads(payload_str)
        
        # Виводимо в лог
        logger.info(f"📥: Споживання {data.get('pzem_power_w')} Вт, Сонце {data.get('ina_power_w')} Вт")

        # 2. Відкриваємо базу і записуємо (окремий try-except для безпеки БД)
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            cursor.execute("""
                INSERT INTO sensor_telemetry 
                (timestamp, pzem_power_w, pzem_voltage_v, ina_power_w, ina_voltage_v, battery_soc_est) 
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                timestamp,
                data.get("pzem_power_w", 0),
                data.get("pzem_voltage_v", 0),
                data.get("ina_power_w", 0),
                data.get("ina_voltage_v", 0),
                data.get("battery_soc_est", 0)
            ))
            
            conn.commit()
        except sqlite3.Error as e:
            logger.error(f"❌ Помилка БД при записі телеметрії: {e}", exc_info=True)
        finally:
            if conn:
                conn.close()

    except json.JSONDecodeError as e:
        logger.error(f"❌ Помилка парсингу JSON з MQTT (можливо биті дані): {e}", exc_info=True)
    except Exception as e:
        logger.error(f"❌ Неочікувана помилка обробки MQTT повідомлення: {e}", exc_info=True)

def start_mqtt():
    try:
        # Використовуємо VERSION1, як і в симуляторі
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, "FastAPI_Server")
        client.on_connect = on_connect
        client.on_disconnect = on_disconnect
        client.on_message = on_message
        
        # Підключаємось використовуючи константи з config
        client.connect(MQTT_BROKER, MQTT_PORT, 60)
        client.loop_start()
        logger.info("🔄 MQTT клієнт запущено у фоновому режимі.")
    except Exception as e:
        logger.critical(f"🔥 КРИТИЧНА ПОМИЛКА запуску MQTT клієнта: {e}", exc_info=True)