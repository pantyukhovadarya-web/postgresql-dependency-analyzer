from pathlib import Path

import pandas as pd

from nicegui import ui


BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"

MODELS = ["LR", "KNN", "DT", "RF"]
CLASSES = ["LOW", "MEDIUM", "HIGH"]

MODEL_NAMES = {
    "LR": "Logistic Regression",
    "KNN": "K-Nearest Neighbors",
    "DT": "Decision Tree",
    "RF": "Random Forest"
}

METRICS = {
    "accuracy": "Accuracy",
    "f1_macro": "Macro F1",
    "recall_high": "Recall HIGH"
}


def read_csv(filename):

    return pd.read_csv(
        OUTPUT_DIR / filename
    )


def show_stat(title, value, description):

    with ui.card().classes(
        "flex-1 min-w-[160px] shadow-sm"
    ):

        ui.label(title).classes(
            "text-gray-500 text-sm"
        )

        ui.label(str(value)).classes(
            "text-3xl font-bold text-blue-700"
        )

        ui.label(description).classes(
            "text-xs text-gray-500"
        )


def show_table(dataframe):

    dataframe = dataframe.copy()

    dataframe = dataframe.fillna("—")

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

    ui.table(
        columns=columns,
        rows=dataframe.to_dict("records"),
        pagination=10
    ).classes("w-full")


def calculate_metrics(matrix):
    """Расчёт метрик по матрице ошибок."""

    values = matrix.to_numpy(dtype=float)

    total = values.sum()

    if total == 0:
        raise ValueError(
            "Матрица ошибок пуста"
        )

    precision = []
    recall = []
    f1 = []

    for index in range(len(CLASSES)):

        tp = values[index, index]

        predicted = values[:, index].sum()

        actual = values[index, :].sum()

        p = tp / predicted if predicted else 0

        r = tp / actual if actual else 0

        score = (
            2 * p * r / (p + r)
            if p + r else 0
        )

        precision.append(p)
        recall.append(r)
        f1.append(score)

    return {
        "accuracy": values.trace() / total,
        "precision_macro": sum(precision) / 3,
        "recall_macro": sum(recall) / 3,
        "f1_macro": sum(f1) / 3,
        "recall_high": recall[2]
    }


def read_metrics(prefix=""):
    """Получение проверенных метрик моделей."""

    rows = []

    for model in MODELS:

        matrix = pd.read_csv(
            OUTPUT_DIR /
            f"{prefix}confusion_{model.lower()}.csv",
            index_col=0
        )

        matrix = matrix.loc[
            CLASSES,
            CLASSES
        ]

        metrics = calculate_metrics(matrix)

        rows.append({
            "model": model,
            **metrics
        })

    return pd.DataFrame(rows)


