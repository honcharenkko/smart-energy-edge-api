import logging
import os
import sys
from logging.handlers import RotatingFileHandler

# Определяем путь к папке logs в корне проекта
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOGS_DIR = os.path.join(BASE_DIR, "logs")

# Автоматически создаем папку logs, если её нет
os.makedirs(LOGS_DIR, exist_ok=True)

def setup_logger(name="smart_edge"):
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG) # Собираем абсолютно все события

    # Предотвращаем дублирование логов при перезагрузке сервера
    if logger.handlers:
        return logger

    # Формат сообщения: Время | Уровень | Модуль:Функция | Сообщение
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(module)s:%(funcName)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 1. Вывод в консоль (только INFO и выше)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    # 2. Общий файл логов (DEBUG и выше, с ротацией по 5 МБ)
    file_handler = RotatingFileHandler(
        os.path.join(LOGS_DIR, "app.log"),
        maxBytes=5*1024*1024,
        backupCount=3,
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    # 3. Файл только для критичных ошибок (ERROR и выше)
    error_handler = RotatingFileHandler(
        os.path.join(LOGS_DIR, "errors.log"),
        maxBytes=5*1024*1024,
        backupCount=3,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)

    # Подключаем обработчики к нашему логгеру
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    logger.addHandler(error_handler)

    return logger

# Создаем глобальный инстанс логгера, который будем импортировать в другие файлы
logger = setup_logger()