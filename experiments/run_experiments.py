import sys
from pathlib import Path

import pandas as pd
import psycopg2
from psycopg2 import sql


BASE_DIR = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(BASE_DIR / "app"))

from database import get_connection
from dependencies import build_graph
from features import extract_features


SCHEMA = "nir_experiment_01"

DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)


def snapshot(cursor, schema):
    """Получение текущего состояния объектов БД."""

    cursor.execute("""
        SELECT
            c.oid,
            c.relname,
            c.relkind
        FROM pg_catalog.pg_class AS c
        JOIN pg_catalog.pg_namespace AS n
            ON c.relnamespace = n.oid
        WHERE n.nspname = %s
          AND c.relkind IN ('r', 'v', 'm', 'i', 'S')
    """, (schema,))

    objects = {
        (oid, name, kind)
        for oid, name, kind in cursor.fetchall()
    }

    cursor.execute("""
        SELECT
            c.oid,
            c.relname,
            a.attnum,
            a.attname
        FROM pg_catalog.pg_attribute AS a
        JOIN pg_catalog.pg_class AS c
            ON a.attrelid = c.oid
        JOIN pg_catalog.pg_namespace AS n
            ON c.relnamespace = n.oid
        WHERE n.nspname = %s
          AND a.attnum > 0
          AND NOT a.attisdropped
          AND c.relkind IN ('r', 'v', 'm')
    """, (schema,))

    columns = set(cursor.fetchall())

    cursor.execute("""
        SELECT
            con.oid,
            con.conname,
            con.contype
        FROM pg_catalog.pg_constraint AS con
        JOIN pg_catalog.pg_namespace AS n
            ON con.connamespace = n.oid
        WHERE n.nspname = %s
    """, (schema,))

    constraints = set(cursor.fetchall())

    return {
        "objects": objects,
        "columns": columns,
        "constraints": constraints
    }


def find_target(graph, name, object_type):
    """Поиск изменяемого объекта в графе."""

    for node, data in graph.nodes(data=True):

        if (
            data["name"] == name
            and data["object_type"] == object_type
            and data["schema"] == SCHEMA
        ):
            return node

    raise ValueError(f"Объект не найден: {name}")


def classify_risk(
    status,
    removed_views,
    removed_constraints,
    removed_indexes,
    data_loss,
    failed_checks
):
    """Определение уровня риска по последствиям."""

    if status == "BLOCKED":
        return "MEDIUM"

    if status != "SUCCESS":
        return None

    if (
        data_loss
        or removed_views > 0
        or removed_constraints > 0
        or failed_checks > 0
    ):
        return "HIGH"

    if removed_indexes > 0:
        return "MEDIUM"

    return "LOW"


