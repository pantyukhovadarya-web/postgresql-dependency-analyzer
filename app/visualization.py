from pathlib import Path

from graphviz import Digraph

from dependencies import (
    build_graph,
    find_affected_objects
)


BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"

OUTPUT_DIR.mkdir(exist_ok=True)


COLORS = {
    "table": "#75A7E5",
    "partitioned_table": "#75A7E5",
    "foreign_table": "#75A7E5",
    "view": "#83CBA2",
    "materialized_view": "#83CBA2",
    "column": "#D0D5DD",
    "index": "#C3A0E8",
    "partitioned_index": "#C3A0E8",
    "constraint": "#EFCC7A",
    "sequence": "#75C9D1"
}


def node_id(node):
    """Преобразование идентификатора вершины."""

    return "_".join(map(str, node))


def visualize_graph(
    graph,
    filename="dependency_graph",
    target=None
):
    """Визуализация графа зависимостей."""

    dot = Digraph(
        name="PostgreSQL Dependencies",
        format="png"
    )

    dot.attr(
        rankdir="LR",
        bgcolor="white",
        dpi="150",
        splines="polyline",
        nodesep="0.35",
        ranksep="0.8",
        fontname="Arial"
    )

    dot.attr(
        "node",
        shape="box",
        style="rounded,filled",
        fontname="Arial",
        fontsize="11"
    )

    dot.attr(
        "edge",
        fontname="Arial",
        fontsize="8",
        color="#777777",
        arrowsize="0.7"
    )

    direct = set()
    indirect = set()

    if target is not None:
        result = find_affected_objects(
            graph, target
        )

        direct = {
            item["id"]
            for item in result["direct"]
        }

        indirect = {
            item["id"]
            for item in result["indirect"]
        }

    # Добавление вершин
    for node, data in graph.nodes(data=True):

        object_type = data["object_type"]

        fill_color = COLORS.get(
            object_type,
            "#FFFFFF"
        )

        border_color = "#555555"
        penwidth = "1.0"

        if node == target:
            fill_color = "#ED8585"
            border_color = "#B91C1C"
            penwidth = "3.0"

        elif node in direct:
            border_color = "#2563EB"
            penwidth = "2.5"

        elif node in indirect:
            border_color = "#D97706"
            penwidth = "2.5"

        label = (
            f'{data["name"]}\n'
            f'({object_type})'
        )

        dot.node(
            node_id(node),
            label=label,
            fillcolor=fill_color,
            color=border_color,
            penwidth=penwidth
        )

    # Добавление рёбер
    for source, destination, data in graph.edges(
        data=True
    ):

        dependency_types = ", ".join(
            sorted(data["dependency_types"])
        )

        dot.edge(
            node_id(source),
            node_id(destination),
            label=dependency_types
        )

    # Сохранение изображения
    path = dot.render(
        filename=str(OUTPUT_DIR / filename),
        cleanup=True
    )

    print(f"Граф сохранён: {path}")

    return path


if __name__ == "__main__":

    graph = build_graph()

    # Полный граф зависимостей
    visualize_graph(
        graph,
        filename="dependency_graph"
    )

    # Поиск таблицы orders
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

    # Граф с результатами анализа
    if target is not None:
        visualize_graph(
            graph,
            filename="orders_analysis",
            target=target
        )

    else:
        print("Таблица orders не найдена")

    print("\nВизуализация завершена!")