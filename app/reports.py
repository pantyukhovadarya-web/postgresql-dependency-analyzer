from datetime import datetime
from html import escape
from uuid import uuid4
from collections import deque

import pandas as pd

from nicegui import ui


REPORT_HISTORY = deque(maxlen=20)


OBJECT_TYPES = {
    "table": "Таблица",
    "column": "Столбец",
    "view": "Представление",
    "index": "Индекс",
    "constraint": "Ограничение",
    "sequence": "Последовательность",
    "materialized_view": "Материализованное представление",
    "partitioned_table": "Секционированная таблица",
    "partitioned_index": "Секционированный индекс",
    "foreign_table": "Внешняя таблица"
}


RISK_COLORS = {
    "LOW": "#16834B",
    "MEDIUM": "#D97706",
    "HIGH": "#DC2626"
}


def get_consequences(result):
    """Описание возможных последствий операции."""

    operation = result["operation"]
    mode = result["drop_mode"]

    consequences = {
        "ADD_COLUMN": (
            "Изменение структуры таблицы. "
            "Необходимо проверить совместимость "
            "прикладных запросов с новой структурой."
        ),

        "RENAME_COLUMN": (
            "Изменение имени столбца может потребовать "
            "обновления внешних SQL-запросов "
            "и прикладного программного кода."
        ),

        "ALTER_COLUMN_TYPE": (
            "Возможны ошибки преобразования данных, "
            "несовместимость типов и блокировка "
            "операции зависимыми объектами."
        ),

        "DROP_TABLE": (
            "При успешном удалении таблицы "
            "могут быть потеряны содержащиеся "
            "в ней данные."
        ),

        "DROP_COLUMN": (
            "При успешном удалении столбца "
            "могут быть потеряны его значения."
        ),

        "DROP_VIEW": (
            "Возможно нарушение работы запросов "
            "и приложений, использующих представление."
        ),

        "DROP_INDEX": (
            "Возможное снижение производительности "
            "SQL-запросов."
        ),

        "DROP_CONSTRAINT": (
            "Возможное ослабление контроля "
            "целостности данных."
        )
    }

    messages = [
        consequences.get(
            operation,
            "Необходимо дополнительно проверить "
            "последствия операции."
        )
    ]

    if mode == "CASCADE":

        messages.append(
            "При каскадном удалении возможно "
            "автоматическое удаление зависимых объектов."
        )

    elif mode == "RESTRICT":

        messages.append(
            "PostgreSQL может заблокировать операцию "
            "при наличии препятствующих зависимостей."
        )

    if result["features"]["dependent_views"] > 0:

        messages.append(
            "Обнаружены потенциально затрагиваемые "
            "представления."
        )

    if result["features"]["dependent_constraints"] > 0:

        messages.append(
            "Необходимо проверить ограничения "
            "целостности данных."
        )

    return messages


def get_recommendations(result):
    """Формирование рекомендаций по уровню риска."""

    risk = result["risk_level"]

    recommendations = [
        "Проверить перечень зависимых объектов.",
        "Протестировать изменение на копии базы данных."
    ]

    if risk == "LOW":

        recommendations.append(
            "Проверить работоспособность приложения "
            "после изменения структуры."
        )

    elif risk == "MEDIUM":

        recommendations.extend([
            "Проверить причины возможной блокировки.",
            "Оценить влияние на зависимые объекты.",
            "Подготовить план отмены изменения."
        ])

    elif risk == "HIGH":

        recommendations.extend([
            "Создать резервную копию базы данных.",
            "Не выполнять операцию без предварительной "
            "проверки её последствий.",
            "Проверить зависимые представления, "
            "индексы и ограничения.",
            "Рассмотреть альтернативные способы "
            "изменения структуры."
        ])

    return recommendations


