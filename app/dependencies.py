import networkx as nx

from metadata import (
    execute_query,
    get_objects,
    get_columns,
    get_constraints,
    get_dependencies,
    get_view_dependencies
)


def build_graph(schema="public"):
    """Построение ориентированного графа зависимостей."""

    graph = nx.DiGraph()

    objects = get_objects(schema)
    columns = get_columns(schema)
    constraints = get_constraints(schema)
    dependencies = get_dependencies(schema)
    view_dependencies = get_view_dependencies(schema)

    catalog_ids = execute_query("""
        SELECT
            'pg_catalog.pg_class'::regclass::oid
                AS class_id,
            'pg_catalog.pg_constraint'::regclass::oid
                AS constraint_id;
    """)

    class_id = int(catalog_ids.iloc[0]["class_id"])
    constraint_id = int(
        catalog_ids.iloc[0]["constraint_id"]
    )

    # Добавление основных объектов
    for row in objects.itertuples(index=False):
        node = (class_id, int(row.object_id), 0)

        graph.add_node(
            node,
            name=row.object_name,
            schema=row.schema_name,
            object_type=row.object_type
        )

    # Добавление столбцов
    for row in columns.itertuples(index=False):
        node = (
            class_id,
            int(row.object_id),
            int(row.column_id)
        )

        parent = (
            class_id,
            int(row.object_id),
            0
        )

        graph.add_node(
            node,
            name=f"{row.table_name}.{row.column_name}",
            schema=row.schema_name,
            object_type="column"
        )

        if parent in graph:
            add_dependency(
                graph, node, parent, "COLUMN_OF"
            )

    # Добавление ограничений
    for row in constraints.itertuples(index=False):
        node = (
            constraint_id,
            int(row.constraint_id),
            0
        )

        graph.add_node(
            node,
            name=row.constraint_name,
            schema=row.schema_name,
            object_type="constraint",
            constraint_type=row.constraint_type
        )

    # Добавление зарегистрированных зависимостей
    for row in dependencies.itertuples(index=False):
        source = (
            int(row.dependent_class_id),
            int(row.dependent_object_id),
            int(row.dependent_sub_id)
        )

        target = (
            int(row.referenced_class_id),
            int(row.referenced_object_id),
            int(row.referenced_sub_id)
        )

        if source in graph and target in graph:
            add_dependency(
                graph,
                source,
                target,
                row.dependency_type
            )

    # Добавление зависимостей представлений
    for row in view_dependencies.itertuples(index=False):
        source = (
            class_id,
            int(row.view_id),
            0
        )

        target = (
            class_id,
            int(row.referenced_id),
            int(row.referenced_column_id)
        )

        if source in graph and target in graph:
            add_dependency(
                graph,
                source,
                target,
                "NORMAL"
            )

    return graph


def add_dependency(graph, source, target, dependency_type):
    """Добавление зависимости с сохранением её типа."""

    if source == target:
        return

    if graph.has_edge(source, target):
        graph[source][target]["dependency_types"].add(
            dependency_type
        )
    else:
        graph.add_edge(
            source,
            target,
            dependency_types={dependency_type}
        )
def find_affected_objects(graph, target):
    """Поиск потенциально затрагиваемых объектов."""

    if target not in graph:
        raise ValueError("Объект не найден в графе")

    reverse_graph = graph.reverse(copy=False)

    distances = nx.single_source_shortest_path_length(
        reverse_graph,
        target
    )

    direct = []
    indirect = []

    for node, distance in distances.items():

        if distance == 0:
            continue

        item = {
            "id": node,
            "name": graph.nodes[node]["name"],
            "object_type": graph.nodes[node]["object_type"],
            "level": distance
        }

        if distance == 1:
            direct.append(item)
        else:
            indirect.append(item)

    return {
        "direct": direct,
        "indirect": indirect,
        "total": len(direct) + len(indirect)
    }
if __name__ == "__main__":

    graph = build_graph()

    print("\n=== ГРАФ ЗАВИСИМОСТЕЙ ===")
    print(f"Количество вершин: {graph.number_of_nodes()}")
    print(f"Количество рёбер: {graph.number_of_edges()}")

    print("\n=== СВЯЗИ МЕЖДУ ОБЪЕКТАМИ ===")

    for source, target, attributes in graph.edges(data=True):

        source_name = graph.nodes[source]["name"]
        target_name = graph.nodes[target]["name"]

        types = ", ".join(
            sorted(attributes["dependency_types"])
        )

        print(f"{source_name} -> {target_name}: {types}")

    # Выбираем таблицу orders для анализа
    target = next(
        (
            node
            for node, data in graph.nodes(data=True)
            if data["name"] == "orders"
            and data["object_type"] == "table"
            and data["schema"] == "public"
        ),
        None
    )

    if target is None:
        print("Таблица orders не найдена")

    else:
        result = find_affected_objects(graph, target)

        print("\n=== АНАЛИЗ ТАБЛИЦЫ ORDERS ===")

        print("\nПрямые зависимости:")

        for item in result["direct"]:
            print(
                f'{item["name"]} '
                f'({item["object_type"]})'
            )

        print("\nКосвенные зависимости:")

        for item in result["indirect"]:
            print(
                f'{item["name"]} '
                f'({item["object_type"]}), '
                f'уровень: {item["level"]}'
            )

        print("\n=== ИТОГИ АНАЛИЗА ===")

        print(f'Прямые: {len(result["direct"])}')
        print(f'Косвенные: {len(result["indirect"])}')
        print(f'Всего: {result["total"]}')