def run_experiment(experiment_id, experiment):
    """Выполнение отдельного эксперимента."""

    if not (
        SCHEMA.startswith("nir_experiment_")
        or SCHEMA == "nir_validation_university"
    ):
        raise ValueError(
        "Эксперименты разрешены только "
        "в тестовых схемах"
    )

    graph = build_graph(SCHEMA)

    target = find_target(
        graph,
        experiment["target"],
        experiment["object_type"]
    )

    features = extract_features(
        graph,
        target,
        experiment["operation"],
        experiment["drop_mode"]
    )

    connection = get_connection()
    connection.autocommit = False

    result = {
        "experiment_id": experiment_id,
        "schema_id": SCHEMA,
        "target": experiment["target"],
        **features,
        "operation_status": "SUCCESS",
        "sqlstate": None,
        "removed_objects": 0,
        "removed_columns": 0,
        "removed_views": 0,
        "removed_indexes": 0,
        "removed_constraints": 0,
        "failed_checks": 0,
        "data_loss": 0,
        "risk_level": None
    }

    try:
        with connection.cursor() as cursor:

            before = snapshot(cursor, SCHEMA)

            # Проверка наличия удаляемых данных
            data_exists = False

            if experiment["operation"] == "DROP_TABLE":

                data_exists = (
                    features["target_row_count"] or 0
                ) > 0

            elif experiment["operation"] == "DROP_COLUMN":

                table, column = (
                    experiment["target"].split(".", 1)
                )

                cursor.execute(
                    sql.SQL("""
                        SELECT EXISTS (
                            SELECT 1
                            FROM {}.{}
                            WHERE {} IS NOT NULL
                        )
                    """).format(
                        sql.Identifier(SCHEMA),
                        sql.Identifier(table),
                        sql.Identifier(column)
                    )
                )

                data_exists = cursor.fetchone()[0]

            # Выполнение изменения структуры
            cursor.execute(experiment["query"])

            after = snapshot(cursor, SCHEMA)

            removed_objects = (
                before["objects"] - after["objects"]
            )

            after_column_ids = {
                (oid, attnum)
                for oid, name, attnum, column
                in after["columns"]
            }

            removed_columns = {
                row
                for row in before["columns"]
                 if (row[0], row[2]) not in after_column_ids
            }
            removed_constraints = (
                before["constraints"]
                - after["constraints"]
            )

            result["removed_objects"] = len(
                removed_objects
            )

            result["removed_columns"] = len(
                removed_columns
            )

            result["removed_views"] = sum(
                kind in ("v", "m")
                for _, _, kind in removed_objects
            )

            result["removed_indexes"] = sum(
                kind == "i"
                for _, _, kind in removed_objects
            )

            result["removed_constraints"] = len(
                removed_constraints
            )

            result["data_loss"] = int(data_exists)

            # Проверка работоспособности оставшихся VIEW
            for _, name, kind in after["objects"]:

                if kind not in ("v", "m"):
                    continue

                cursor.execute("SAVEPOINT view_check")

                try:
                    cursor.execute(
                        sql.SQL(
                            "SELECT COUNT(*) FROM {}.{}"
                        ).format(
                            sql.Identifier(SCHEMA),
                            sql.Identifier(name)
                        )
                    )

                    cursor.fetchone()

                except psycopg2.Error:

                    cursor.execute(
                        "ROLLBACK TO SAVEPOINT view_check"
                    )

                    result["failed_checks"] += 1

                finally:
                    cursor.execute(
                        "RELEASE SAVEPOINT view_check"
                    )

    except psycopg2.Error as error:

        result["sqlstate"] = error.pgcode

        if error.pgcode == "2BP01":

            result["operation_status"] = "BLOCKED"

        else:

            result["operation_status"] = "ERROR"

        print(f"Сообщение PostgreSQL: {error}")

    finally:

        connection.rollback()
        connection.close()

    result["risk_level"] = classify_risk(
        result["operation_status"],
        result["removed_views"],
        result["removed_constraints"],
        result["removed_indexes"],
        result["data_loss"],
        result["failed_checks"]
    )

    return result


