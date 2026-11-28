from reports import (
    create_report,
    download_html,
    download_csv
)
from pathlib import Path
from uuid import uuid4
import base64

from nicegui import ui

from metadata import execute_query
from dependencies import build_graph
from prediction import predict_risk
from visualization import visualize_graph
from layout import (
    create_layout,
    page_title,
    statistic_card
)

from metadata import (
    get_objects,
    get_columns,
    get_constraints,
    get_indexes
)

import pandas as pd
from database import (
    get_connection_config,
    check_connection,
    set_connection_config,
    reset_connection_config,
    enable_read_only
)
import models_page
import reports_page


BASE_DIR = Path(__file__).resolve().parent.parent


OBJECT_TYPES = {
    "table": "Таблица",
    "partitioned_table": "Секционированная таблица",
    "foreign_table": "Внешняя таблица",
    "view": "Представление",
    "materialized_view": "Материализованное представление",
    "column": "Столбец",
    "index": "Индекс",
    "partitioned_index": "Секционированный индекс",
    "constraint": "Ограничение",
    "sequence": "Последовательность"
}


OPERATIONS = {
    "table": [
        "ADD_COLUMN",
        "DROP_TABLE"
    ],
    "column": [
        "DROP_COLUMN",
        "RENAME_COLUMN",
        "ALTER_COLUMN_TYPE"
    ],
    "view": [
        "DROP_VIEW"
    ],
    "index": [
        "DROP_INDEX"
    ],
    "constraint": [
        "DROP_CONSTRAINT"
    ]
}


RISK_COLORS = {
    "LOW": "#16834B",
    "MEDIUM": "#D97706",
    "HIGH": "#DC2626"
}


def get_schemas():
    """Получение списка пользовательских схем."""

    dataframe = execute_query("""
        SELECT nspname
        FROM pg_catalog.pg_namespace
        WHERE nspname NOT IN (
            'information_schema',
            'pg_catalog'
        )
        AND nspname NOT LIKE 'pg_%'
        ORDER BY nspname;
    """)

    return dataframe["nspname"].tolist()


