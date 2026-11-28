from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"

MODELS = ["LR", "KNN", "DT", "RF"]

CLASSES = ["LOW", "MEDIUM", "HIGH"]

RISK_ORDER = {
    "LOW": 0,
    "MEDIUM": 1,
    "HIGH": 2
}


def analyze_validation():

    initial = pd.read_csv(
        OUTPUT_DIR / "model_comparison.csv"
    )

    validation = pd.read_csv(
        OUTPUT_DIR / "validation_comparison.csv"
    )

    results = pd.read_csv(
        OUTPUT_DIR / "validation_results.csv"
    )

    valid = results[
        results["risk_level"].isin(CLASSES)
    ].copy()

    excluded = results[
        ~results["risk_level"].isin(CLASSES)
    ].copy()

    # Общая статистика

    print("\n=== ОБЩАЯ СТАТИСТИКА ===")

    print(f"Всего экспериментов: {len(results)}")
    print(f"Оценено экспериментов: {len(valid)}")
    print(f"Исключено экспериментов: {len(excluded)}")

    print("\nРаспределение классов риска:")

    print(
        valid["risk_level"].value_counts()
    )

    if valid.empty:
        raise RuntimeError(
            "Нет экспериментов с оценкой риска"
        )

    # Сравнение результатов двух исследований

    comparison = initial[
        [
            "model",
            "accuracy",
            "f1_macro",
            "recall_high"
        ]
    ].merge(
        validation[
            [
                "model",
                "accuracy",
                "f1_macro",
                "recall_high"
            ]
        ],
        on="model",
        suffixes=("_initial", "_validation"),
        validate="one_to_one"
    )

    for metric in [
        "accuracy",
        "f1_macro",
        "recall_high"
    ]:

        comparison[f"{metric}_change_pp"] = (
            comparison[f"{metric}_validation"]
            - comparison[f"{metric}_initial"]
        ) * 100

    print("\n=== СРАВНЕНИЕ ACCURACY ===")

    print(
        comparison[
            [
                "model",
                "accuracy_initial",
                "accuracy_validation",
                "accuracy_change_pp"
            ]
        ].round(4).to_string(index=False)
    )

    print("\n=== СРАВНЕНИЕ MACRO F1 ===")

    print(
        comparison[
            [
                "model",
                "f1_macro_initial",
                "f1_macro_validation",
                "f1_macro_change_pp"
            ]
        ].round(4).to_string(index=False)
    )

    print("\n=== СРАВНЕНИЕ RECALL HIGH ===")

    print(
        comparison[
            [
                "model",
                "recall_high_initial",
                "recall_high_validation",
                "recall_high_change_pp"
            ]
        ].round(4).to_string(index=False)
    )

    comparison.to_csv(
        OUTPUT_DIR / "final_model_comparison.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # Анализ ошибок

    error_summary = []
    all_errors = []

    for model in MODELS:

        prediction_column = f"prediction_{model}"

        errors = valid[
            valid["risk_level"]
            != valid[prediction_column]
        ].copy()

        actual_order = valid[
            "risk_level"
        ].map(RISK_ORDER)

        predicted_order = valid[
            prediction_column
        ].map(RISK_ORDER)

        underestimated = (
            predicted_order < actual_order
        ).sum()

        overestimated = (
            predicted_order > actual_order
        ).sum()

        missed_high = valid[
            (valid["risk_level"] == "HIGH")
            & (valid[prediction_column] != "HIGH")
        ]

        critical_errors = valid[
            (valid["risk_level"] == "HIGH")
            & (valid[prediction_column] == "LOW")
        ]

        error_summary.append({
            "model": model,
            "total_errors": len(errors),
            "underestimated": int(underestimated),
            "overestimated": int(overestimated),
            "missed_high": len(missed_high),
            "high_to_low": len(critical_errors)
        })

        errors["model"] = model

        errors["predicted_risk"] = errors[
            prediction_column
        ]

        all_errors.append(errors)

    error_summary_df = pd.DataFrame(
        error_summary
    )

    print("\n=== АНАЛИЗ ОШИБОК ===")

    print(
        error_summary_df.to_string(
            index=False
        )
    )

    error_summary_df.to_csv(
        OUTPUT_DIR / "validation_error_summary.csv",
        index=False,
        encoding="utf-8-sig"
    )

    all_errors_df = pd.concat(
        all_errors,
        ignore_index=True
    )

    all_errors_df.to_csv(
        OUTPUT_DIR / "validation_errors.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # Подробный анализ основной модели RF

    rf_errors = valid[
        valid["risk_level"]
        != valid["prediction_RF"]
    ]

    print("\n=== ОШИБКИ RANDOM FOREST ===")

    if rf_errors.empty:

        print("Ошибки не обнаружены.")

    else:

        print(
            rf_errors[
                [
                    "operation",
                    "target",
                    "drop_mode",
                    "risk_level",
                    "prediction_RF"
                ]
            ].to_string(index=False)
        )

    # Анализ исключённых экспериментов

    print("\n=== ИСКЛЮЧЁННЫЕ ЭКСПЕРИМЕНТЫ ===")

    if excluded.empty:

        print("Исключённых экспериментов нет.")

    else:

        columns = [
            "operation",
            "target",
            "drop_mode",
            "operation_status",
            "sqlstate",
            "error_code",
            "error_message"
        ]

        available_columns = [
            column for column in columns
            if column in excluded.columns
        ]

        print(
            excluded[
                available_columns
            ].to_string(index=False)
        )

    excluded.to_csv(
        OUTPUT_DIR / "validation_excluded.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # Лучшая модель независимого тестирования

    best = validation.sort_values(
        by=["f1_macro", "recall_high"],
        ascending=False
    ).iloc[0]

    print("\n=== ИТОГИ ===")

    print(
        f'Лидер независимого тестирования: '
        f'{best["model"]}'
    )

    print(
        f'Macro F1: {best["f1_macro"]:.4f}'
    )

    print(
        f'Recall HIGH: {best["recall_high"]:.4f}'
    )

    print("\nИтоговые таблицы сохранены.")


if __name__ == "__main__":

    analyze_validation()