def get_experiment_schemas():
    """Получение списка экспериментальных схем."""

    connection = get_connection()

    try:
        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT nspname
                FROM pg_catalog.pg_namespace
                WHERE nspname ~ '^nir_experiment_[0-9]+$'
                ORDER BY nspname
            """)

            return [
                row[0]
                for row in cursor.fetchall()
            ]

    finally:
        connection.close()


def generate_experiments(schema):
    """Формирование операций для выбранной схемы."""

    graph = build_graph(schema)

    experiments = []

    def add(target, object_type, operation,
            drop_mode, query):

        experiments.append({
            "target": target,
            "object_type": object_type,
            "operation": operation,
            "drop_mode": drop_mode,
            "query": query
        })

    orders = sql.Identifier(schema, "orders")
    customers = sql.Identifier(schema, "customers")

    # Добавление столбца
    add(
        "orders", "table",
        "ADD_COLUMN", "NONE",
        sql.SQL(
            "ALTER TABLE {} ADD COLUMN comment_text TEXT"
        ).format(orders)
    )

    # Переименование столбца
    add(
        "orders.total_amount", "column",
        "RENAME_COLUMN", "NONE",
        sql.SQL(
            "ALTER TABLE {} "
            "RENAME COLUMN total_amount TO amount"
        ).format(orders)
    )

    # Изменение типа данных
    add(
        "orders.total_amount", "column",
        "ALTER_COLUMN_TYPE", "NONE",
        sql.SQL(
            "ALTER TABLE {} "
            "ALTER COLUMN total_amount "
            "TYPE NUMERIC(15, 2)"
        ).format(orders)
    )

    # Удаление таблиц
    for table in ["orders", "customers"]:

        for mode in ["RESTRICT", "CASCADE"]:

            add(
                table, "table",
                "DROP_TABLE", mode,
                sql.SQL(
                    "DROP TABLE {} {}"
                ).format(
                    sql.Identifier(schema, table),
                    sql.SQL(mode)
                )
            )

    # Удаление столбцов
    target_columns = [
        ("orders", "total_amount"),
        ("orders", "customer_id"),
        ("customers", "email")
    ]

    for table, column in target_columns:

        for mode in ["RESTRICT", "CASCADE"]:

            add(
                f"{table}.{column}",
                "column",
                "DROP_COLUMN",
                mode,
                sql.SQL(
                    "ALTER TABLE {} DROP COLUMN {} {}"
                ).format(
                    sql.Identifier(schema, table),
                    sql.Identifier(column),
                    sql.SQL(mode)
                )
            )

    # Удаление существующих объектов
    for node, data in graph.nodes(data=True):

        name = data["name"]
        object_type = data["object_type"]

        # Удаление пользовательских индексов
        if (
            object_type == "index"
            and name.startswith("idx_")
        ):

            add(
                name, "index",
                "DROP_INDEX", "RESTRICT",
                sql.SQL(
                    "DROP INDEX {} RESTRICT"
                ).format(
                    sql.Identifier(schema, name)
                )
            )

        # Удаление представлений
        elif object_type == "view":

            for mode in ["RESTRICT", "CASCADE"]:

                add(
                    name, "view",
                    "DROP_VIEW", mode,
                    sql.SQL(
                        "DROP VIEW {} {}"
                    ).format(
                        sql.Identifier(schema, name),
                        sql.SQL(mode)
                    )
                )

        # Удаление ограничений таблицы orders
        elif object_type == "constraint":

            if name in [
                "fk_orders_customer",
                "chk_orders_amount"
            ]:

                add(
                    name, "constraint",
                    "DROP_CONSTRAINT", "RESTRICT",
                    sql.SQL(
                        "ALTER TABLE {} "
                        "DROP CONSTRAINT {} RESTRICT"
                    ).format(
                        orders,
                        sql.Identifier(name)
                    )
                )

    return experiments


if __name__ == "__main__":

    schemas = get_experiment_schemas()

    if not schemas:
        raise RuntimeError(
            "Экспериментальные схемы не найдены"
        )

    print(f"Найдено схем: {len(schemas)}")

    results = []
    experiment_id = 0

    for SCHEMA in schemas:

        print(f"\n=== СХЕМА: {SCHEMA} ===")

        experiments = generate_experiments(SCHEMA)

        print(
            f"Количество операций: {len(experiments)}"
        )

        for experiment in experiments:

            experiment_id += 1

            result = run_experiment(
                experiment_id,
                experiment
            )

            results.append(result)

            print(
                f'[{experiment_id}] '
                f'{experiment["operation"]} | '
                f'{experiment["target"]} | '
                f'{experiment["drop_mode"]} | '
                f'{result["operation_status"]} | '
                f'{result["risk_level"]}'
            )

        # Промежуточное сохранение результатов
        dataframe = pd.DataFrame(results)

        dataframe.to_csv(
            DATA_DIR / "experiment_results.csv",
            index=False,
            encoding="utf-8-sig"
        )

    dataframe = pd.DataFrame(results)

    print("\n=== ОБЩАЯ СТАТИСТИКА ===")

    print(f"Количество схем: {len(schemas)}")
    print(f"Всего экспериментов: {len(dataframe)}")

    print("\n=== СТАТУСЫ ОПЕРАЦИЙ ===")

    print(
        dataframe["operation_status"]
        .value_counts()
        .to_string()
    )

    print("\n=== РАСПРЕДЕЛЕНИЕ УРОВНЕЙ РИСКА ===")

    print(
        dataframe["risk_level"]
        .value_counts(dropna=False)
        .to_string()
    )

    print("\n=== КОЛИЧЕСТВО ОПЕРАЦИЙ ===")

    print(
        dataframe["operation"]
        .value_counts()
        .to_string()
    )

    print(
        "\nРезультаты сохранены:",
        DATA_DIR / "experiment_results.csv"
    )