@ui.page("/analysis")
def main_page():

    create_layout("analysis")

    state = {
        "graph": None,
        "nodes": {},
        "result": None
    }
    # Шапка приложения

    with ui.column().classes(
        "w-full max-w-7xl mx-auto p-6 gap-5"
    ):

        ui.label(
            "Анализ изменений структуры базы данных"
        ).classes("text-2xl font-bold text-slate-800")

        connection_status = ui.label(
            "Проверка подключения..."
        ).classes("text-sm")

        # Панель настройки анализа
        with ui.card().classes("w-full p-5"):

            ui.label(
                "Параметры анализа"
            ).classes("text-xl font-bold")

            with ui.row().classes("w-full gap-4"):

                schema_select = ui.select(
                    options=[],
                    label="Схема базы данных"
                ).classes("flex-1 min-w-48")

                object_select = ui.select(
                    options={},
                    label="Объект базы данных",
                    with_input=True
                ).classes("flex-1 min-w-48")

            with ui.row().classes("w-full gap-4"):

                operation_select = ui.select(
                    options=[],
                    label="Операция"
                ).classes("flex-1 min-w-48")

                mode_select = ui.select(
                    options=["NONE"],
                    value="NONE",
                    label="Режим выполнения"
                ).classes("flex-1 min-w-32")

                model_select = ui.select(
                    options={
                        "RF": "Random Forest",
                        "DT": "Decision Tree",
                        "KNN": "K-Nearest Neighbors",
                        "LR": "Logistic Regression"
                    },
                    value="RF",
                    label="Модель"
                ).classes("flex-1 min-w-48")

            analyze_button = ui.button(
                "Выполнить анализ",
                icon="analytics"
            ).classes("w-full")

            ui.label(
                "Анализ не изменяет структуру базы данных."
            ).classes("text-sm text-slate-500")

        # Панель результатов
        result_container = ui.column().classes(
            "w-full gap-4"
        )

        def update_modes():

            operation = operation_select.value

            if operation in (
                "DROP_TABLE",
                "DROP_COLUMN",
                "DROP_VIEW"
            ):
                mode_select.set_options(
                    ["RESTRICT", "CASCADE"],
                    value="RESTRICT"
                )
                mode_select.enable()

            elif operation in (
                "DROP_INDEX",
                "DROP_CONSTRAINT"
            ):
                mode_select.set_options(
                    ["RESTRICT"],
                    value="RESTRICT"
                )
                mode_select.disable()

            else:
                mode_select.set_options(
                    ["NONE"],
                    value="NONE"
                )
                mode_select.disable()

        def update_operations():

            key = object_select.value

            if key not in state["nodes"]:
                operation_select.set_options([])
                update_modes()
                return

            node = state["nodes"][key]

            data = state["graph"].nodes[node]

            operations = OPERATIONS.get(
                data["object_type"], []
            )

            operation_select.set_options(
                operations,
                value=operations[0]
                if operations else None
            )

            update_modes()

        def load_objects():

            schema = schema_select.value

            if not schema:
                return

            try:

                graph = build_graph(schema)

                state["graph"] = graph
                state["nodes"] = {}
                state["result"] = None

                options = {}

                for node, data in graph.nodes(data=True):

                    object_type = data["object_type"]

                    if object_type not in OPERATIONS:
                        continue

                    # Для столбцов доступны операции
                    # только над столбцами таблиц
                    if object_type == "column":

                        parent = (
                            node[0], node[1], 0
                        )

                        if (
                            parent not in graph
                            or graph.nodes[parent][
                                "object_type"
                            ] != "table"
                        ):
                            continue

                    key = "_".join(map(str, node))

                    type_name = OBJECT_TYPES.get(
                        object_type,
                        object_type
                    )

                    options[key] = (
                        f'{data["name"]} ({type_name})'
                    )

                    state["nodes"][key] = node

                options = dict(sorted(
                    options.items(),
                    key=lambda item: item[1]
                ))

                default = next(
                    (
                        key for key, node
                        in state["nodes"].items()
                        if graph.nodes[node]["name"]
                        == "orders"
                        and graph.nodes[node]["object_type"]
                        == "table"
                    ),
                    next(iter(options), None)
                )

                object_select.set_options(
                    options,
                    value=default
                )

                update_operations()

                result_container.clear()

                ui.notify(
                    f"Получено объектов: "
                    f"{graph.number_of_nodes()}",
                    type="positive"
                )

            except Exception as error:

                state["graph"] = None
                state["nodes"] = {}

                object_select.set_options([])
                operation_select.set_options([])
                result_container.clear()

                ui.notify(
                    str(error),
                    type="negative"
                )

        def run_analysis():

            if (
                state["graph"] is None
                or object_select.value
                not in state["nodes"]
                or not operation_select.value
            ):

                ui.notify(
                    "Выберите объект и операцию",
                    type="warning"
                )

                return

            result_container.clear()

            try:

                # Обновление метаданных перед анализом
                graph = build_graph(
                    schema_select.value
                )

                target = state["nodes"][
                    object_select.value
                ]

                result = predict_risk(
                    graph,
                    target,
                    operation_select.value,
                    mode_select.value,
                    model_select.value
                )

                state["graph"] = graph
                state["result"] = result

                affected = result["affected_objects"]

                direct = affected["direct"]
                indirect = affected["indirect"]

                risk_color = RISK_COLORS[
                    result["risk_level"]
                ]

                with result_container:

                    ui.label(
                        "Результаты анализа"
                    ).classes("text-2xl font-bold")

                    ui.label(
                        f'{result["schema"]}.'
                        f'{result["object_name"]} | '
                        f'{result["operation"]} | '
                        f'{result["drop_mode"]}'
                    ).classes("text-slate-600")

                    # Карточки результатов
                    with ui.row().classes(
                        "w-full gap-4"
                    ):

                        with ui.card().classes("flex-1"):

                            ui.label("Уровень риска")

                            ui.label(
                                result["risk_name"]
                            ).classes(
                                "text-2xl font-bold"
                            ).style(
                                f"color: {risk_color}"
                            )

                        with ui.card().classes("flex-1"):

                            ui.label("Оценка класса")

                            ui.label(
                                f'{result["confidence"]:.2%}'
                            ).classes(
                                "text-2xl font-bold"
                            )

                        with ui.card().classes("flex-1"):

                            ui.label("Прямые зависимости")

                            ui.label(
                                str(len(direct))
                            ).classes(
                                "text-2xl font-bold"
                            )

                        with ui.card().classes("flex-1"):

                            ui.label("Косвенные зависимости")

                            ui.label(
                                str(len(indirect))
                            ).classes(
                                "text-2xl font-bold"
                            )

                    # Оценки классов риска
                    with ui.card().classes("w-full"):

                        ui.label(
                            "Оценки классов риска"
                        ).classes("text-lg font-bold")

                        for label in [
                            "LOW", "MEDIUM", "HIGH"
                        ]:

                            probability = result[
                                "probabilities"
                            ].get(label, 0)

                            ui.label(
                                f"{label}: "
                                f"{probability:.2%}"
                            )

                            ui.linear_progress(
                                value=probability,
                                color=RISK_COLORS[label]
                            )

                        ui.label(
                            "Оценки модели не являются "
                            "реальными вероятностями аварии."
                        ).classes(
                            "text-sm text-slate-500"
                        )

                    # Граф зависимостей
                    with ui.card().classes("w-full"):

                        ui.label(
                            "Граф зависимостей"
                        ).classes("text-xl font-bold")

                        filename = (
                            f"web_analysis_{uuid4().hex}"
                        )

                        path = Path(visualize_graph(
                            graph,
                            filename=filename,
                            target=target
                        ))

                        encoded = base64.b64encode(
                            path.read_bytes()
                        ).decode("ascii")

                        ui.image(
                            "data:image/png;base64,"
                            + encoded
                        ).classes("w-full")

                        path.unlink(missing_ok=True)

                        ui.label(
                            "Красный — выбранный объект; "
                            "синяя граница — прямые связи; "
                            "оранжевая — косвенные."
                        ).classes("text-sm")

                        database_name = execute_query("""
                            SELECT current_database() AS name
                        """).iloc[0]["name"]

                        report = create_report(
                            result=result,
                            graph=graph,
                            target=target,
                            graph_image=encoded,
                            database=database_name
                        )

                        state["report"] = report

                        ui.separator()

                        with ui.row().classes("w-full gap-3"):

                            ui.button(
                                "Скачать HTML-отчёт",
                                icon="download",
                                on_click=lambda: download_html(report)
                            ).props("no-caps")

                            ui.button(
                                "Скачать CSV",
                                icon="table_chart",
                                on_click=lambda: download_csv(report)
                            ).props("outline no-caps")

                            ui.button(
                                "Перейти к отчётам",
                                icon="description",
                                on_click=lambda:
                                ui.navigate.to("/reports")
                            ).props("flat no-caps")

                    # Таблица объектов
                    with ui.card().classes("w-full"):

                        ui.label(
                            "Объекты для проверки"
                        ).classes("text-xl font-bold")

                        rows = []

                        for number, item in enumerate(
                            direct + indirect,
                            start=1
                        ):

                            rows.append({
                                "id": number,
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
                                "level": item["level"]
                            })

                        columns = [
                            {
                                "name": "name",
                                "label": "Объект",
                                "field": "name",
                                "align": "left",
                                "sortable": True
                            },
                            {
                                "name": "type",
                                "label": "Тип объекта",
                                "field": "type",
                                "align": "left",
                                "sortable": True
                            },
                            {
                                "name": "dependency",
                                "label": "Зависимость",
                                "field": "dependency",
                                "align": "left"
                            },
                            {
                                "name": "level",
                                "label": "Уровень",
                                "field": "level",
                                "sortable": True
                            }
                        ]

                        ui.table(
                            columns=columns,
                            rows=rows,
                            row_key="id",
                            pagination=10
                        ).classes("w-full")

                        ui.label(
                            f'Всего объектов: '
                            f'{affected["total"]}'
                        ).classes("font-bold")

                ui.notify(
                    "Анализ успешно завершён",
                    type="positive"
                )

            except Exception as error:

                ui.notify(
                    f"Ошибка анализа: {error}",
                    type="negative"
                )

        # Привязка действий к элементам интерфейса
        schema_select.on_value_change(
            lambda e: load_objects()
        )

        object_select.on_value_change(
            lambda e: update_operations()
        )

        operation_select.on_value_change(
            lambda e: update_modes()
        )

        analyze_button.on(
            "click",
            run_analysis
        )

        # Первоначальное подключение к БД
        try:

            database = execute_query("""
                SELECT current_database() AS name;
            """).iloc[0]["name"]

            connection_status.set_text(
                f"Подключено к PostgreSQL: {database}"
            )

            connection_status.style(
                "color: #16834B"
            )

            schemas = get_schemas()

            schema_select.set_options(
                schemas,
                value="public"
                if "public" in schemas
                else next(iter(schemas), None)
            )

            load_objects()

        except Exception as error:

            connection_status.set_text(
                f"Ошибка подключения: {error}"
            )

            connection_status.style(
                "color: #DC2626"
            )
