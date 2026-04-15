import time
import json
import random
import paho.mqtt.client as mqtt

# Налаштування твого MQTT брокера (Mosquitto)
BROKER = "127.0.0.1" # Локальний хост (зміни на IP, якщо брокер на іншій машині)
PORT = 1883
TOPIC = "smartlab/kpi/telemetry" # Топік має співпадати з тим, що в app/mqtt_client.py

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print(f"✅ Успішно підключено до MQTT брокера {BROKER}")
    else:
        print(f"❌ Помилка підключення, код: {rc}")

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, "Tesla_Lab_Simulator")
client.on_connect = on_connect

try:
    client.connect(BROKER, PORT, 60)
    client.loop_start()
except Exception as e:
    print(f"❌ Не вдалося знайти MQTT брокер за адресою {BROKER}:{PORT}. Він запущений?")
    exit(1)

print(f"🚀 Запуск симулятора датчиків. Відправка кожні 5 секунд у топік '{TOPIC}'...")
print("Натисніть Ctrl+C для зупинки.\n")

try:
    while True:
        # Логіка дня/ночі для реалістичності прямо зараз
        hour = time.localtime().tm_hour
        is_day = 8 <= hour <= 18

        payload = {
            "pzem_power_w": round(random.uniform(300, 800) if is_day else random.uniform(50, 150), 2),
            "pzem_voltage_v": round(random.uniform(220, 235), 1),
            "ina_power_w": round(random.uniform(50, 300) if is_day else 0, 2),
            "ina_voltage_v": round(random.uniform(12.5, 14.4), 1),
            "battery_soc_est": round(random.uniform(80, 100), 1)
        }

        # Відправляємо JSON у брокер
        client.publish(TOPIC, json.dumps(payload))
        print(f"📡 Відправлено: {payload}")
        
        time.sleep(5) # Інтервал відправки - 5 секунд

except KeyboardInterrupt:
    print("\n🛑 Симулятор зупинено користувачем.")
    client.loop_stop()
    client.disconnect()