def create_report(result, graph, target,
                  graph_image, database):
    """Формирование отчёта по результатам анализа."""

    affected = result["affected_objects"]

    items = (
        affected["direct"]
        + affected["indirect"]
    )

    distances = {target: 0}

    for item in items:

        distances[item["id"]] = item["level"]

    rows = []

    for number, item in enumerate(items, start=1):

        node = item["id"]

        dependency_types = set()

        # Типы рёбер на кратчайших путях к цели
        for destination in graph.successors(node):

            if distances.get(destination) == (
                item["level"] - 1
            ):

                dependency_types.update(
                    graph[node][destination][
                        "dependency_types"
                    ]
                )

        rows.append({
            "number": number,
            "name": item["name"],
            "type": OBJECT_TYPES.get(
                item["object_type"],
                item["object_type"]
            ),
            "dependency": (
                "Прямая"
                if item["level"] == 1
                else "Косвенная"
            ),
            "level": item["level"],
            "dependency_types": ", ".join(
                sorted(dependency_types)
            )
        })

    report = {
        "id": uuid4().hex[:12],

        "created_at": datetime.now().strftime(
            "%d.%m.%Y %H:%M:%S"
        ),

        "database": database,
        "schema": result["schema"],
        "object_name": result["object_name"],
        "operation": result["operation"],
        "drop_mode": result["drop_mode"],
        "model": result["model"],

        "risk_level": str(result["risk_level"]),
        "risk_name": result["risk_name"],
        "confidence": float(result["confidence"]),
        "probabilities": result["probabilities"],

        "direct_count": len(affected["direct"]),
        "indirect_count": len(affected["indirect"]),
        "total": affected["total"],

        "depth": result["features"][
            "dependency_depth"
        ],

        "rows": rows,
        "consequences": get_consequences(result),
        "recommendations": get_recommendations(result),

        "graph_image": graph_image
    }

    REPORT_HISTORY.appendleft(report)

    return report


def get_reports():
    """Получение истории анализов."""

    return list(REPORT_HISTORY)


def generate_html(report):
    """Создание самостоятельного HTML-отчёта."""

    def safe(value):
        return escape(str(value))

    risk_color = RISK_COLORS[
        report["risk_level"]
    ]

    consequences = "".join(
        f"<li>{safe(text)}</li>"
        for text in report["consequences"]
    )

    recommendations = "".join(
        f"<li>{safe(text)}</li>"
        for text in report["recommendations"]
    )

    probabilities = "".join(
        f"<li>{safe(label)}: {value:.2%}</li>"
        for label, value
        in report["probabilities"].items()
    )

    table_rows = ""

    for row in report["rows"]:

        table_rows += f"""
        <tr>
            <td>{row["number"]}</td>
            <td>{safe(row["name"])}</td>
            <td>{safe(row["type"])}</td>
            <td>{safe(row["dependency"])}</td>
            <td>{row["level"]}</td>
            <td>{safe(row["dependency_types"])}</td>
        </tr>
        """

    if not table_rows:

        table_rows = """
        <tr>
            <td colspan="6">
                Зависимые объекты не обнаружены
            </td>
        </tr>
        """

    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">

<title>Отчёт об анализе зависимостей</title>

<style>

body {{
    font-family: Arial, sans-serif;
    max-width: 1100px;
    margin: 40px auto;
    padding: 30px;
    color: #1E293B;
    background: #F1F5F9;
}}

main {{
    background: white;
    padding: 35px;
    border-radius: 12px;
}}

h1, h2 {{
    color: #172D49;
}}

h2 {{
    margin-top: 30px;
    border-bottom: 1px solid #CBD5E1;
    padding-bottom: 10px;
}}

p, li {{
    line-height: 1.6;
}}

.risk {{
    color: {risk_color};
    font-size: 25px;
    font-weight: bold;
}}

table {{
    width: 100%;
    border-collapse: collapse;
    margin-top: 15px;
    font-size: 13px;
}}

th, td {{
    border: 1px solid #CBD5E1;
    padding: 9px;
    text-align: left;
    overflow-wrap: anywhere;
}}

th {{
    background: #254F82;
    color: white;
}}

tr:nth-child(even) {{
    background: #F1F5F9;
}}

img {{
    max-width: 100%;
    height: auto;
}}