@ui.page("/")
def home_page():

    create_layout("home")

    with ui.column().classes(
        "w-full max-w-7xl mx-auto p-6 gap-5"
    ):

        page_title(
            "Главная",
            "Обзор системы анализа зависимостей PostgreSQL"
        )

        # Проверка подключения
        with ui.card().classes("w-full rounded-xl"):

            try:

                database = execute_query("""
                    SELECT current_database() AS name
                """).iloc[0]["name"]

                with ui.row().classes("items-center"):

                    ui.icon(
                        "check_circle",
                        color="positive",
                        size="26px"
                    )

                    ui.label(
                        f"Подключено к PostgreSQL: {database}"
                    ).classes("text-green-700")

            except Exception:

                ui.label(
                    "Подключение к БД отсутствует"
                ).classes("text-red-600")

        # Статистика исследования
        ui.label(
            "Результаты исследования"
        ).classes("text-xl font-bold")

        try:

            experiments = pd.read_csv(
                BASE_DIR / "data" /
                "experiment_results.csv"
            )

            dataset = pd.read_csv(
                BASE_DIR / "data" / "dataset.csv"
            )

            model_count = sum(
                (
                    BASE_DIR / "models" /
                    f"{name}_model.joblib"
                ).exists()
                for name in ["lr", "knn", "dt", "rf"]
            )

            with ui.row().classes("w-full gap-4"):

                statistic_card(
                    "Эксперименты",
                    len(experiments),
                    "science"
                )

                statistic_card(
                    "Наблюдения",
                    len(dataset),
                    "dataset"
                )

                statistic_card(
                    "Модели ML",
                    model_count,
                    "psychology"
                )

                statistic_card(
                    "Экспериментальные схемы",
                    dataset["schema_id"].nunique(),
                    "account_tree"
                )

        except Exception:

            ui.label(
                "Статистика исследования недоступна"
            ).classes("text-slate-500")

        # Назначение приложения
        with ui.card().classes(
            "w-full p-6 rounded-xl"
        ):

            ui.label(
                "О системе"
            ).classes("text-xl font-bold")

            ui.label(
                "Приложение предназначено для анализа "
                "зависимостей объектов реляционной базы "
                "данных PostgreSQL при изменении её "
                "структуры."
            ).classes("text-slate-600")

            ui.label(
                "Основные возможности"
            ).classes("text-lg font-bold mt-3")

            capabilities = [
                "Автоматическое получение метаданных",
                "Построение ориентированного графа",
                "Поиск прямых и косвенных зависимостей",
                "Прогнозирование уровня риска",
                "Визуализация графа зависимостей",
                "Сравнение моделей машинного обучения"
            ]

            for capability in capabilities:

                with ui.row().classes("items-center"):

                    ui.icon(
                        "check_circle",
                        color="positive"
                    )

                    ui.label(capability)

        with ui.row().classes("w-full gap-4"):

            ui.button(
                "Перейти к анализу",
                icon="analytics",
                on_click=lambda:
                ui.navigate.to("/analysis")
            ).props("no-caps")

            ui.button(
                "Посмотреть структуру БД",
                icon="account_tree",
                on_click=lambda:
                ui.navigate.to("/structure")
            ).props("outline no-caps") 
