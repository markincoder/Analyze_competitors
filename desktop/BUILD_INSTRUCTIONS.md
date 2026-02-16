# 📦 Инструкция по сборке .exe файла

## Предварительные требования

1. Установите все зависимости:
```bash
cd desktop
pip install -r requirements.txt
```

2. Убедитесь, что в корне проекта есть файл `.env` с настройками:
```env
PROXY_API_KEY=your_api_key_here
OPENAI_MODEL=gpt-4o-mini
OPENAI_VISION_MODEL=gpt-4o-mini
```

## Сборка

### Вариант 1: Использование build.py

```bash
cd desktop
python build.py
```

После сборки файл `CompetitorMonitor.exe` будет в папке `desktop/dist/`.

### Вариант 2: Прямой вызов PyInstaller

```bash
cd desktop
pyinstaller --name CompetitorMonitor --onefile --windowed --noconfirm --clean main.py
```

## Структура после сборки

```
desktop/
├── dist/
│   └── CompetitorMonitor.exe  # ← Готовый .exe файл
├── build/                     # Временные файлы сборки
└── CompetitorMonitor.spec     # Спецификация PyInstaller
```

## Использование .exe файла

1. Скопируйте `CompetitorMonitor.exe` в любое место
2. Убедитесь, что рядом с .exe файлом есть файл `.env` с настройками API
3. Запустите `CompetitorMonitor.exe`

**Примечание:** 
- Файл `history.json` будет создаваться в той же директории, где запущен .exe
- Для работы парсинга сайтов требуется установленный Chrome браузер
- Размер .exe файла может быть 100-200 MB (включает все зависимости)

## Очистка артефактов сборки

```bash
python build.py clean
```

Или вручную удалите папки `build/`, `dist/` и файл `*.spec`.

## Решение проблем

### Ошибка "ModuleNotFoundError"

Если при запуске .exe возникает ошибка импорта модулей, добавьте недостающие модули в `build.py` в секцию `--hidden-import`.

### Ошибка "Failed to execute script"

Проверьте, что:
- Все зависимости установлены
- Файл `.env` настроен правильно
- Chrome браузер установлен (для парсинга)

### Большой размер .exe

Это нормально - файл включает все зависимости Python и библиотеки. Для уменьшения размера можно использовать `--onedir` вместо `--onefile`, но тогда потребуется папка с файлами.

