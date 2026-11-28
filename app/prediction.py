from pathlib import Path

import joblib
import pandas as pd
import numpy as np

from dependencies import (
    build_graph,
    find_affected_objects
)

from features import extract_features


BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"

MODEL_FILES = {
    "LR": "lr_model.joblib",
    "KNN": "knn_model.joblib",
    "DT": "dt_model.joblib",
    "RF": "rf_model.joblib"
}

RISK_NAMES = {
    "LOW": "Низкий",
    "MEDIUM": "Средний",
    "HIGH": "Высокий"
}


def load_model(model_name="RF"):
    """Загрузка обученной модели."""

    if model_name not in MODEL_FILES:
        raise ValueError(
            f"Неизвестная модель: {model_name}"
        )

    model_path = (
        MODELS_DIR / MODEL_FILES[model_name]
    )

    if not model_path.exists():
        raise FileNotFoundError(
            f"Модель не найдена: {model_path}"
        )

    return joblib.load(model_path)


def predict_risk(
    graph,
    target,
    operation,
    drop_mode="NONE",
    model_name="RF"
):
    """Прогнозирование уровня риска."""

    features = extract_features(
        graph,
        target,
        operation,
        drop_mode
    )

    model = load_model(model_name)

    dataframe = pd.DataFrame([features])

    dataframe = dataframe.reindex(
    columns=model.feature_names_in_
)

# Приведение числовых признаков к float64
    numerical_columns = [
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

    for column in numerical_columns:
        dataframe[column] = pd.to_numeric(
        dataframe[column],
        errors="raise"
    ).astype(np.float64)

    prediction = model.predict(dataframe)[0]

    probabilities = model.predict_proba(
        dataframe
    )[0]

    class_probabilities = {
        str(label): float(probability)
        for label, probability in zip(
            model.classes_,
            probabilities
        )
    }

    affected = find_affected_objects(
        graph,
        target
    )

    return {
        "model": model_name,
        "object_name": graph.nodes[target]["name"],
        "schema": graph.nodes[target]["schema"],
        "operation": operation,
        "drop_mode": drop_mode,

        "risk_level": prediction,
        "risk_name": RISK_NAMES[prediction],

        "confidence": class_probabilities[
            prediction
        ],

        "probabilities": class_probabilities,

        "features": features,
        "affected_objects": affected
    }


if __name__ == "__main__":

    graph = build_graph("public")

    target = next(
        (
            node
            for node, data in graph.nodes(data=True)
            if data["name"] == "orders"
            and data["object_type"] == "table"
        ),
        None
    )

    if target is None:

        print("Объект не найден")

    else:

        result = predict_risk(
            graph,
            target,
            operation="DROP_TABLE",
            drop_mode="CASCADE",
            model_name="RF"
        )

        print("\n=== ПРОГНОЗ УРОВНЯ РИСКА ===")

        print(f'Модель: {result["model"]}')
        print(f'Объект: {result["object_name"]}')
        print(f'Схема: {result["schema"]}')
        print(f'Операция: {result["operation"]}')
        print(f'Режим: {result["drop_mode"]}')
        print(f'Уровень риска: {result["risk_level"]}')
        print(f'Оценка риска: {result["risk_name"]}')

        print(
            f'Оценка уверенности модели: '
            f'{result["confidence"]:.2%}'
        )

        print("\n=== ОЦЕНКИ КЛАССОВ ===")

        for label, probability in (
            result["probabilities"].items()
        ):
            print(f"{label}: {probability:.2%}")

        print("\n=== ЗАТРАГИВАЕМЫЕ ОБЪЕКТЫ ===")

        affected = result["affected_objects"]

        print(f'Прямые: {len(affected["direct"])}')
        print(f'Косвенные: {len(affected["indirect"])}')
        print(f'Всего: {affected["total"]}')

        print("\n=== ОБЪЕКТЫ ДЛЯ ПРОВЕРКИ ===")

        for item in (
            affected["direct"] + affected["indirect"]
        ):

            print(
                f'{item["name"]} | '
                f'{item["object_type"]} | '
                f'уровень: {item["level"]}'
            )