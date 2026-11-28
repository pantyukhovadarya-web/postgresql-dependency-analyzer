import sys
import random
from pathlib import Path
from itertools import product


BASE_DIR = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(BASE_DIR / "app"))

from database import get_connection


SCHEMA_COUNT = 32
random_generator = random.Random(42)


def create_schema(
    cursor,
    schema,
    row_count,
    view_depth,
    has_foreign_key,
    has_check,
    index_count
):
    """Создание экспериментальной структуры БД."""

    cursor.execute(f"""
        CREATE SCHEMA {schema};

        CREATE TABLE {schema}.customers (
            customer_id INTEGER
                GENERATED ALWAYS AS IDENTITY,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(150) NOT NULL,

            CONSTRAINT pk_customers
                PRIMARY KEY (customer_id),

            CONSTRAINT uq_customers_email
                UNIQUE (email)
        );

        CREATE TABLE {schema}.orders (
            order_id INTEGER
                GENERATED ALWAYS AS IDENTITY,
            customer_id INTEGER NOT NULL,
            total_amount NUMERIC(10, 2) NOT NULL,

            CONSTRAINT pk_orders
                PRIMARY KEY (order_id)
        );
    """)

    # Добавление внешнего ключа
    if has_foreign_key:

        cursor.execute(f"""
            ALTER TABLE {schema}.orders
            ADD CONSTRAINT fk_orders_customer
            FOREIGN KEY (customer_id)
            REFERENCES {schema}.customers(customer_id);
        """)

    # Добавление ограничения CHECK
    if has_check:

        cursor.execute(f"""
            ALTER TABLE {schema}.orders
            ADD CONSTRAINT chk_orders_amount
            CHECK (total_amount >= 0);
        """)

    # Заполнение таблицы customers
    cursor.execute(f"""
        INSERT INTO {schema}.customers (name, email)
        SELECT
            'Customer ' || number,
            'customer' || number || '@example.com'
        FROM generate_series(1, 10) AS number;
    """)

    # Заполнение таблицы orders
    if row_count > 0:

        cursor.execute(f"""
            INSERT INTO {schema}.orders
                (customer_id, total_amount)
            SELECT
                ((number - 1) % 10) + 1,
                number * 100.0
            FROM generate_series(
                1, {row_count}
            ) AS number;
        """)

    # Создание индексов
    cursor.execute(f"""
        CREATE INDEX idx_orders_customer
        ON {schema}.orders(customer_id);
    """)

    if index_count == 2:

        cursor.execute(f"""
            CREATE INDEX idx_orders_amount
            ON {schema}.orders(total_amount);
        """)

    # Первый уровень представлений
    if view_depth >= 1:

        cursor.execute(f"""
            CREATE VIEW {schema}.customer_orders AS
            SELECT
                c.customer_id,
                c.name,
                c.email,
                o.order_id,
                o.total_amount
            FROM {schema}.customers AS c
            JOIN {schema}.orders AS o
                ON c.customer_id = o.customer_id;
        """)

    # Второй уровень представлений
    if view_depth >= 2:

        cursor.execute(f"""
            CREATE VIEW {schema}.customer_summary AS
            SELECT
                customer_id,
                name,
                COUNT(order_id) AS order_count,
                SUM(total_amount) AS total_spent
            FROM {schema}.customer_orders
            GROUP BY customer_id, name;
        """)

    # Третий уровень представлений
    if view_depth >= 3:

        cursor.execute(f"""
            CREATE VIEW {schema}.customer_report AS
            SELECT *
            FROM {schema}.customer_summary;
        """)


if __name__ == "__main__":

    connection = get_connection()

    configurations = list(product(
        [0, 10, 50, 100],
        [0, 1, 2, 3],
        [True, False]
    ))

    random_generator.shuffle(configurations)

    created = 0
    skipped = 0

    try:

        with connection.cursor() as cursor:

            for number, configuration in enumerate(
                configurations[:SCHEMA_COUNT],
                start=2
            ):

                schema = f"nir_experiment_{number:02d}"

                cursor.execute("""
                    SELECT EXISTS (
                        SELECT 1
                        FROM pg_catalog.pg_namespace
                        WHERE nspname = %s
                    )
                """, (schema,))

                if cursor.fetchone()[0]:

                    print(f"{schema}: уже существует")
                    skipped += 1
                    continue

                row_count, view_depth, has_fk = configuration

                has_check = random_generator.choice(
                    [True, False]
                )

                index_count = random_generator.choice(
                    [1, 2]
                )

                create_schema(
                    cursor,
                    schema,
                    row_count,
                    view_depth,
                    has_fk,
                    has_check,
                    index_count
                )

                created += 1

                print(
                    f"{schema}: "
                    f"строк={row_count}, "
                    f"глубина={view_depth}, "
                    f"FK={has_fk}, "
                    f"CHECK={has_check}, "
                    f"индексов={index_count}"
                )

        connection.commit()

        print("\n=== ИТОГИ ===")
        print(f"Создано схем: {created}")
        print(f"Пропущено схем: {skipped}")

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()