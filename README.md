# Приют для животных: заявки на усыновление

![pipeline](https://github.com/Unapologetiic/dsa-lab-31-rgz/actions/workflows/pipeline.yml/badge.svg)

Вариант 28. Ключевая сущность — заявка на усыновление (`adoption-requests`).
Стек: Python 3.12, FastAPI, SQLAlchemy 2.x, PostgreSQL 16, Docker, Docker Compose, GitHub Actions.

## Запуск в Docker Compose

```bash
export POSTGRES_PASSWORD=<пароль>        
docker compose up -d --build
curl http://localhost:8000/health
```

Документация API: http://localhost:8000/docs. Остановка: `docker compose down` (с удалением данных — `down -v`).

## Тесты и линтер локально

```bash
docker run -d --name pg -p 5432:5432 -e POSTGRES_PASSWORD=<пароль> -e POSTGRES_DB=shelter postgres:16-alpine
pip install -r requirements-dev.txt
export POSTGRES_PASSWORD=<пароль> POSTGRES_HOST=localhost
python -m scripts.create_schema
pytest
ruff check .
```

## Использование API

Роль передаётся в заголовке `X-Role` (`candidate`, `curator`, `volunteer`, `veterinarian`, `system`),
имя исполнителя — в `X-Actor`.

```bash
curl -X POST http://localhost:8000/api/v1/adoption-requests \
  -H 'Content-Type: application/json' -H 'X-Role: candidate' -H 'X-Actor: Анна' \
  -d '{"applicant_name":"Анна","applicant_phone":"+79000000000","applicant_address":"Новосибирск","housing_type":"apartment","animal_name":"Рэкс","animal_species":"dog"}'
```

Состояния, переходы и диаграммы — в каталоге `docs/`.

