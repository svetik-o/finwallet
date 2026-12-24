# FinWallet — Платёжный сервис и учёт операций

Веб-приложение для управления счетами, выполнения атомарных денежных переводов, финансовой аналитики и фоновой обработки уведомлений.

## Стек технологий
* **Backend:** Python 3.13, Django 6.1
* **База данных:** PostgreSQL 16 (основная БД), SQLite (локальные тесты)
* **Кэш и брокер сообщений:** Redis 7
* **Очереди и планировщик:** Celery (Worker + Beat)
* **Инфраструктура:** Docker, Docker Compose

---

## Схема архитектуры

```mermaid
flowchart TD
    Client["Браузер пользователя"] -->|HTTP запросы| Middleware["RequestLoggingMiddleware\n(X-Request-ID, безопасные логи)"]
    Middleware --> Web["Django Web (web:8000)"]

    Web -->|ORM, select_for_update,\nCheckConstraint| DB[("PostgreSQL 16\n(db:5432)")]
    Web -->|Кэш отчётов с версионированием\nи TTL| Redis[("Redis 7\n(redis:6379)")]
    Web -->|.delay tx.id| Redis

    Redis -->|Очередь задач| Worker["Celery Worker\n(отправка чеков + autoretry)"]
    Beat["Celery Beat\n(расписание)"] -->|Периодическая сверка| Redis
    Worker -->|Запись результата\nи замок идемпотентности| Redis
    Worker -->|Чтение транзакций| DB
```

---

## Ключевые архитектурные решения
1. **Целостность финансовых данных:**
   * Денежные суммы хранятся исключительно в `DecimalField(max_digits=12, decimal_places=2)`.
   * Ограничения на уровне БД (`CheckConstraint`): запрет отрицательного баланса (`balance >= 0`) и нулевых/отрицательных переводов (`amount > 0`).
   * Защита от удаления счетов с историей операций (`on_delete=models.PROTECT`) и защита от дублей (`idempotency_key`).
   * Атомарные переводы внутри `transaction.atomic()` с блокировкой строк `select_for_update()` в строго возрастающем порядке `id` (защита от взаимных блокировок — *deadlock*).
2. **Ролевая модель и безопасность (RBAC):**
   * Изоляция клиентских счетов на уровне `QuerySet` (чужой счёт возвращает `404 Not Found`).
   * Закрытый реестр всех операций для группы `Manager` и администраторов (`403 Forbidden` для обычных клиентов).
   * Секреты вынесены в `.env`, в логах `RequestLoggingMiddleware` маскируются чувствительные заголовки.
3. **Производительность и фоновые задачи:**
   * Оптимизация `N+1` запросов через `select_related` и кэширование аналитики за период в Redis с автоматической инвалидацией по ключу версии (`account:<id>:report_ver`).
   * Асинхронная отправка чеков через Celery с автоповтором при временных сбоях (`autoretry_for`, `retry_backoff=True`, `max_retries=3`).
   * Идемпотентная ежедневная сверка (`daily_reconciliation_task`) в Celery Beat с двойной защитой в Redis (`cache.add` + ключ даты).

---

## Запуск проекта через Docker Compose

1. Создайте файл `.env` в корне проекта и задайте переменные:
   ```env
   SECRET_KEY=ваш-секретный-ключ
   DEBUG=True
   ```
2. Соберите и запустите все 5 сервисов (`db`, `redis`, `web`, `celery_worker`, `celery_beat`):
   ```bash
   docker compose up -d --build
   ```
3. Примените миграции и создайте администратора:
   ```bash
   docker compose exec web python manage.py migrate
   docker compose exec web python manage.py createsuperuser
   ```
4. Проверьте состояние сервисов (`health-check`):
   * Откройте `http://127.0.0.1:8000/health/` — ожидаемый ответ: `{"status": "ok", "db": "ok", "redis": "ok"}`.

---git ls-files

## Запуск автотестов

```bash
python manage.py test finwallet
```
Покрыты проверками: права доступа по ролям (`302`, `200`, `403`, `404`), ограничения БД (`IntegrityError`), бизнес-валидация переводов (`ValueError`), полный откат транзакции при сбое (`ROLLBACK`) и оптимизация `N+1` запросов.
