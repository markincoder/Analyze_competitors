# Мониторинг конкурентов - AI Ассистент

## Overview
MVP веб-приложение для анализа конкурентной среды с помощью AI (GPT-4o-mini). Позволяет анализировать тексты, изображения, парсить сайты и сравнивать их между собой.

## Project Architecture
- **Backend**: Python 3.11 + FastAPI (порт 8000)
- **Frontend**: Vanilla HTML/CSS/JS (статика обслуживается FastAPI)
- **AI**: OpenAI GPT-4o-mini через ProxyAPI
- **Desktop**: PyQt6 (отдельное приложение)
- **Конфигурация**: .env файл (PROXY_API_KEY, OPENAI_MODEL и др.)

## Key Files
- `run.py` — точка входа, запуск uvicorn
- `backend/main.py` — FastAPI приложение, все эндпоинты
- `backend/config.py` — настройки через pydantic-settings
- `backend/services/openai_service.py` — работа с OpenAI API
- `backend/services/parser_service.py` — парсинг сайтов (Selenium + BS4)
- `backend/services/history_service.py` — хранение истории в JSON
- `frontend/` — веб-интерфейс (index.html, styles.css, app.js)

## Recent Changes
- 2026-02-16: Обновлён README.md — добавлены разделы задача/решение, подробный стек технологий

## User Preferences
- Язык общения: русский
- README описывается простым языком
