from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd

from psycopg2 import sql

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)


BASE_DIR = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(BASE_DIR / "app"))

import run_experiments as runner

from database import get_connection


SCHEMA = "nir_validation_university"

DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
OUTPUT_DIR = BASE_DIR / "output"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


CLASSES = [
    "LOW",
    "MEDIUM",
    "HIGH"
]


MODEL_FILES = {
    "LR": "lr_model.joblib",
    "KNN": "knn_model.joblib",
    "DT": "dt_model.joblib",
    "RF": "rf_model.joblib"
}


NUMERIC_FEATURES = [
    "direct_count",
    "indirect_count",
    "total_dependencies",
    "dependency_depth",
    "dependent_views",
    "dependent_indexes",
    "dependent_constraints",
    "dependent_columns",
    "has_data",
    "target_row_count"
]


def validate_database():
    """Проверка базы и независимой схемы."""

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                "SELECT current_database()"
            )

            database_name = cursor.fetchone()[0]

            if database_name != "nir_test_db":

                raise ValueError(
                    "Подключена неправильная база: "
                    f"{database_name}"
                )

            cursor.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.schemata
                    WHERE schema_name = %s
                )
                """,
                (SCHEMA,)
            )

            schema_exists = cursor.fetchone()[0]

            if not schema_exists:

                raise ValueError(
                    f"Схема {SCHEMA} не найдена"
                )

            cursor.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = %s
                """,
                (SCHEMA,)
            )

            objects = {
                row[0]
                for row in cursor.fetchall()
            }

            required_objects = {
                "students",
                "courses",
                "enrollments",
                "student_results",
                "student_summary"
            }

            missing_objects = (
                required_objects - objects
            )

            if missing_objects:

                raise ValueError(
                    "Отсутствуют объекты: "
                    f"{missing_objects}"
                )

    finally:

        connection.close()

    dataset = pd.read_csv(
        DATA_DIR / "dataset.csv"
    )

    if SCHEMA in dataset["schema_id"].values:

        raise ValueError(
            "Университетская схема присутствует "
            "в обучающей выборке"
        )

    print("База данных проверена.")
    print("Университетская схема найдена.")
    print("Схема отсутствует в обучающей выборке.")