@ui.page("/structure")
def structure_page():

    create_layout("structure")

    with ui.column().classes(
        "w-full max-w-7xl mx-auto p-6 gap-5"
    ):

        page_title(
            "Структура базы данных",
            "Просмотр объектов и метаданных PostgreSQL"
        )

        with ui.card().classes("w-full rounded-xl"):

            schema_select = ui.select(
                options=[],
                label="Выберите схему"
            ).classes("w-full")

            refresh_button = ui.button(
                "Обновить метаданные",
                icon="refresh"
            ).props("no-caps")

        content = ui.column().classes("w-full gap-4")

        def show_table(dataframe):

            dataframe = dataframe.fillna("")

            columns = [
                {
                    "name": column,
                    "label": column,
                    "field": column,
                    "align": "left",
                    "sortable": True
                }
                for column in dataframe.columns
            ]

            rows = dataframe.to_dict("records")

            for number, row in enumerate(rows):
                row["_id"] = number

            table = ui.table(
                columns=columns,
                rows=rows,
                row_key="_id",
                pagination=10
            ).classes("w-full")

            search = ui.input(
                placeholder="Поиск по таблице"
            ).props(
                "outlined dense clearable"
            ).classes("w-full")

            search.bind_value_to(
                table, "filter"
            )

        def load_structure():

            schema = schema_select.value

            if not schema:
                return

            content.clear()

            try:

                objects = get_objects(schema)
                columns = get_columns(schema)
                constraints = get_constraints(schema)
                indexes = get_indexes(schema)

                with content:

                    with ui.row().classes("w-full gap-4"):

                        statistic_card(
                            "Объекты",
                            len(objects),
                            "storage"
                        )

                        statistic_card(
                            "Столбцы",
                            len(columns),
                            "view_column"
                        )

                        statistic_card(
                            "Ограничения",
                            len(constraints),
                            "verified_user"
                        )

                        statistic_card(
                            "Индексы",
                            len(indexes),
                            "speed"
                        )

                    with ui.card().classes("w-full"):

                        with ui.tabs().classes(
                            "w-full"
                        ) as tabs:

                            objects_tab = ui.tab(
                                "Объекты"
                            )

                            columns_tab = ui.tab(
                                "Столбцы"
                            )

                            constraints_tab = ui.tab(
                                "Ограничения"
                            )

                            indexes_tab = ui.tab(
                                "Индексы"
                            )

                        with ui.tab_panels(
                            tabs,
                            value=objects_tab
                        ).classes("w-full"):

                            with ui.tab_panel(
                                objects_tab
                            ):
                                show_table(objects)

                            with ui.tab_panel(
                                columns_tab
                            ):
                                show_table(columns)

                            with ui.tab_panel(
                                constraints_tab
                            ):
                                show_table(constraints)

                            with ui.tab_panel(
                                indexes_tab
                            ):
                                show_table(indexes)

            except Exception as error:

                ui.notify(
                    f"Ошибка получения метаданных: {error}",
                    type="negative"
                )

        schema_select.on_value_change(
            lambda e: load_structure()
        )

        refresh_button.on(
            "click",
            load_structure
        )

        try:

            schemas = get_schemas()

            schema_select.set_options(
                schemas,
                value="public"
                if "public" in schemas
                else next(iter(schemas), None)
            )

            load_structure()

        except Exception as error:

            ui.notify(
                str(error),
                type="negative"
            )
