from nicegui import ui

from layout import (
    create_layout,
    page_title,
    statistic_card
)

from reports import (
    get_reports,
    download_html,
    download_csv,
    RISK_COLORS
)


@ui.page("/reports")
def reports_page():

    create_layout("reports")

    with ui.column().classes(
        "w-full max-w-7xl mx-auto p-6 gap-5"
    ):

        page_title(
            "Отчёты",
            "Результаты анализа и рекомендации "
            "по изменению структуры базы данных"
        )

        reports = get_reports()

        if not reports:

            with ui.card().classes(
                "w-full p-8 items-center"
            ):

                ui.icon(
                    "description",
                    size="64px"
                ).classes("text-slate-400")

                ui.label(
                    "Отчёты пока отсутствуют"
                ).classes("text-xl font-bold")

                ui.label(
                    "Выполните анализ зависимостей, "
                    "чтобы сформировать первый отчёт."
                ).classes("text-slate-500")

                ui.button(
                    "Перейти к анализу",
                    icon="analytics",
                    on_click=lambda:
                    ui.navigate.to("/analysis")
                ).props("no-caps")

            return

        with ui.card().classes(
            "w-full rounded-xl"
        ):

            ui.label(
                "История анализов"
            ).classes("text-xl font-bold")

            options = {
                report["id"]: (
                    f'{report["created_at"]} | '
                    f'{report["database"]} | '
                    f'{report["schema"]}.'
                    f'{report["object_name"]} | '
                    f'{report["operation"]} | '
                    f'{report["risk_level"]}'
                )

                for report in reports
            }

            report_select = ui.select(
                options=options,
                value=reports[0]["id"],
                label="Выберите отчёт"
            ).classes("w-full")

            ui.label(
                "Хранятся последние 20 анализов "
                "за время работы приложения."
            ).classes("text-sm text-slate-500")

        content = ui.column().classes(
            "w-full gap-4"
        )

        def show_report():

            content.clear()

            report = next(
                (
                    item for item in reports
                    if item["id"] == report_select.value
                ),
                None
            )

            if report is None:
                return

            with content:

                # Общие сведения
                with ui.card().classes(
                    "w-full p-5 rounded-xl"
                ):

                    ui.label(
                        "Параметры анализа"
                    ).classes("text-xl font-bold")

                    ui.label(
                        f'Дата: {report["created_at"]}'
                    )

                    ui.label(
                        f'База данных: '
                        f'{report["database"]}'
                    )

                    ui.label(
                        f'Объект: {report["schema"]}.'
                        f'{report["object_name"]}'
                    )

                    ui.label(
                        f'Операция: '
                        f'{report["operation"]}'
                    )

                    ui.label(
                        f'Режим: {report["drop_mode"]}'
                    )

                    ui.label(
                        f'Модель: {report["model"]}'
                    )

                # Уровень риска
                with ui.card().classes(
                    "w-full p-5 rounded-xl"
                ):

                    ui.label(
                        "Прогноз уровня риска"
                    ).classes("text-xl font-bold")

                    ui.label(
                        report["risk_name"]
                    ).classes(
                        "text-3xl font-bold"
                    ).style(
                        "color: "
                        + RISK_COLORS[
                            report["risk_level"]
                        ]
                    )

                    ui.label(
                        f'Оценка класса: '
                        f'{report["confidence"]:.2%}'
                    )

                # Статистика
                with ui.row().classes("w-full gap-4"):

                    statistic_card(
                        "Прямые зависимости",
                        report["direct_count"],
                        "link"
                    )

                    statistic_card(
                        "Косвенные зависимости",
                        report["indirect_count"],
                        "account_tree"
                    )

                    statistic_card(
                        "Всего объектов",
                        report["total"],
                        "storage"
                    )

                    statistic_card(
                        "Глубина",
                        report["depth"],
                        "layers"
                    )

                # Возможные последствия
                with ui.card().classes(
                    "w-full p-5 rounded-xl"
                ):

                    ui.label(
                        "Возможные последствия"
                    ).classes("text-xl font-bold")

                    for text in report["consequences"]:

                        with ui.row().classes(
                            "items-center"
                        ):

                            ui.icon(
                                "warning",
                                color="warning"
                            )

                            ui.label(text).classes(
                                "flex-1"
                            )

                # Рекомендации
                with ui.card().classes(
                    "w-full p-5 rounded-xl"
                ):

                    ui.label(
                        "Рекомендации"
                    ).classes("text-xl font-bold")

                    for text in report[
                        "recommendations"
                    ]:

                        with ui.row().classes(
                            "items-center"
                        ):

                            ui.icon(
                                "check_circle",
                                color="positive"
                            )

                            ui.label(text).classes(
                                "flex-1"
                            )

                # Граф зависимостей
                with ui.card().classes(
                    "w-full p-5 rounded-xl"
                ):

                    ui.label(
                        "Граф зависимостей"
                    ).classes("text-xl font-bold")

                    ui.image(
                        "data:image/png;base64,"
                        + report["graph_image"]
                    ).classes("w-full")

                # Таблица объектов
                with ui.card().classes(
                    "w-full p-5 rounded-xl"
                ):

                    ui.label(
                        "Объекты для проверки"
                    ).classes("text-xl font-bold")

                    fields = {
                        "number": "№",
                        "name": "Объект",
                        "type": "Тип объекта",
                        "dependency": "Зависимость",
                        "level": "Уровень",
                        "dependency_types": "Типы рёбер"
                    }

                    columns = [
                        {
                            "name": key,
                            "label": label,
                            "field": key,
                            "align": "left",
                            "sortable": True
                        }

                        for key, label in fields.items()
                    ]

                    ui.table(
                        columns=columns,
                        rows=report["rows"],
                        row_key="number",
                        pagination=10
                    ).classes("w-full")

                    ui.label(
                        "Типы рёбер указаны для "
                        "кратчайших путей к цели. "
                        "COLUMN_OF — вспомогательная "
                        "связь приложения."
                    ).classes(
                        "text-sm text-slate-500"
                    )

                # Скачивание
                with ui.card().classes(
                    "w-full p-5 rounded-xl"
                ):

                    ui.label(
                        "Экспорт результатов"
                    ).classes("text-xl font-bold")

                    with ui.row().classes(
                        "w-full gap-3"
                    ):

                        ui.button(
                            "Скачать HTML-отчёт",
                            icon="download",
                            on_click=lambda:
                            download_html(report)
                        ).props("no-caps")

                        ui.button(
                            "Скачать CSV",
                            icon="table_chart",
                            on_click=lambda:
                            download_csv(report)
                        ).props("outline no-caps")

                    ui.label(
                        "HTML-отчёт можно открыть "
                        "в браузере и сохранить в PDF "
                        "через меню печати."
                    ).classes(
                        "text-sm text-slate-500"
                    )

                ui.label(
                    "Результаты анализа носят "
                    "рекомендательный характер. "
                    "Прогноз модели не гарантирует "
                    "отсутствие негативных последствий."
                ).classes("text-sm text-slate-500")

        report_select.on_value_change(
            lambda e: show_report()
        )

        show_report()