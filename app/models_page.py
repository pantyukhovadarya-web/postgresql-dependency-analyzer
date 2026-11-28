from pathlib import Path

import pandas as pd

from nicegui import ui

from layout import (
    create_layout,
    page_title,
    statistic_card
)
from validation_page import render_validation_section


BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
DATA_DIR = BASE_DIR / "data"


MODEL_NAMES = {
    "LR": "Logistic Regression",
    "KNN": "K-Nearest Neighbors",
    "DT": "Decision Tree",
    "RF": "Random Forest"
}


METRIC_NAMES = {
    "accuracy": "Accuracy",
    "precision_macro": "Precision Macro",
    "recall_macro": "Recall Macro",
    "f1_macro": "Macro F1",
    "recall_high": "Recall HIGH",
    "cv_f1_macro": "CV Macro F1",
    "cv_recall_high": "CV Recall HIGH"
}


MODEL_COLORS = {
    "LR": "#7895B2",
    "KNN": "#67A9A1",
    "DT": "#D6A653",
    "RF": "#254F82"
}


CLASSES = ["LOW", "MEDIUM", "HIGH"]


@ui.page("/models")
def models_page():

    create_layout("models")

    with ui.column().classes(
        "w-full max-w-7xl mx-auto p-6 gap-5"
    ):

        page_title(
            "Модели машинного обучения",
            "Результаты обучения и сравнения "
            "алгоритмов классификации риска"
        )

        # Загрузка результатов исследования
        try:

            comparison = pd.read_csv(
                OUTPUT_DIR / "model_comparison.csv"
            )

            dataset = pd.read_csv(
                DATA_DIR / "dataset.csv"
            )

            predictions = pd.read_csv(
                OUTPUT_DIR / "test_predictions.csv"
            )

        except Exception:

            ui.label(
                "Результаты обучения не найдены. "
                "Запустите ml/train_models.py."
            ).classes("text-red-600")

            return

        best_model = comparison.sort_values(
            by=[
                "cv_f1_macro",
                "cv_recall_high"
            ],
            ascending=False
        ).iloc[0]["model"]

        # Основные показатели
        with ui.row().classes("w-full gap-4"):

            statistic_card(
                "Обучающая выборка",
                len(dataset) - len(predictions),
                "school"
            )

            statistic_card(
                "Тестовая выборка",
                len(predictions),
                "science"
            )

            statistic_card(
                "Лидер кросс-валидации",
                best_model,
                "emoji_events"
            )

            statistic_card(
                "Основная модель",
                "RF",
                "psychology"
            )

        # Сравнительная таблица
        with ui.card().classes(
            "w-full p-5 rounded-xl"
        ):

            ui.label(
                "Сравнение эффективности моделей"
            ).classes("text-xl font-bold")

            columns = [
                {
                    "name": "model",
                    "label": "Модель",
                    "field": "model",
                    "align": "left"
                }
            ]

            for key, name in METRIC_NAMES.items():

                columns.append({
                    "name": key,
                    "label": name,
                    "field": key,
                    "sortable": True
                })

            columns.append({
                "name": "cv_f1_std",
                "label": "CV F1 Std",
                "field": "cv_f1_std",
                "sortable": True
            })

            rows = comparison.round(4).to_dict(
                "records"
            )

            ui.table(
                columns=columns,
                rows=rows,
                row_key="model",
                pagination=10
            ).classes("w-full")

            ui.label(
                "Метрики представлены в диапазоне "
                "от 0 до 1."
            ).classes("text-sm text-slate-500")

        # Интерактивная диаграмма
        with ui.card().classes(
            "w-full p-5 rounded-xl"
        ):

            ui.label(
                "Диаграмма эффективности"
            ).classes("text-xl font-bold")

            metric_select = ui.select(
                options=METRIC_NAMES,
                value="f1_macro",
                label="Показатель эффективности"
            ).classes("w-full")

            chart_container = ui.column().classes(
                "w-full"
            )

            def update_chart():

                chart_container.clear()

                metric = metric_select.value

                chart_data = []

                for name in [
                    "LR", "KNN", "DT", "RF"
                ]:

                    model_row = comparison[
                        comparison["model"] == name
                    ].iloc[0]

                    chart_data.append({
                        "value": round(
                            float(model_row[metric])
                            * 100, 2
                        ),
                        "itemStyle": {
                            "color": MODEL_COLORS[name]
                        }
                    })

                with chart_container:

                    ui.echart({
                        "tooltip": {
                            "trigger": "axis"
                        },

                        "grid": {
                            "left": "8%",
                            "right": "8%",
                            "bottom": "10%"
                        },

                        "xAxis": {
                            "type": "category",
                            "data": [
                                "LR", "KNN", "DT", "RF"
                            ]
                        },

                        "yAxis": {
                            "type": "value",
                            "min": 0,
                            "max": 100,
                            "axisLabel": {
                                "formatter": "{value}%"
                            }
                        },

                        "series": [{
                            "type": "bar",
                            "data": chart_data,
                            "barMaxWidth": 75,
                            "label": {
                                "show": True,
                                "position": "top",
                                "formatter": "{c}%"
                            }
                        }]
                    }).classes("w-full h-80")

            metric_select.on_value_change(
                lambda e: update_chart()
            )

            update_chart()

        # Матрица ошибок
        with ui.card().classes(
            "w-full p-5 rounded-xl"
        ):

            ui.label(
                "Матрица ошибок классификации"
            ).classes("text-xl font-bold")

            model_select = ui.select(
                options=MODEL_NAMES,
                value="RF",
                label="Выберите модель"
            ).classes("w-full")

            matrix_container = ui.column().classes(
                "w-full"
            )

            def update_matrix():

                matrix_container.clear()

                model = model_select.value

                matrix_path = (
                    OUTPUT_DIR /
                    f"confusion_{model.lower()}.csv"
                )

                try:

                    matrix = pd.read_csv(
                        matrix_path,
                        index_col=0
                    )

                    matrix = matrix.loc[
                        CLASSES, CLASSES
                    ]

                except Exception:

                    with matrix_container:

                        ui.label(
                            "Матрица ошибок недоступна"
                        ).classes("text-red-600")

                    return

                heatmap_data = []

                for row in range(3):

                    for column in range(3):

                        heatmap_data.append([
                            column,
                            row,
                            int(
                                matrix.iloc[row, column]
                            )
                        ])

                total = int(
                    matrix.to_numpy().sum()
                )

                correct = int(
                    matrix.to_numpy().trace()
                )

                errors = total - correct

                missed_high = int(
                    matrix.loc[
                        "HIGH", ["LOW", "MEDIUM"]
                    ].sum()
                )

                with matrix_container:

                    ui.echart({
                        "tooltip": {
                            "position": "top"
                        },

                        "grid": {
                            "left": "18%",
                            "right": "12%",
                            "top": "15%",
                            "bottom": "20%"
                        },

                        "xAxis": {
                            "type": "category",
                            "data": CLASSES,
                            "name": "Прогноз",
                            "nameLocation": "middle",
                            "nameGap": 30
                        },

                        "yAxis": {
                            "type": "category",
                            "data": CLASSES,
                            "inverse": True,
                            "name": "Фактический класс"
                        },

                        "visualMap": {
                            "min": 0,
                            "max": max(
                                1,
                                int(
                                    matrix.to_numpy().max()
                                )
                            ),
                            "orient": "horizontal",
                            "left": "center",
                            "bottom": 0,
                            "calculable": True,
                            "inRange": {
                                "color": [
                                    "#F1F5F9",
                                    "#93B4D6",
                                    "#254F82"
                                ]
                            }
                        },

                        "series": [{
                            "type": "heatmap",
                            "data": heatmap_data,
                            "label": {
                                "show": True,
                                "fontSize": 18
                            }
                        }]
                    }).classes("w-full h-96")

                    with ui.row().classes(
                        "w-full gap-4"
                    ):

                        statistic_card(
                            "Верные прогнозы",
                            f"{correct} / {total}",
                            "check_circle"
                        )

                        statistic_card(
                            "Ошибки",
                            errors,
                            "error_outline"
                        )

                        statistic_card(
                            "Пропущено HIGH",
                            missed_high,
                            "warning"
                        )

                    ui.label(
                        "Строки — фактические классы, "
                        "столбцы — предсказанные классы. "
                        "Диагональные элементы обозначают "
                        "правильные прогнозы."
                    ).classes(
                        "text-sm text-slate-500"
                    )

            model_select.on_value_change(
                lambda e: update_matrix()
            )

            update_matrix()

        # Описание алгоритмов
        with ui.card().classes(
            "w-full p-5 rounded-xl"
        ):

            ui.label(
                "Используемые алгоритмы"
            ).classes("text-xl font-bold")

            descriptions = {
                "LR": (
                    "Логистическая регрессия — "
                    "линейная модель классификации."
                ),

                "KNN": (
                    "Метод ближайших соседей — "
                    "классификация на основе "
                    "сходства наблюдений."
                ),

                "DT": (
                    "Дерево решений — классификация "
                    "с помощью последовательности "
                    "логических условий."
                ),

                "RF": (
                    "Случайный лес — ансамбль "
                    "деревьев решений, объединяющий "
                    "результаты нескольких моделей."
                )
            }

            for key, description in (
                descriptions.items()
            ):

                ui.label(
                    f"{key} — {MODEL_NAMES[key]}"
                ).classes(
                    "font-bold text-blue-900"
                )

                ui.label(description).classes(
                    "text-slate-600"
                )

                ui.separator()

        # Выводы исследования
        with ui.card().classes(
            "w-full p-5 rounded-xl"
        ):

            ui.label(
                "Результаты исследования"
            ).classes("text-xl font-bold")

            ui.label(
                f"Наилучший результат по среднему "
                f"Macro F1 при кросс-валидации "
                f"показала модель "
                f"{MODEL_NAMES[best_model]}."
            )

            ui.label(
                "В качестве основной модели "
                "приложения используется Random Forest "
                "в соответствии с техническим заданием."
            )

            ui.label(
                "Обучение и тестирование выполнялись "
                "на непересекающихся группах "
                "экспериментальных схем PostgreSQL."
            )

            ui.separator()

            ui.label(
                "Ограничения исследования"
            ).classes("font-bold")

            ui.label(
                "Полученные показатели характеризуют "
                "качество классификации на сформированной "
                "экспериментальной выборке и не "
                "гарантируют аналогичную точность "
                "на произвольных промышленных базах данных."
            ).classes("text-slate-500")
    render_validation_section()