@ui.page("/about")
def about_page():

    create_layout("about")

    with ui.column().classes(
        "w-full max-w-7xl mx-auto p-6 gap-5"
    ):

        page_title(
            "О приложении",
            "Назначение и технологии разработки"
        )

        with ui.card().classes("w-full p-6"):

            ui.label(
                "PostgreSQL Dependency Analyzer"
            ).classes("text-2xl font-bold")

            ui.label(
                "Версия 1.0"
            ).classes("text-slate-500")

            ui.separator()

            ui.label(
                "Тема научно-исследовательской работы"
            ).classes("text-lg font-bold")

            ui.label(
                "Разработка приложения для анализа "
                "зависимостей объектов реляционной "
                "базы данных PostgreSQL при изменении "
                "её структуры."
            )

        with ui.card().classes("w-full p-6"):

            ui.label(
                "Используемые технологии"
            ).classes("text-xl font-bold")

            technologies = {
                "Python": "Язык программирования",
                "PostgreSQL": "Система управления БД",
                "psycopg2": "Подключение к PostgreSQL",
                "pandas": "Обработка данных",
                "NumPy": "Числовые вычисления",
                "NetworkX": "Работа с графами",
                "Graphviz": "Визуализация зависимостей",
                "scikit-learn": "Машинное обучение",
                "NiceGUI": "Веб-интерфейс",
                "joblib": "Хранение обученных моделей",
                "python-dotenv": "Настройки подключения"
            }

            for name, description in technologies.items():

                with ui.row().classes(
                    "w-full items-center gap-4"
                ):

                    ui.label(name).classes(
                        "font-bold w-40 text-blue-900"
                    )

                    ui.label(description).classes(
                        "text-slate-600"
                    )

                ui.separator()

        with ui.card().classes("w-full p-6"):

            ui.label(
                "Методика анализа"
            ).classes("text-xl font-bold")

            ui.label(
                "Для выявления потенциально затрагиваемых "
                "объектов используется алгоритм обхода "
                "графа в ширину (BFS). Для прогнозирования "
                "уровня риска применяются обученные "
                "модели машинного обучения."
            )

            ui.label(
                "Результаты прогнозирования носят "
                "рекомендательный характер и не "
                "гарантируют отсутствие негативных "
                "последствий изменения структуры БД."
            ).classes("text-slate-500") 