.note {{
    color: #64748B;
    font-size: 13px;
}}

@media print {{

    body {{
        margin: 0;
        padding: 0;
        background: white;
    }}

    main {{
        padding: 10px;
    }}

    tr {{
        break-inside: avoid;
    }}

    h2 {{
        break-after: avoid;
    }}

}}

</style>
</head>

<body>
<main>

<p class="note">
    POSTGRESQL DEPENDENCY ANALYZER
</p>

<h1>Отчёт об анализе зависимостей</h1>

<p>Номер отчёта: {safe(report["id"])}</p>
<p>Дата формирования: {safe(report["created_at"])}</p>

<h2>1. Параметры анализа</h2>

<p>База данных: {safe(report["database"])}</p>
<p>Схема: {safe(report["schema"])}</p>
<p>Объект: {safe(report["object_name"])}</p>
<p>Операция: {safe(report["operation"])}</p>
<p>Режим: {safe(report["drop_mode"])}</p>
<p>Модель: {safe(report["model"])}</p>

<h2>2. Прогноз уровня риска</h2>

<p class="risk">
    {safe(report["risk_name"])}
    ({safe(report["risk_level"])})
</p>

<p>
    Оценка принадлежности к классу:
    {report["confidence"]:.2%}
</p>

<ul>{probabilities}</ul>

<h2>3. Статистика зависимостей</h2>

<p>Прямые зависимости: {report["direct_count"]}</p>
<p>Косвенные зависимости: {report["indirect_count"]}</p>
<p>Всего объектов: {report["total"]}</p>
<p>Максимальная глубина: {report["depth"]}</p>

<h2>4. Возможные последствия</h2>

<ul>{consequences}</ul>

<h2>5. Рекомендации</h2>

<ul>{recommendations}</ul>

<h2>6. Граф зависимостей</h2>

<img
    src="data:image/png;base64,{report["graph_image"]}"
    alt="Граф зависимостей"
>

<p class="note">
    Красный — выбранный объект.
    Синяя граница — прямые зависимости.
    Оранжевая граница — косвенные зависимости.
</p>

<h2>7. Объекты для проверки</h2>

<table>

<thead>
<tr>
    <th>№</th>
    <th>Объект</th>
    <th>Тип объекта</th>
    <th>Зависимость</th>
    <th>Уровень</th>
    <th>Типы рёбер</th>
</tr>
</thead>

<tbody>
{table_rows}
</tbody>

</table>

<p class="note">
    Типы рёбер приведены для кратчайших путей
    к анализируемому объекту.
    COLUMN_OF — вспомогательная связь приложения.
</p>

<h2>8. Ограничения анализа</h2>

<p class="note">
    Результаты носят рекомендательный характер.
    Граф отражает потенциально затрагиваемые объекты
    в пределах анализируемой модели зависимостей.
    Оценки классификатора не являются реальными
    вероятностями аварии или потери данных.
    Анализ не выполняет изменения структуры базы данных.
</p>

</main>
</body>
</html>
"""


def download_html(report):

    content = generate_html(report).encode("utf-8")

    ui.download.content(
        content,
        filename=f'report_{report["id"]}.html',
        media_type="text/html"
    )


def download_csv(report):

    columns = [
        "number",
        "name",
        "type",
        "dependency",
        "level",
        "dependency_types"
    ]

    dataframe = pd.DataFrame(
        report["rows"],
        columns=columns
    )

    # Защита текстовых полей при открытии в Excel
    def safe_cell(value):

        if isinstance(value, str):

            if value.lstrip().startswith(
                ("=", "+", "-", "@")
            ):
                return "'" + value

        return value

    for column in [
        "name", "type",
        "dependency", "dependency_types"
    ]:

        dataframe[column] = dataframe[
            column
        ].map(safe_cell)

    content = dataframe.to_csv(
        index=False,
        sep=";"
    ).encode("utf-8-sig")

    ui.download.content(
        content,
        filename=f'dependencies_{report["id"]}.csv',
        media_type="text/csv"
    )