def render_validation_section():
    """Раздел независимого тестирования."""

    ui.separator().classes("my-6")

    ui.label(
        "Независимое тестирование моделей"
    ).classes(
        "text-2xl font-bold"
    )

    ui.label(
        "Оценка качества моделей на структуре "
        "базы данных, не использованной "
        "при обучении."
    ).classes("text-gray-600")

    try:

        results = read_csv(
            "validation_results.csv"
        )

        errors = read_csv(
            "validation_error_summary.csv"
        )

        excluded = read_csv(
            "validation_excluded.csv"
        )

        initial = read_metrics()

        validation = read_metrics(
            "validation_"
        )

    except Exception as error:

        ui.label(
            "Результаты независимого "
            "тестирования недоступны."
        ).classes("text-orange-700")

        ui.label(
            str(error)
        ).classes("text-sm text-gray-500")

        return

    valid = results[
        results["risk_level"].isin(CLASSES)
    ]

    total = len(results)

    valid_count = len(valid)

    excluded_count = total - valid_count

    rf = validation[
        validation["model"] == "RF"
    ].iloc[0]

    # 1. Основные показатели

    with ui.row().classes(
        "w-full gap-4 flex-wrap"
    ):

        show_stat(
            "Эксперименты",
            total,
            "Всего выполненных операций"
        )

        show_stat(
            "Оценено",
            valid_count,
            "Эксперименты с классом риска"
        )

        show_stat(
            "Исключено",
            excluded_count,
            "Нет фактического класса риска"
        )

        show_stat(
            "Accuracy RF",
            f'{rf["accuracy"] * 100:.2f}%',
            "Независимое тестирование"
        )

    # 2. Статусы операций и классы риска

    with ui.row().classes(
        "w-full gap-4 flex-wrap"
    ):

        with ui.card().classes(
            "flex-1 min-w-[300px]"
        ):

            ui.label(
                "Статусы выполнения операций"
            ).classes("text-lg font-bold")

            statuses = results[
                "operation_status"
            ].value_counts()

            status_colors = {
                "SUCCESS": "#22c55e",
                "BLOCKED": "#eab308",
                "ERROR": "#ef4444"
            }

            ui.echart({
                "tooltip": {
                    "trigger": "item"
                },
                "legend": {
                    "bottom": 0
                },
                "series": [{
                    "type": "pie",
                    "radius": ["40%", "68%"],
                    "data": [
                        {
                            "name": str(name),
                            "value": int(value),
                            "itemStyle": {
                                "color": status_colors.get(
                                    name,
                                    "#94a3b8"
                                )
                            }
                        }
                        for name, value
                        in statuses.items()
                    ]
                }]
            }).classes("w-full h-64")

        with ui.card().classes(
            "flex-1 min-w-[300px]"
        ):

            ui.label(
                "Распределение уровней риска"
            ).classes("text-lg font-bold")

            risk_counts = valid[
                "risk_level"
            ].value_counts()

            risk_colors = {
                "LOW": "#22c55e",
                "MEDIUM": "#eab308",
                "HIGH": "#ef4444"
            }

            ui.echart({
                "tooltip": {
                    "trigger": "item"
                },
                "legend": {
                    "bottom": 0
                },
                "series": [{
                    "type": "pie",
                    "radius": ["40%", "68%"],
                    "data": [
                        {
                            "name": risk,
                            "value": int(
                                risk_counts.get(
                                    risk, 0
                                )
                            ),
                            "itemStyle": {
                                "color": risk_colors[risk]
                            }
                        }
                        for risk in CLASSES
                    ]
                }]
            }).classes("w-full h-64")

    # 3. Сравнение двух исследований

    with ui.card().classes("w-full"):

        ui.label(
            "Сравнение результатов тестирования"
        ).classes("text-lg font-bold")

        metric_select = ui.select(
            options=METRICS,
            value="accuracy",
            label="Показатель качества"
        ).classes("w-64")

        chart = ui.echart({
            "tooltip": {
                "trigger": "axis"
            },
            "legend": {
                "bottom": 0
            },
            "grid": {
                "left": "12%",
                "right": "5%",
                "bottom": "18%"
            },
            "xAxis": {
                "type": "category",
                "data": MODELS
            },
            "yAxis": {
                "type": "value",
                "min": 0,
                "max": 100,
                "axisLabel": {
                    "formatter": "{value}%"
                }
            },
            "series": []
        }).classes("w-full h-80")

        def update_chart():

            metric = metric_select.value

            initial_values = (
                initial.set_index("model")
                .loc[MODELS, metric]
            )

            validation_values = (
                validation.set_index("model")
                .loc[MODELS, metric]
            )

            chart.options["series"] = [
                {
                    "name": "Первоначальное",
                    "type": "bar",
                    "data": [
                        round(float(v) * 100, 2)
                        for v in initial_values
                    ],
                    "itemStyle": {
                        "color": "#3b82f6"
                    }
                },
                {
                    "name": "Независимое",
                    "type": "bar",
                    "data": [
                        round(float(v) * 100, 2)
                        for v in validation_values
                    ],
                    "itemStyle": {
                        "color": "#10b981"
                    }
                }
            ]

            chart.update()

        metric_select.on_value_change(
            lambda e: update_chart()
        )

        update_chart()

    # 4. Таблица показателей качества

    with ui.card().classes("w-full"):

        ui.label(
            "Метрики независимого тестирования"
        ).classes("text-lg font-bold")

        metrics_table = validation.copy()

        for column in metrics_table.columns:

            if column != "model":

                metrics_table[column] = (
                    metrics_table[column].apply(
                        lambda value:
                        f"{value * 100:.2f}%"
                    )
                )

        metrics_table = metrics_table.rename(
            columns={
                "model": "Модель",
                "accuracy": "Accuracy",
                "precision_macro": "Precision Macro",
                "recall_macro": "Recall Macro",
                "f1_macro": "Macro F1",
                "recall_high": "Recall HIGH"
            }
        )

        show_table(metrics_table)

    # 5. Матрицы ошибок

    with ui.card().classes("w-full"):

        ui.label(
            "Матрицы ошибок"
        ).classes("text-lg font-bold")

        model_select = ui.select(
            options=MODEL_NAMES,
            value="RF",
            label="Модель машинного обучения"
        ).classes("w-72")

        matrix_chart = ui.echart({
            "tooltip": {
                "position": "top"
            },
            "grid": {
                "left": "20%",
                "right": "15%",
                "top": "10%",
                "bottom": "18%"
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
                "name": "Факт",
                "nameLocation": "middle",
                "nameGap": 65
            },
            "visualMap": {
                "min": 0,
                "max": max(valid_count, 1),
                "calculable": False,
                "show": False,
                "inRange": {
                    "color": [
                        "#f1f5f9",
                        "#86efac",
                        "#16a34a"
                    ]
                }
            },
            "series": [{
                "type": "heatmap",
                "data": [],
                "label": {
                    "show": True,
                    "fontSize": 18
                }
            }]
        }).classes("w-full h-80")

        matrix_info = ui.label().classes(
            "text-gray-600"
        )

        def update_matrix():

            model = model_select.value

            matrix = pd.read_csv(
                OUTPUT_DIR /
                f"validation_confusion_"
                f"{model.lower()}.csv",
                index_col=0
            )

            matrix = matrix.loc[
                CLASSES, CLASSES
            ]

            values = []

            for row_index, actual in enumerate(
                CLASSES
            ):

                for column_index, predicted in enumerate(
                    CLASSES
                ):

                    count = int(
                        matrix.loc[
                            actual, predicted
                        ]
                    )

                    values.append([
                        column_index,
                        row_index,
                        count
                    ])

            matrix_chart.options[
                "series"
            ][0]["data"] = values

            matrix_chart.options[
                "visualMap"
            ]["max"] = max(
                int(matrix.to_numpy().max()), 1
            )

            matrix_chart.update()

            correct = int(
                matrix.to_numpy().trace()
            )

            total_predictions = int(
                matrix.to_numpy().sum()
            )

            matrix_info.set_text(
                f"Правильных прогнозов: "
                f"{correct} из {total_predictions}. "
                f"Ошибок: "
                f"{total_predictions - correct}."
            )

        model_select.on_value_change(
            lambda e: update_matrix()
        )

        update_matrix()

    # 6. Анализ ошибок

    with ui.card().classes("w-full"):

        ui.label(
            "Анализ ошибок моделей"
        ).classes("text-lg font-bold")

        error_table = errors.rename(
            columns={
                "model": "Модель",
                "total_errors": "Всего ошибок",
                "underestimated": "Занижение",
                "overestimated": "Завышение",
                "missed_high": "Пропущено HIGH",
                "high_to_low": "HIGH → LOW"
            }
        )

        show_table(error_table)

        ui.label(
            "Наиболее опасной является ошибка, "
            "при которой высокий уровень риска "
            "прогнозируется как низкий."
        ).classes("text-sm text-gray-600")

    # 7. Исключённые эксперименты

    with ui.card().classes("w-full"):

        ui.label(
            "Исключённые эксперименты"
        ).classes("text-lg font-bold")

        if excluded.empty:

            ui.label(
                "Исключённых экспериментов нет."
            )

        else:

            columns = [
                "operation",
                "target",
                "drop_mode",
                "operation_status",
                "sqlstate"
            ]

            available = [
                column for column in columns
                if column in excluded.columns
            ]

            excluded_table = excluded[
                available
            ].rename(
                columns={
                    "operation": "Операция",
                    "target": "Объект",
                    "drop_mode": "Режим",
                    "operation_status": "Статус",
                    "sqlstate": "SQLSTATE"
                }
            )

            show_table(excluded_table)

        ui.label(
            "Операции без фактической оценки "
            "риска не включаются в расчёт "
            "метрик классификации."
        ).classes("text-sm text-gray-600")

    # 8. Итог исследования

    best = validation.sort_values(
        ["f1_macro", "recall_high"],
        ascending=False
    ).iloc[0]

    with ui.card().classes("w-full"):

        ui.label(
            "Итоги независимого исследования"
        ).classes("text-xl font-bold")

        ui.label(
            f'Лидер: {MODEL_NAMES[best["model"]]}'
        ).classes(
            "text-xl font-bold text-green-700"
        )

        ui.label(
            f'Macro F1: '
            f'{best["f1_macro"] * 100:.2f}%'
        )

        ui.label(
            f'Recall HIGH: '
            f'{best["recall_high"] * 100:.2f}%'
        )

        ui.separator()

        ui.label(
            "Ограничения исследования"
        ).classes("font-bold")

        ui.label(
            "Результаты получены на ограниченном "
            "наборе экспериментальных схем "
            "и DDL-операций. Фактические классы "
            "риска определены по разработанным "
            "правилам. Высокие показатели качества "
            "не гарантируют безошибочную работу "
            "на произвольных базах данных."
        ).classes("text-gray-600")

        ui.label(
            "Метрики рассчитаны непосредственно "
            "по сохранённым матрицам ошибок."
        ).classes("text-sm text-gray-500")
