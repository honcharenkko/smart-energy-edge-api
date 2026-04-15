from fastapi import APIRouter
from fastapi.responses import HTMLResponse
import sqlite3
import os
from app.core.config import DB_PATH, LOGS_DIR
from app.core.logger import logger

# 1. Роутер для клієнтського та системного API
api_router = APIRouter()

# 2. Роутер для візуального інтерфейсу (Дашборд)
ui_router = APIRouter()



# ==========================================
# ПУБЛІЧНЕ API (Для Фронтенду)
# ==========================================
@api_router.get("/status", tags=["Client API"], summary="Перевірка статусу бекенду")
def read_root():
    logger.info("Отримано запит на перевірку статусу системи (/)")
    return {"status": "Онлайн", "project": "SmartEnergy Edge MVP"}


@api_router.get("/predictions/latest", tags=["Client API"], summary="Отримати прогноз споживання на 24 години")
def get_latest_predictions():
    """🔮 Отримати актуальний прогноз на 24 години для графіка"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # ВИПРАВЛЕНО: Додали GROUP BY target_time і AVG() для згладжування
        cursor.execute("""
            SELECT target_time, AVG(predicted_power_w) 
            FROM model_predictions 
            GROUP BY target_time
            ORDER BY target_time DESC 
            LIMIT 24
        """)
        rows = cursor.fetchall()
        conn.close()
        
        # Сортуємо від найстарішого до найновішого для графіка
        rows.reverse() 
        
        times = [row[0][11:16] for row in rows] # Беремо тільки години (HH:MM)
        powers = [round(row[1], 1) for row in rows] # Округлюємо середнє значення
        
        return {"times": times, "powers": powers}
    except Exception as e:
        return {"error": str(e)}



# ==========================================
# ПРИВАТНЕ API (Сховане з документації)
# ==========================================

@api_router.get("/stats", include_in_schema=False)
def get_system_stats():
    """📊 Отримати статистику наповненості Бази Даних"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Рахуємо рядки в таблицях
        telemetry = cursor.execute("SELECT COUNT(*) FROM sensor_telemetry").fetchone()[0]
        weather = cursor.execute("SELECT COUNT(*) FROM weather_log").fetchone()[0]
        predictions = cursor.execute("SELECT COUNT(*) FROM model_predictions").fetchone()[0]
        
        # Дістаємо останню похибку моделі
        try:
            last_mae = cursor.execute("SELECT mae_score FROM model_evaluations ORDER BY id DESC LIMIT 1").fetchone()[0]
            last_mae = round(last_mae, 2)
        except:
            last_mae = "Ще не оцінено"
            
        conn.close()
        
        return {
            "telemetry_rows": telemetry,
            "weather_rows": weather,
            "predictions_rows": predictions,
            "last_model_mae": last_mae
        }
    except Exception as e:
        return {"error": str(e)}

@api_router.get("/logs", include_in_schema=False)
def get_recent_logs(lines: int = 20):
    """📜 Отримати останні рядки системного логу"""
    # Шукаємо найновіший файл логу в папці logs
    try:
        log_files = [os.path.join(LOGS_DIR, f) for f in os.listdir(LOGS_DIR) if f.endswith('.log')]
        if not log_files:
            return {"logs": ["Лог файли не знайдені."]}
            
        latest_log = max(log_files, key=os.path.getctime)
        
        with open(latest_log, "r", encoding="utf-8") as f:
            all_lines = f.readlines()
            return {"logs": all_lines[-lines:]} # Беремо останні N рядків
    except Exception as e:
        return {"error": str(e)}



# ==========================================
# ДАШБОРД (UI)
# ==========================================

@ui_router.get("/dashboard", include_in_schema=False)
async def get_dashboard():
    """Інженерна HTML-панель моніторингу"""
    html_content = """
    <!DOCTYPE html>
    <html lang="uk">
    <head>
        <meta charset="UTF-8">
        <title>Інженерний Дашборд - Smart Energy</title>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            body { font-family: monospace; background-color: #1e1e1e; color: #d4d4d4; margin: 0; padding: 20px; }
            h1 { color: #569cd6; border-bottom: 1px solid #444; padding-bottom: 10px; }
            .grid { display: flex; gap: 20px; margin-bottom: 20px; }
            .box { background: #252526; padding: 15px; border: 1px solid #333; border-radius: 5px; flex: 1; }
            .box h2 { color: #ce9178; font-size: 16px; margin-top: 0; }
            .stat-line { margin: 5px 0; font-size: 14px; }
            .stat-value { color: #b5cea8; font-weight: bold; }
            .log-console { background: #000; padding: 10px; height: 200px; overflow-y: scroll; font-size: 12px; color: #4af626; border: 1px solid #333; }
            .chart-wrapper { background: #252526; padding: 15px; border: 1px solid #333; border-radius: 5px; height: 300px; }
        </style>
    </head>
    <body>
        <h1>⚙️ Smart Energy Edge - Control Panel</h1>
        
        <div class="grid">
            <div class="box">
                <h2>📊 Стан Бази Даних (SQLite)</h2>
                <div id="db-stats">Завантаження...</div>
            </div>
            
            <div class="box" style="flex: 2;">
                <h2>📜 Останні події системи (app.log)</h2>
                <div class="log-console" id="log-console">Завантаження...</div>
            </div>
        </div>

        <div class="chart-wrapper">
            <canvas id="predictionChart"></canvas>
        </div>

        <script>
            // 1. Отримуємо статистику БД
            fetch('/api/stats')
                .then(r => r.json())
                .then(data => {
                    document.getElementById('db-stats').innerHTML = `
                        <div class="stat-line">📡 Телеметрія (рядків): <span class="stat-value">${data.telemetry_rows}</span></div>
                        <div class="stat-line">🌤 Погода (рядків): <span class="stat-value">${data.weather_rows}</span></div>
                        <div class="stat-line">🔮 Прогнози (рядків): <span class="stat-value">${data.predictions_rows}</span></div>
                        <div class="stat-line">⚖️ Похибка моделі (MAE): <span class="stat-value" style="color:#dcdcaa">${data.last_model_mae} Вт</span></div>
                    `;
                });

            // 2. Отримуємо логи
            fetch('/api/logs?lines=15')
                .then(r => r.json())
                .then(data => {
                    const consoleDiv = document.getElementById('log-console');
                    if (data.logs) {
                        consoleDiv.innerHTML = data.logs.join('<br>');
                        consoleDiv.scrollTop = consoleDiv.scrollHeight; // Скролимо вниз
                    }
                });

            // 3. Малюємо графік з реальних прогнозів
            fetch('/api/predictions/latest')
                .then(r => r.json())
                .then(data => {
                    const ctx = document.getElementById('predictionChart').getContext('2d');
                    new Chart(ctx, {
                        type: 'line',
                        data: {
                            labels: data.times || ['-'],
                            datasets: [{
                                label: 'Прогноз споживання (Вт)',
                                data: data.powers || [0],
                                borderColor: '#569cd6',
                                backgroundColor: 'rgba(86, 156, 214, 0.2)',
                                fill: true,
                                tension: 0.3
                            }]
                        },
                        options: {
                            responsive: true, maintainAspectRatio: false,
                            scales: { y: { beginAtZero: true, grid: { color: '#444' } }, x: { grid: { color: '#444' } } },
                            plugins: { legend: { labels: { color: '#d4d4d4' } } }
                        }
                    });
                });
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content, status_code=200)