# e.car — Автоматизация отчётов

Прототип сервиса, который автоматизирует подготовку управленческой аналитики по задачам из Kaiten.



```
Отчёт из xlsx → Парсинг в JSON → OpenAI API (GPT-анализ) → Аналитический отчёт (.xlsx) + Презентация (.pptx)
```

**Входные данные:** Экспорт задач из (файл `пример_отчета.xlsx`).

**Выходные данные:**
- `отчет_аналитика.xlsx` — таблица с группировкой по дилерам и меткам задач: количество задач, среднее/общее время выполнения (без учёта выходных), процент задач с выходными, ответственные.
- `отчет_презентация.pptx` — презентация в фирменном стиле e.car (1 слайд = 1 дилер с таблицей и мини-выводом).

## Запуск

Linux/macOS:

```bash
# Интерактивный запуск через sh:
# - проверит Python/Node/npm и зависимости;
# - запросит OPENAI_API_KEY, если его нет в .env;
# - предложит выбор модели;
# - предложит выбор входного файла.
sh run.sh
```

Windows (`cmd`/PowerShell):

```bat
run.bat
```

Опционально можно передать параметры без диалогов (Linux/macOS):

```bash
sh run.sh --non-interactive \
  --api-key "$OPENAI_API_KEY" \
  --model gpt-4o-mini \
  --input input/пример_отчета.xlsx
```

Опционально можно передать параметры без диалогов (Windows):

```bat
run.bat --non-interactive --api-key "%OPENAI_API_KEY%" --model gpt-4o-mini --input input\пример_отчета.xlsx
```

Альтернатива: можно запускать Python CLI напрямую:

```bash
python3 src/cli.py
```

Или полностью вручную по шагам:

```bash
pip install -r requirements.txt
npm install
python3 src/parse_report_to_json.py input/пример_отчета.xlsx output/tasks.json
python3 src/analyze_with_openai.py output/tasks.json output/dealers.json
python3 src/build_xlsx_from_json.py output/dealers.json output/отчет_аналитика.xlsx
node src/generate_pptx.js
```

`run.sh`:
- основная точка входа через `sh`;
- делегирует запуск в `src/cli.py`, передавая все аргументы;
- работает как `sh run.sh ...`, так и `./run.sh ...`.

`run.bat`:
- основная точка входа для Windows (`cmd`/PowerShell);
- создает/проверяет `.venv` и `pip`;
- делегирует запуск в `src/cli.py`, передавая все аргументы.

`src/cli.py`:
- кроссплатформенный (Windows/macOS/Linux);
- проверяет ОС и наличие `python/node/npm` с подсказками по установке;
- проверяет Python-зависимости из `requirements.txt`;
- проверяет Node-зависимость `pptxgenjs`;
- работает с `.env` (`OPENAI_API_KEY`, `OPENAI_MODEL`);
- запускает пайплайн: `src/parse_report_to_json.py` → `src/analyze_with_openai.py` → `src/build_xlsx_from_json.py` → `src/generate_pptx.js`.

## Структура проекта

```
├── run.sh                  # Точка входа — запускает весь пайплайн
├── run.bat                 # Точка входа для Windows
├── src/
│   ├── cli.py                  # Новый интерактивный кроссплатформенный CLI-раннер
│   ├── parse_report_to_json.py # Парсинг входного xlsx в JSON
│   ├── analyze_with_openai.py  # Нормализация дилеров + аналитика через OpenAI API
│   ├── build_xlsx_from_json.py # Сборка итогового Excel из JSON, который вернул GPT
│   └── generate_pptx.js        # Генерация презентации из JSON
├── assets/
│   └── bg_dark.png             # Фоновое изображение для слайдов
├── input/                  # Входные файлы
│   └── пример_отчета.xlsx
├── output/                 # Результаты
│   ├── отчет_аналитика.xlsx
│   ├── отчет_презентация.pptx
│   ├── tasks.json          # Промежуточный JSON после парсинга входного xlsx
│   └── dealers.json        # JSON, который вернул GPT для генерации отчетов
└── README.md
```

## Что реализовано

- **Парсинг входного xlsx в JSON** — задачи из отчета конвертируются в `output/tasks.json`.
- **Нормализация дилеров через OpenAI** — синонимы/опечатки приводятся к единому названию в API-этапе.
- **Аналитика через OpenAI** — группировка по меткам, расчет времени без выходных, метрики по каждому дилеру.
- **Формирование xlsx** — `output/отчет_аналитика.xlsx` строится из JSON, который вернул GPT.
- **Генерация pptx** — `output/отчет_презентация.pptx` создается из `output/dealers.json`.


## Зависимости

- Python 3.8+ с `openpyxl`, `pandas`, `openai`
- Node.js 14+ с `pptxgenjs`
