from app.db import Base, get_engine
from app import models  # noqa: F401  (регистрирует таблицы в Base.metadata)


def create_schema() -> None:
    Base.metadata.create_all(get_engine())


if __name__ == "__main__":
    create_schema()
    print("Схема БД создана")
