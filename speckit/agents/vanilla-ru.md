# Проект

Семейный список покупок: бэкенд на FastAPI в `app/`, фронтенд на обычных HTML/CSS/JS в `static/`. Работа идёт по Spec Kit: его скрипты и шаблоны — в `.specify/`, документы — в `specs/`.

## Пути

- Корень проекта — текущая рабочая папка. Используй пути относительно него, через прямой слеш: `app/main.py`, `specs/001-us-01/plan.md`, `.specify/scripts/bash/setup-plan.sh`.
- Никогда не используй пути вне корня проекта: никаких `..` и абсолютных путей за его пределы.
- `.specify/` — скрытая папка: поиск файлов может её пропустить, поэтому открывай её файлы по точному пути.
- Запускай скрипты Spec Kit через bash из корня проекта: `bash .specify/scripts/bash/<script>.sh ...`.
- Запускай Python как `python`; пакеты из `requirements.txt` установлены.

## Структура

```text
app/
  main.py      экземпляр FastAPI `app`; запускается как `uvicorn app.main:app` из корня проекта
  db.py        подключение к SQLite: get_db()
  routes.py    маршруты API: APIRouter с префиксом /api, подключён в main.py
static/
  index.html, app.js, style.css
tests/         собственные тесты проекта, если есть
specs/         документы Spec Kit, папка на фичу
stories/       stories и CONTRACT.md (только чтение)
```

Папок `src/` и `backend/` нет.
