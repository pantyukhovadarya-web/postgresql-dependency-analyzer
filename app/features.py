from collections import Counter

from psycopg2 import sql

from database import get_connection
from dependencies import (
    build_graph,
    find_affected_objects
)


def get_row_count(schema, table):
    """Получение количества записей в таблице."""

    connection = get_connection()

    try:
        with connection.cursor() as cursor:

            query = sql.SQL(
                "SELECT COUNT(*) FROM {}.{}"
            ).format(
                sql.Identifier(schema),
                sql.Identifier(table)
            )

            cursor.execute(query)

            return cursor.fetchone()[0]

    finally:
        connection.close()


def extract_features(
    graph,
    target,
    operation,
    drop_mode="NONE"
):
    """Формирование признаков до изменения БД."""

    result = find_affected_objects(graph, target)

    direct = result["direct"]
    indirect = result["indirect"]

    affected = direct + indirect

    object_types = Counter(
        item["object_type"]
        for item in affected
    )

    depth = max(
        (item["level"] for item in affected),
        default=0
    )

    target_data = graph.nodes[target]

    object_type = target_data["object_type"]
    schema = target_data["schema"]
    object_name = target_data["name"]

    row_count = None

    if object_type in (
        "table",
        "partitioned_table"
    ):
        row_count = get_row_count(
            schema, object_name
        )

    elif object_type == "column":

        parent = (target[0], target[1], 0)

        if parent in graph:

            parent_data = graph.nodes[parent]

            if parent_data["object_type"] in (
                "table",
                "partitioned_table"
            ):
                row_count = get_row_count(
                    schema,
                    parent_data["name"]
                )

    features = {
        "operation": operation,
        "object_type": object_type,
        "drop_mode": drop_mode,

        "direct_count": len(direct),
        "indirect_count": len(indirect),
        "total_dependencies": len(affected),

        "dependency_depth": depth,

        "dependent_views": (
            object_types["view"]
            + object_types["materialized_view"]
        ),

        "dependent_indexes": (
            object_types["index"]
            + object_types["partitioned_index"]
        ),

        "dependent_constraints":
            object_types["constraint"],

        "dependent_columns":
            object_types["column"],

        "has_data": (
            int(row_count > 0)
            if row_count is not None
            else None
        ),

        "target_row_count": row_count
    }

    return features


if __name__ == "__main__":

    graph = build_graph("nir_experiment_01")

    target = next(
        (
            node
            for node, data in graph.nodes(data=True)
            if data["name"] == "orders"
            and data["object_type"] == "table"
        ),
        None
    )

    if target is not None:

        features = extract_features(
            graph,
            target,
            operation="DROP_TABLE",
            drop_mode="CASCADE"
        )

        print("\n=== ПРИЗНАКИ ОБЪЕКТА ===")

        for name, value in features.items():
            print(f"{name}: {value}")

    else:
        print("Объект не найден")