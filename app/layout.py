from nicegui import ui


def create_layout(active_page="home"):
    """Создание общего оформления приложения."""

    ui.colors(
        primary="#254F82",
        secondary="#64748B",
        positive="#16834B",
        negative="#DC2626",
        warning="#D97706"
    )

    ui.query("body").style(
        "background-color: #F1F5F9;"
    )

    # Боковое меню
    with ui.left_drawer(
        value=True
    ).classes("bg-white").props(
        "bordered"
    ) as drawer:

        with ui.column().classes(
            "w-full p-4 gap-4"
        ):

            ui.label(
                "РАБОЧАЯ ОБЛАСТЬ"
            ).classes(
                "text-xs font-bold text-slate-400"
            )

            menu_items = [
                ("home", "Главная",
                 "home", "/"),

                ("connection", "Подключение к БД",
                "storage", "/connection"),

                ("structure", "Структура БД",
                 "account_tree", "/structure"),

                ("analysis", "Анализ зависимостей",
                 "hub", "/analysis"),

                ("models", "Модели ML",
                "bar_chart", "/models"),

                ("reports", "Отчёты",
                "description", "/reports"),

                ("about", "О приложении",
                 "info", "/about")
            ]

            for key, label, icon, route in menu_items:

                button = ui.button(
                    label,
                    icon=icon,
                    on_click=(
                        lambda path=route:
                        ui.navigate.to(path)
                    ) if route else None
                ).props(
                    "flat no-caps align=left"
                ).classes(
                    "w-full justify-start py-2"
                )

                if key == active_page:

                    button.style(
                        "background: #E4EDF8;"
                        "color: #254F82;"
                        "font-weight: 600;"
                        "border-radius: 8px;"
                    )

                else:

                    button.style(
                        "color: #475569;"
                    )

                if route is None:

                    button.disable()

                    button.tooltip(
                        "Раздел находится в разработке"
                    )

            ui.separator()

            ui.label(
                "PostgreSQL Dependency Analyzer"
            ).classes(
                "text-xs text-slate-500"
            )

            ui.label(
                "Версия 1.0"
            ).classes(
                "text-xs text-slate-400"
            )

    # Верхняя панель
    with ui.header().classes(
        "items-center px-5 py-3"
    ).style(
        "background: #172D49;"
    ):

        ui.button(
            icon="menu",
            on_click=drawer.toggle
        ).props("flat round color=white")

        ui.icon(
            "storage",
            size="32px"
        )

        with ui.column().classes("gap-0"):

            ui.label(
                "PostgreSQL Dependency Analyzer"
            ).classes(
                "text-xl font-bold"
            )

            ui.label(
                "Интеллектуальный анализ структуры БД"
            ).classes(
                "text-xs text-blue-100"
            )


def page_title(title, description):
    """Заголовок и описание страницы."""

    ui.label(title).classes(
        "text-3xl font-bold text-slate-800"
    )

    ui.label(description).classes(
        "text-sm text-slate-500"
    )


def statistic_card(label, value, icon):
    """Карточка статистического показателя."""

    with ui.card().classes(
        "flex-1 min-w-40 p-5 rounded-xl"
    ):

        ui.icon(
            icon,
            size="28px"
        ).style(
            "color: #254F82;"
        )

        ui.label(label).classes(
            "text-sm text-slate-500"
        )

        ui.label(str(value)).classes(
            "text-3xl font-bold text-slate-800"
        )