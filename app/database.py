import os
from pathlib import Path

import psycopg2
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(
    BASE_DIR / ".env",
    override=True
)


DEFAULT_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": os.getenv("DB_PORT", "5432"),
    "database": os.getenv("DB_NAME", ""),
    "user": os.getenv("DB_USER", ""),
    "password": os.getenv("DB_PASSWORD", "")
}


ACTIVE_CONFIG = DEFAULT_CONFIG.copy()

READ_ONLY = False


def enable_read_only():
    """Включение безопасного режима анализа."""

    global READ_ONLY

    READ_ONLY = True


def get_connection_config():
    """Получение параметров активного подключения."""

    return {
        key: value
        for key, value in ACTIVE_CONFIG.items()
        if key != "password"
    }


def get_connection():
    """Подключение к активной базе данных."""

    connection = psycopg2.connect(
        **ACTIVE_CONFIG,
        connect_timeout=5
    )

    if READ_ONLY:
        connection.set_session(readonly=True)

    return connection


def check_connection(config):
    """Проверка новых параметров подключения."""

    connection = psycopg2.connect(
        **config,
        connect_timeout=5
    )

    try:

        connection.set_session(readonly=True)

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT
                    current_database(),
                    current_user,
                    version();
            """)

            database, user, version = cursor.fetchone()

            return {
                "database": database,
                "user": user,
                "version": version
            }

    finally:

        connection.close()


def set_connection_config(config):
    """Изменение активного подключения."""

    global ACTIVE_CONFIG

    information = check_connection(config)

    ACTIVE_CONFIG = config.copy()

    return information


def reset_connection_config():
    """Восстановление подключения из файла .env."""

    return set_connection_config(
        DEFAULT_CONFIG.copy()
    )


def test_connection():
    """Проверка подключения через терминал."""

    try:

        information = check_connection(
            ACTIVE_CONFIG
        )

        print("Подключение успешно!")

        print(
            f'База данных: '
            f'{information["database"]}'
        )

        print(
            f'Пользователь: '
            f'{information["user"]}'
        )

        print(
            f'Версия PostgreSQL: '
            f'{information["version"]}'
        )

    except Exception as error:

        print(f"Ошибка подключения: {error}")


if __name__ == "__main__":

    test_connection()