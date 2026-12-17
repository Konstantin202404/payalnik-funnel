# Инструкции для агента

- Цель и границы — из `PROJECT_BRIEF.md`; результаты проверок — в `ACCEPTANCE.md`. Источник идей v2 — отзыв преподавателя (см. README «Что нового»).
- Перед изменениями изучи `service.py`, `server.py`, `web/`, тесты. Покажи план и способ проверки.

## Пути
- `service.py` — домен: услуги (единый источник цен), слоты (`list_slots` — один агрегатный запрос), атомарная бронь `book`, `cancel_booking`, заявки `create_lead`/`list_leads`, проверки `normalize_name/contact`.
- `server.py` — HTTP (stdlib): статика, API, health, админ-авторизация (cookie HttpOnly), отмена.
- `run_container.py` — запуск в контейнере на `0.0.0.0`.
- `web/` — `index.html`+`landing.js` (заявка), `booking.html`+`booking.js` (запись), `admin.html`+`admin.js` (панель), `style.css` (тёплая палитра).
- `tests/test_service.py` — автотесты домена.
- `runtime/` — база SQLite (в git/образ не входит).

## Команды
- Запуск: `python server.py` → http://127.0.0.1:8795 (`/`, `/booking`, `/admin`).
- Тесты: `python -m unittest discover -s tests -v`.
- Docker: `docker build -t payalnik-funnel:latest .` и запуск с томом `funnel_runtime`.

## Правила
- Сохраняй работающий основной сценарий; небольшие правки + повторная проверка.
- Лимит мест — серверно и атомарно (`BEGIN IMMEDIATE`), не на клиенте. Цену услуги берёт сервер, не клиент.
- Доступность обязательна: `required`, `autofocus` первого поля, `aria-invalid`, `focus-visible`, понятные ошибки рядом с полем.
- Без инлайн-стилей и скриптов (CSP `default-src 'self'`).
- Не добавляй функции вне `PROJECT_BRIEF.md` (оплата, уведомления, роли — отложены).
- Ввод выводится как текст (`textContent`), не как HTML/код.
- Секреты/пароли/`.env` и реальные персональные данные не выводи и не включай в сдаваемые файлы. Пароль админки — только через `ADMIN_PASSWORD`.
- Публикация и доступы — только по отдельной команде пользователя.
