"""
Конфигурация приложения
"""
import os
import logging
import sys
from pathlib import Path
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

# Всегда грузим .env из папки проекта, независимо от текущей рабочей директории
_project_root = Path(__file__).resolve().parent.parent
_env_path = _project_root / ".env"
load_dotenv(_env_path)

# === Настройка логирования ===
def setup_logging():
    """Настройка логирования для всего приложения"""
    log_format = "%(asctime)s | %(levelname)-8s | %(name)-25s | %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"
    
    # Основной логгер
    logging.basicConfig(
        level=logging.INFO,
        format=log_format,
        datefmt=date_format,
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    # Уменьшаем логи от сторонних библиотек
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("selenium").setLevel(logging.WARNING)
    logging.getLogger("WDM").setLevel(logging.WARNING)
    
    return logging.getLogger("competitor_monitor")

# Инициализация логгера
logger = setup_logging()


def _clean_api_key(value: str) -> str:
    """Убирает BOM, пробелы, кавычки — частые причины 401 при копировании из браузера."""
    if not value:
        return ""
    s = value.strip().strip('"\'')
    if s.startswith("\ufeff"):
        s = s[1:]
    return s.strip()


class Settings(BaseSettings):
    """Настройки приложения"""

    # ProxyAPI (OpenAI-совместимый)
    proxy_api_key: str = ""
    proxy_api_base_url: str = "https://api.proxyapi.ru/openai/v1"
    openai_model: str = "gpt-4o-mini"
    openai_vision_model: str = "gpt-4o-mini"

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # История
    history_file: str = "history.json"
    max_history_items: int = 10

    # Парсер
    parser_timeout: int = 10
    parser_user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

    # Сравнение сайтов (URL по умолчанию)
    compare_site1_url: str = ""
    compare_site2_url: str = ""

    class Config:
        env_file = str(_env_path)
        extra = "ignore"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.proxy_api_key = _clean_api_key(self.proxy_api_key)


settings = Settings()

# Диагностика ключа при старте (чтобы убедиться, что подхватился нужный .env)
if settings.proxy_api_key:
    k = settings.proxy_api_key
    logger.info(f"PROXY_API_KEY загружен: длина={len(k)}, окончание=...{k[-4:]}")
else:
    logger.warning("PROXY_API_KEY пуст! Проверьте файл .env и переменную PROXY_API_KEY")

