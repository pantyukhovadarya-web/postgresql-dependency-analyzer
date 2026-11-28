import pandas as pd

from database import get_connection


def execute_query(query, params=None):
    """Выполнение SQL-запроса и получение DataFrame."""

    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(query, params)

            columns = [
                column[0]
                for column in cursor.description
            ]

            rows = cursor.fetchall()

            return pd.DataFrame(rows, columns=columns)

    finally:
        connection.close()


def get_objects(schema="public"):
    """Получение основных объектов базы данных."""

    query = """
        SELECT
            c.oid AS object_id,
            n.nspname AS schema_name,
            c.relname AS object_name,

            CASE c.relkind
                WHEN 'r' THEN 'table'
                WHEN 'p' THEN 'partitioned_table'
                WHEN 'v' THEN 'view'
                WHEN 'm' THEN 'materialized_view'
                WHEN 'i' THEN 'index'
                WHEN 'I' THEN 'partitioned_index'
                WHEN 'S' THEN 'sequence'
                WHEN 'f' THEN 'foreign_table'
            END AS object_type

        FROM pg_catalog.pg_class AS c

        JOIN pg_catalog.pg_namespace AS n
            ON c.relnamespace = n.oid

        WHERE n.nspname = %s
          AND c.relkind IN (
              'r', 'p', 'v', 'm', 'i', 'I', 'S', 'f'
          )

        ORDER BY object_type, object_name;
    """

    return execute_query(query, (schema,))
def get_columns(schema="public"):
    """Получение информации о столбцах."""

    query = """
        SELECT
            c.oid AS object_id,
            a.attnum AS column_id,
            n.nspname AS schema_name,
            c.relname AS table_name,
            a.attname AS column_name,

            pg_catalog.format_type(
                a.atttypid, a.atttypmod
            ) AS data_type,

            a.attnotnull AS not_null

        FROM pg_catalog.pg_attribute AS a

        JOIN pg_catalog.pg_class AS c
            ON a.attrelid = c.oid

        JOIN pg_catalog.pg_namespace AS n
            ON c.relnamespace = n.oid

        WHERE n.nspname = %s
          AND a.attnum > 0
          AND NOT a.attisdropped
          AND c.relkind IN ('r', 'p', 'v', 'm', 'f')

        ORDER BY table_name, column_id;
    """

    return execute_query(query, (schema,))
def get_constraints(schema="public"):
    """Получение ограничений целостности."""

    query = """
        SELECT
            con.oid AS constraint_id,
            c.oid AS table_id,
            n.nspname AS schema_name,
            c.relname AS table_name,
            con.conname AS constraint_name,

            CASE con.contype
                WHEN 'p' THEN 'PRIMARY KEY'
                WHEN 'f' THEN 'FOREIGN KEY'
                WHEN 'u' THEN 'UNIQUE'
                WHEN 'c' THEN 'CHECK'
                WHEN 'x' THEN 'EXCLUSION'
                ELSE con.contype::text
            END AS constraint_type,

            rc.relname AS referenced_table,

            pg_catalog.pg_get_constraintdef(
                con.oid
            ) AS definition

        FROM pg_catalog.pg_constraint AS con

        JOIN pg_catalog.pg_class AS c
            ON con.conrelid = c.oid

        JOIN pg_catalog.pg_namespace AS n
            ON c.relnamespace = n.oid

        LEFT JOIN pg_catalog.pg_class AS rc
            ON con.confrelid = rc.oid

        WHERE n.nspname = %s

        ORDER BY table_name, constraint_name;
    """

    return execute_query(query, (schema,))
def get_indexes(schema="public"):
    """Получение информации об индексах."""

    query = """
        SELECT
            ic.oid AS index_id,
            tc.oid AS table_id,
            n.nspname AS schema_name,
            tc.relname AS table_name,
            ic.relname AS index_name,

            i.indisunique AS is_unique,
            i.indisprimary AS is_primary,
            i.indisvalid AS is_valid,

            pg_catalog.pg_get_indexdef(
                ic.oid
            ) AS definition

        FROM pg_catalog.pg_index AS i

        JOIN pg_catalog.pg_class AS ic
            ON i.indexrelid = ic.oid

        JOIN pg_catalog.pg_class AS tc
            ON i.indrelid = tc.oid

        JOIN pg_catalog.pg_namespace AS n
            ON tc.relnamespace = n.oid

        WHERE n.nspname = %s

        ORDER BY table_name, index_name;
    """

    return execute_query(query, (schema,))