@ui.page("/connection")
def connection_page():

    create_layout("connection")

    config = get_connection_config()

    with ui.column().classes(
        "w-full max-w-5xl mx-auto p-6 gap-5"
    ):

        page_title(
            "Подключение к базе данных",
            "Настройка соединения с сервером PostgreSQL"
        )

        with ui.card().classes(
            "w-full p-6 rounded-xl"
        ):

            ui.label(
                "Параметры подключения"
            ).classes("text-xl font-bold")

            with ui.row().classes("w-full gap-4"):

                host_input = ui.input(
                    "Адрес сервера",
                    value=config["host"]
                ).props(
                    "outlined"
                ).classes("flex-1 min-w-48")

                port_input = ui.input(
                    "Порт",
                    value=str(config["port"])
                ).props(
                    "outlined"
                ).classes("w-40")

            with ui.row().classes("w-full gap-4"):

                database_input = ui.input(
                    "Название базы данных",
                    value=config["database"]
                ).props(
                    "outlined"
                ).classes("flex-1 min-w-48")

                user_input = ui.input(
                    "Имя пользователя",
                    value=config["user"]
                ).props(
                    "outlined"
                ).classes("flex-1 min-w-48")

            password_input = ui.input(
                "Пароль",
                password=True,
                password_toggle_button=True
            ).props(
                "outlined"
            ).classes("w-full")

            with ui.row().classes("w-full gap-3"):

                check_button = ui.button(
                    "Проверить соединение",
                    icon="wifi_tethering"
                ).props("outline no-caps")

                connect_button = ui.button(
                    "Подключиться",
                    icon="storage"
                ).props("no-caps")

                reset_button = ui.button(
                    "Восстановить настройки",
                    icon="restart_alt"
                ).props("flat no-caps")

            ui.label(
                "Пароль не сохраняется в файлах приложения."
            ).classes("text-sm text-slate-500")

        status_container = ui.column().classes(
            "w-full gap-4"
        )

        def read_config():

            port = int(port_input.value)

            if not 1 <= port <= 65535:

                raise ValueError(
                    "Некорректный номер порта"
                )

            new_config = {
                "host": host_input.value.strip(),
                "port": port,
                "database": database_input.value.strip(),
                "user": user_input.value.strip(),
                "password": password_input.value
            }

            for key in ["host", "database", "user"]:

                if not new_config[key]:

                    raise ValueError(
                        "Заполните обязательные поля"
                    )

            return new_config

        def show_connection(information, active=True):

            status_container.clear()

            with status_container:

                with ui.card().classes(
                    "w-full p-6 rounded-xl"
                ):

                    ui.label(
                        "Текущее подключение"
                        if active
                        else "Результат проверки"
                    ).classes("text-xl font-bold")

                    with ui.row().classes(
                        "items-center"
                    ):

                        ui.icon(
                            "check_circle",
                            color="positive",
                            size="32px"
                        )

                        ui.label(
                            "Соединение установлено"
                            if active
                            else "Проверка успешна"
                        ).classes(
                            "text-green-700 font-bold"
                        )

                    ui.separator()

                    ui.label(
                        f'База данных: '
                        f'{information["database"]}'
                    )

                    ui.label(
                        f'Пользователь: '
                        f'{information["user"]}'
                    )

                    ui.label(
                        f'Версия: '
                        f'{information["version"]}'
                    ).classes("text-slate-600")

                    if active:

                        ui.button(
                            "Перейти к анализу",
                            icon="analytics",
                            on_click=lambda:
                            ui.navigate.to("/analysis")
                        ).props("no-caps")

        def check_database():

            try:

                new_config = read_config()

                information = check_connection(
                    new_config
                )

                show_connection(
                    information,
                    active=False
                )

                ui.notify(
                    "Проверка соединения успешна",
                    type="positive"
                )

            except Exception:

                ui.notify(
                    "Не удалось установить соединение. "
                    "Проверьте параметры и пароль.",
                    type="negative"
                )

        def connect_database():

            try:

                new_config = read_config()

                information = set_connection_config(
                    new_config
                )

                password_input.set_value("")

                show_connection(information)

                ui.notify(
                    "База данных успешно подключена",
                    type="positive"
                )

            except Exception:

                ui.notify(
                    "Ошибка подключения. "
                    "Предыдущее подключение сохранено.",
                    type="negative"
                )

        def reset_database():

            try:

                information = reset_connection_config()

                current = get_connection_config()

                host_input.set_value(
                    current["host"]
                )

                port_input.set_value(
                    str(current["port"])
                )

                database_input.set_value(
                    current["database"]
                )

                user_input.set_value(
                    current["user"]
                )

                password_input.set_value("")

                show_connection(information)

                ui.notify(
                    "Исходные настройки восстановлены",
                    type="positive"
                )

            except Exception:

                ui.notify(
                    "Не удалось восстановить подключение",
                    type="negative"
                )

        check_button.on(
            "click",
            check_database
        )

        connect_button.on(
            "click",
            connect_database
        )

        reset_button.on(
            "click",
            reset_database
        )

        # Отображение текущего подключения
        try:

            information = execute_query("""
                SELECT
                    current_database() AS database,
                    current_user AS user,
                    version() AS version;
            """).iloc[0].to_dict()

            show_connection(information)

        except Exception:

            ui.label(
                "Активное подключение недоступно"
            ).classes("text-red-600")          


if __name__ in {"__main__", "__mp_main__"}:

    enable_read_only()

    ui.run(
        title="PostgreSQL Dependency Analyzer",
        host="127.0.0.1",
        port=8080,
        reload=False
    )