def generate_validation_experiments():
    """Формирование независимых DDL-операций."""

    experiments = []

    def add_experiment(
        target,
        object_type,
        operation,
        drop_mode,
        query
    ):

        experiments.append({
            "target": target,
            "object_type": object_type,
            "operation": operation,
            "drop_mode": drop_mode,
            "query": query
        })

    # 1. Операции над таблицами

    tables = [
        "students",
        "courses",
        "enrollments"
    ]

    for table in tables:

        add_experiment(
            table,
            "table",
            "ADD_COLUMN",
            "NONE",
            sql.SQL(
                "ALTER TABLE {}.{} "
                "ADD COLUMN validation_note TEXT"
            ).format(
                sql.Identifier(SCHEMA),
                sql.Identifier(table)
            )
        )

        for mode in ["RESTRICT", "CASCADE"]:

            add_experiment(
                table,
                "table",
                "DROP_TABLE",
                mode,
                sql.SQL(
                    "DROP TABLE {}.{} {}"
                ).format(
                    sql.Identifier(SCHEMA),
                    sql.Identifier(table),
                    sql.SQL(mode)
                )
            )

    # 2. Операции над столбцами

    columns = [
        ("students", "email"),
        ("students", "full_name"),
        ("courses", "hours"),
        ("courses", "course_name"),
        ("enrollments", "grade"),
        ("enrollments", "student_id"),
        ("enrollments", "course_id")
    ]

    for table, column in columns:

        target = f"{table}.{column}"

        for mode in ["RESTRICT", "CASCADE"]:

            add_experiment(
                target,
                "column",
                "DROP_COLUMN",
                mode,
                sql.SQL(
                    "ALTER TABLE {}.{} "
                    "DROP COLUMN {} {}"
                ).format(
                    sql.Identifier(SCHEMA),
                    sql.Identifier(table),
                    sql.Identifier(column),
                    sql.SQL(mode)
                )
            )

        add_experiment(
            target,
            "column",
            "RENAME_COLUMN",
            "NONE",
            sql.SQL(
                "ALTER TABLE {}.{} "
                "RENAME COLUMN {} TO {}"
            ).format(
                sql.Identifier(SCHEMA),
                sql.Identifier(table),
                sql.Identifier(column),
                sql.Identifier(
                    f"{column}_renamed"
                )
            )
        )

    # 3. Изменение типов данных

    type_columns = [
        ("courses", "hours"),
        ("enrollments", "grade")
    ]

    for table, column in type_columns:

        add_experiment(
            f"{table}.{column}",
            "column",
            "ALTER_COLUMN_TYPE",
            "NONE",
            sql.SQL(
                "ALTER TABLE {}.{} "
                "ALTER COLUMN {} TYPE BIGINT"
            ).format(
                sql.Identifier(SCHEMA),
                sql.Identifier(table),
                sql.Identifier(column)
            )
        )

    # 4. Операции над представлениями

    views = [
        "student_results",
        "student_summary"
    ]

    for view in views:

        for mode in ["RESTRICT", "CASCADE"]:

            add_experiment(
                view,
                "view",
                "DROP_VIEW",
                mode,
                sql.SQL(
                    "DROP VIEW {}.{} {}"
                ).format(
                    sql.Identifier(SCHEMA),
                    sql.Identifier(view),
                    sql.SQL(mode)
                )
            )

    # 5. Удаление индексов

    indexes = [
        "idx_enrollments_student",
        "idx_enrollments_course"
    ]

    for index in indexes:

        add_experiment(
            index,
            "index",
            "DROP_INDEX",
            "RESTRICT",
            sql.SQL(
                "DROP INDEX {}.{} RESTRICT"
            ).format(
                sql.Identifier(SCHEMA),
                sql.Identifier(index)
            )
        )

    # 6. Удаление ограничений

    constraints = [
        ("courses", "chk_course_hours"),
        ("enrollments", "chk_grade"),
        ("enrollments", "fk_enrollment_student"),
        ("enrollments", "fk_enrollment_course")
    ]

    # Получаем фактические имена объектов
    # ограничений из графа зависимостей.

    graph = runner.build_graph(SCHEMA)

    for table, constraint in constraints:

        candidates = [
            attributes["name"]
            for _, attributes in graph.nodes(data=True)
            if attributes.get("object_type")
            == "constraint"
            and attributes.get("name") in (
                constraint,
                f"{table}.{constraint}"
            )
        ]

        if len(candidates) != 1:

            raise ValueError(
                "Не найдено уникальное ограничение: "
                f"{table}.{constraint}"
            )

        add_experiment(
            candidates[0],
            "constraint",
            "DROP_CONSTRAINT",
            "RESTRICT",
            sql.SQL(
                "ALTER TABLE {}.{} "
                "DROP CONSTRAINT {} RESTRICT"
            ).format(
                sql.Identifier(SCHEMA),
                sql.Identifier(table),
                sql.Identifier(constraint)
            )
        )

    return experiments


def load_models():
    """Загрузка ранее обученных моделей."""

    models = {}

    for model_name, filename in MODEL_FILES.items():

        model_path = MODELS_DIR / filename

        if not model_path.exists():

            raise FileNotFoundError(
                f"Модель не найдена: {model_path}"
            )

        models[model_name] = joblib.load(
            model_path
        )

        print(
            f"Модель {model_name} загружена."
        )

    return models


def predict_experiment(result, models):
    """Получение прогнозов всех моделей."""

    for model_name, model in models.items():

        dataframe = pd.DataFrame(
            [result]
        )

        dataframe = dataframe.reindex(
            columns=model.feature_names_in_
        )

        for column in NUMERIC_FEATURES:

            dataframe[column] = pd.to_numeric(
                dataframe[column],
                errors="raise"
            ).astype(np.float64)

        prediction = model.predict(
            dataframe
        )[0]

        probabilities = model.predict_proba(
            dataframe
        )[0]

        result[
            f"prediction_{model_name}"
        ] = prediction

        result[
            f"confidence_{model_name}"
        ] = float(
            np.max(probabilities)
        )

        for risk_class, probability in zip(
            model.classes_,
            probabilities
        ):

            result[
                f"probability_{model_name}_{risk_class}"
            ] = float(probability)

    return result


