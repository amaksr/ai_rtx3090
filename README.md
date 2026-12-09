# SDD для маленьких моделей: Claude vs RTX 3090

Эксперимент в области Spec Driven Development (Spec Kit): какого размера должны быть user stories и спеки, чтобы с ними справлялась локальная модель на RTX 3090.

**Статус:** окружение готово, проверка tool calling пройдена; следующий шаг — user stories и приёмочные тесты.

## Вопрос

Какой максимальный размер user story локальная модель закрывает не менее чем в 2 прогонах из 3, не более чем за 3 попытки в каждом? Размер меряем в токенах спеки и числе acceptance-критериев.

## Условия

- Железо: RTX 3090 (24 ГБ VRAM), Ollama 0.40.16 в Docker на отдельной машине в локальной сети
- Локальные модели (версии зафиксированы 2026-12-09, до конца эксперимента не обновляем):
  - `qwen3-coder:latest` — 30.5B, Q4_K_M, 18.6 ГБ, дайджест `06c1097efce0`
  - `gpt-oss:20b` — 20.9B, MXFP4, 13.8 ГБ, дайджест `f38aa0c53da5`
  - ~~`qwen2.5-coder:14b`~~ — выбыла: не прошла проверку tool calling (см. ниже)
- Контекст: 32768 токенов, пишется в лог; обе модели при нём целиком на GPU (`gpt-oss` 12.9 ГБ, `qwen3-coder` 21.7 ГБ). OpenCode ходит в Ollama через OpenAI-совместимый API, где размер контекста задаёт сервер, а не запрос
- Агент-харнесс для локальной модели: OpenCode 2.2.7, конфиг [opencode.json](opencode.json), запуск `opencode run --standalone --auto` из venv проекта
- Spec Kit (`specify`) 0.12.14
- Проверка tool calling ([scripts/smoke_test.py](scripts/smoke_test.py), 2026-12-09, задача «создай `add.py`, тест к нему, запусти pytest»):
  - `gpt-oss:20b` — прошла, 43 с, тест зелёный
  - `qwen3-coder:latest` — прошла, 92 с, тест зелёный
  - `qwen2.5-coder:14b` — не прошла ни разу из трёх попыток: печатает вызовы инструментов текстом в блоке JSON вместо tool call
  - логи — в [runs/smoke/](runs/smoke/)
- Оркестратор и эталон: Claude Code

## Приложение

Семейный шоппинг-лист: члены семьи в течение недели отмечают, что купить, один человек едет в магазин и отмечает купленное.

- MVP: один веб-клиент, REST-бэкенд, SQLite
- Бэкенд: Python 3.13, FastAPI, pydantic 2, `sqlite3` из стандартной библиотеки, без ORM
- Фронтенд, два варианта на одних и тех же stories и одном бэкенде:
  - `vanilla` — статические HTML, CSS и JS без сборки
  - `react` — React + Vite на JavaScript (JSX), без TypeScript; собранный `dist/` отдаёт FastAPI. Каркас (`package.json`, `package-lock.json`, `vite.config.js`) готовит Claude и замораживает
- Приёмочные тесты, общие для обоих вариантов:
  - API — pytest и httpx поверх HTTP против запущенного сервера
  - UI — Playwright (pytest-playwright, headless Chromium). Тесты ищут элементы по подписям и ролям (`get_by_label`, `get_by_role`), а не по разметке; нужные подписи кнопок и полей заданы в самой story
  - для `react` дополнительно должна проходить `npm run build`
- Окружение: отдельный `.venv` в репо (Python 3.13.13, `uv`), версии закреплены в [requirements.txt](requirements.txt); не общий `~/.venv`
- Запрещено моделям (в constitution Spec Kit): pydantic v1, SQLAlchemy, установка новых пакетов pip и npm (в том числе роутеров, state-менеджеров и CSS-фреймворков)
- Не входит: нативные клиенты, realtime-синхронизация, авторизация

## Протокол

1. Claude пишет user stories и black-box приёмочные тесты (API). После этого они заморожены.
2. Claude в отдельной сессии делает reference-имплементацию через Spec Kit. Она подтверждает, что stories и тесты выполнимы.
3. Локальная модель проходит по каждой story этапы Spec Kit: specify → plan → tasks → implement.
4. Story закрыта, если проходят её приёмочные тесты. Тесты, написанные самой моделью, не считаются.
5. Провал — это красные тесты, таймаут или зацикливание. После 3 провалов Claude делит story на 2+ меньших, и они идут с шага 3. Глубина разбиения — не более 3.
6. Claude не правит код и спеки локальной модели, он только делит stories и ведёт лог.

Протокол повторяется для каждой пары «модель × вариант фронтенда», так что видно, насколько React сдвигает посильный размер story.

Контроль: тот же набор stories локальная модель проходит без разбиений — это нижняя граница.

## Лог

`runs/<дата>-<модель>.jsonl`, одна строка на попытку:

`story_id`, `parent_id`, `depth`, `model`, `frontend`, `num_ctx`, `stage`, `attempt`, `outcome`, `spec_tokens`, `criteria_count`, `duration_s`, `local_tokens`, `claude_tokens`, `note`

`claude_tokens` нужны, чтобы посчитать цену оркестрации и сравнить её с ценой reference.

## Структура репо

- `stories/` — user stories и приёмочные тесты
- `reference/<вариант>/` — имплементация Claude (`vanilla`, `react`)
- `local/<модель>/<вариант>/` — спеки и код локальных моделей
- `runs/` — логи, коммитятся в репо
- `scripts/` — скрипты запуска

## Как повторить

Нужно: GPU с 24 ГБ VRAM, [Ollama](https://ollama.com), [uv](https://docs.astral.sh/uv/), Node.js 24, [OpenCode](https://opencode.ai) 2.2.7.

1. На машине с Ollama: задать контекст `OLLAMA_CONTEXT_LENGTH=32768` и скачать модели (`ollama pull gpt-oss:20b`, `ollama pull qwen3-coder`). Сверить дайджесты с разделом «Условия» (`ollama list`): с другой версией модели результаты несравнимы.
2. В клоне репо: `uv venv .venv --python 3.13` и `uv pip install --python .venv -r requirements.txt`, затем активировать venv и поставить браузер для UI-тестов: `python -m playwright install chromium`.
3. Указать адрес Ollama: `export OLLAMA_URL=http://<host>:11434` (PowerShell: `$env:OLLAMA_URL = "..."`).
4. Проверить tool calling: `python scripts/smoke_test.py gpt-oss:20b`. Должно быть `PASS`.

Работу Claude-оркестратора точно не повторить: она недетерминирована. Поэтому все stories, включая полученные разбиением, лежат в `stories/` — на них можно прогнать локальные модели без Claude.

## Результат

- Таблица «модель × вариант фронтенда → посильный размер story» и дерево разбиений
- Статья на Хабр или видео (например, через lesson2video); формат уточняется по собранному логу