def get_dependencies(schema="public"):
    """Получение зарегистрированных зависимостей."""

    query = """
        SELECT
            d.classid AS dependent_class_id,
            d.objid AS dependent_object_id,
            d.objsubid AS dependent_sub_id,

            pg_catalog.pg_describe_object(
                d.classid,
                d.objid,
                d.objsubid
            ) AS dependent_object,

            d.refclassid AS referenced_class_id,
            d.refobjid AS referenced_object_id,
            d.refobjsubid AS referenced_sub_id,

            pg_catalog.pg_describe_object(
                d.refclassid,
                d.refobjid,
                d.refobjsubid
            ) AS referenced_object,

            d.deptype AS dependency_code,

            CASE d.deptype
                WHEN 'n' THEN 'NORMAL'
                WHEN 'a' THEN 'AUTO'
                WHEN 'i' THEN 'INTERNAL'
                WHEN 'P' THEN 'PARTITION_PRIMARY'
                WHEN 'S' THEN 'PARTITION_SECONDARY'
                WHEN 'e' THEN 'EXTENSION'
                WHEN 'x' THEN 'AUTO_EXTENSION'
                ELSE d.deptype::text
            END AS dependency_type

        FROM pg_catalog.pg_depend AS d

        CROSS JOIN LATERAL pg_catalog.pg_identify_object(
            d.classid,
            d.objid,
            d.objsubid
        ) AS dep

        CROSS JOIN LATERAL pg_catalog.pg_identify_object(
            d.refclassid,
            d.refobjid,
            d.refobjsubid
        ) AS ref

        WHERE dep.schema = %s
            OR ref.schema = %s

        ORDER BY dependent_object, referenced_object;
    """

    return execute_query(query, (schema, schema))
def get_view_dependencies(schema="public"):
    """Получение зависимостей представлений."""

    query = """
        SELECT DISTINCT
            v.oid AS view_id,
            vn.nspname AS view_schema,
            v.relname AS view_name,

            t.oid AS referenced_id,
            tn.nspname AS referenced_schema,
            t.relname AS referenced_name,

            d.refobjsubid AS referenced_column_id,
            a.attname AS referenced_column,

            d.deptype AS dependency_code

        FROM pg_catalog.pg_depend AS d

        JOIN pg_catalog.pg_rewrite AS r
            ON d.objid = r.oid

        JOIN pg_catalog.pg_class AS v
            ON r.ev_class = v.oid

        JOIN pg_catalog.pg_namespace AS vn
            ON v.relnamespace = vn.oid

        JOIN pg_catalog.pg_class AS t
            ON d.refobjid = t.oid

        JOIN pg_catalog.pg_namespace AS tn
            ON t.relnamespace = tn.oid

        LEFT JOIN pg_catalog.pg_attribute AS a
            ON a.attrelid = t.oid
           AND a.attnum = d.refobjsubid

        WHERE d.classid = 'pg_catalog.pg_rewrite'::regclass
          AND d.refclassid = 'pg_catalog.pg_class'::regclass
          AND d.deptype = 'n'
          AND v.relkind IN ('v', 'm')
          AND r.rulename = '_RETURN'
          AND v.oid <> t.oid
          AND vn.nspname = %s

        ORDER BY view_name,
                 referenced_name,
                 referenced_column_id;
    """

    return execute_query(query, (schema,))


if __name__ == "__main__":

    objects = get_objects()
    columns = get_columns()
    constraints = get_constraints()
    indexes = get_indexes()
    dependencies = get_dependencies()
    view_dependencies = get_view_dependencies()

    print("\n=== ОБЪЕКТЫ БАЗЫ ДАННЫХ ===")
    print(objects.to_string(index=False))

    print("\n=== СТОЛБЦЫ ===")
    print(columns.to_string(index=False))

    print("\n=== ОГРАНИЧЕНИЯ ===")
    print(constraints.to_string(index=False))

    print("\n=== ИНДЕКСЫ ===")
    print(indexes.to_string(index=False))

    print("\n=== ЗАВИСИМОСТИ ===")
    print(dependencies[
        [
            "dependent_object",
            "referenced_object",
            "dependency_type"
        ]
    ].to_string(index=False))

    print("\n=== ЗАВИСИМОСТИ ПРЕДСТАВЛЕНИЙ ===")
    print(view_dependencies.to_string(index=False))

    print("\n=== ОБЩАЯ СТАТИСТИКА ===")
    print(f"Объекты pg_class: {len(objects)}")
    print(f"Столбцы: {len(columns)}")
    print(f"Ограничения: {len(constraints)}")
    print(f"Индексы: {len(indexes)}")
    print(f"Записи pg_depend: {len(dependencies)}")
    print(f"Зависимости представлений: {len(view_dependencies)}")

    print("\n=== РАСПРЕДЕЛЕНИЕ ТИПОВ ЗАВИСИМОСТЕЙ ===")
    print(dependencies[
        "dependency_type"
    ].value_counts().to_string())