def evaluate_models(results):
    """Расчёт метрик независимого тестирования."""

    valid = results[
        results["risk_level"].isin(CLASSES)
    ].copy()

    if valid.empty:

        raise RuntimeError(
            "Нет экспериментов "
            "с фактической оценкой риска"
        )

    y_true = valid["risk_level"]

    comparison = []

    for model_name in MODEL_FILES:

        y_pred = valid[
            f"prediction_{model_name}"
        ]

        accuracy = accuracy_score(
            y_true,
            y_pred
        )

        precision_macro = precision_score(
            y_true,
            y_pred,
            labels=CLASSES,
            average="macro",
            zero_division=0
        )

        recall_macro = recall_score(
            y_true,
            y_pred,
            labels=CLASSES,
            average="macro",
            zero_division=0
        )

        f1_macro = f1_score(
            y_true,
            y_pred,
            labels=CLASSES,
            average="macro",
            zero_division=0
        )

        recall_high = recall_score(
            y_true,
            y_pred,
            labels=["HIGH"],
            average="macro",
            zero_division=0
        )

        comparison.append({
            "model": model_name,
            "accuracy": accuracy,
            "precision_macro": precision_macro,
            "recall_macro": recall_macro,
            "f1_macro": f1_macro,
            "recall_high": recall_high
        })

        matrix = confusion_matrix(
            y_true,
            y_pred,
            labels=CLASSES
        )

        matrix_df = pd.DataFrame(
            matrix,
            index=CLASSES,
            columns=CLASSES
        )

        matrix_df.to_csv(
            OUTPUT_DIR
            / f"validation_confusion_"
              f"{model_name.lower()}.csv",
            encoding="utf-8-sig"
        )

        print(
            f"\nМатрица ошибок {model_name}:"
        )

        print(matrix_df)

    comparison_df = pd.DataFrame(
        comparison
    )

    comparison_df.to_csv(
        OUTPUT_DIR / "validation_comparison.csv",
        index=False,
        encoding="utf-8-sig"
    )

    return comparison_df


def validate_models():
    """Основной процесс независимого тестирования."""

    print(
        "\n=== НЕЗАВИСИМОЕ ТЕСТИРОВАНИЕ ==="
    )

    validate_database()

    runner.SCHEMA = SCHEMA

    models = load_models()

    experiments = (
        generate_validation_experiments()
    )

    print(
        f"\nКоличество экспериментов: "
        f"{len(experiments)}"
    )

    results = []

    for number, experiment in enumerate(
        experiments,
        start=1
    ):

        print(
            f"\n[{number}/{len(experiments)}] "
            f'{experiment["operation"]} | '
            f'{experiment["target"]} | '
            f'{experiment["drop_mode"]}'
        )

        result = runner.run_experiment(
            f"VAL_{number:03d}",
            experiment
        )

        result = predict_experiment(
            result,
            models
        )

        results.append(result)

        print(
            "Статус операции:",
            result["operation_status"]
        )

        print(
            "Фактический риск:",
            result["risk_level"]
        )

        print(
            "Прогноз RF:",
            result["prediction_RF"]
        )

    results_df = pd.DataFrame(
        results
    )

    results_df.to_csv(
        OUTPUT_DIR / "validation_results.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\n=== СТАТУСЫ ОПЕРАЦИЙ ===")

    print(
        results_df[
            "operation_status"
        ].value_counts()
    )

    print("\n=== РАСПРЕДЕЛЕНИЕ КЛАССОВ ===")

    print(
        results_df[
            "risk_level"
        ].value_counts(
            dropna=False
        )
    )

    valid_count = results_df[
        "risk_level"
    ].isin(CLASSES).sum()

    print(
        f"\nВсего экспериментов: "
        f"{len(results_df)}"
    )

    print(
        f"Оценено экспериментов: "
        f"{valid_count}"
    )

    print(
        f"Исключено экспериментов: "
        f"{len(results_df) - valid_count}"
    )

    comparison = evaluate_models(
        results_df
    )

    print("\n=== СРАВНЕНИЕ МОДЕЛЕЙ ===")

    print(
        comparison.round(4).to_string(
            index=False
        )
    )

    print(
        "\nНезависимое тестирование завершено."
    )

    print(
        f"Результаты сохранены в: {OUTPUT_DIR}"
    )


if __name__ == "__main__":

    validate_models()