from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

INPUT_PATH = DATA_DIR / "experiment_results.csv"
OUTPUT_PATH = DATA_DIR / "dataset.csv"


CATEGORICAL_FEATURES = [
    "operation",
    "object_type",
    "drop_mode"
]


NUMERICAL_FEATURES = [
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


FEATURE_COLUMNS = (
    CATEGORICAL_FEATURES
    + NUMERICAL_FEATURES
)


TARGET_COLUMN = "risk_level"

ID_COLUMNS = [
    "experiment_id",
    "schema_id",
    "target"
]


def generate_dataset():
    """Подготовка данных для машинного обучения."""

    dataframe = pd.read_csv(INPUT_PATH)

    print("\n=== ИСХОДНЫЕ ДАННЫЕ ===")
    print(f"Количество строк: {len(dataframe)}")
    print(f"Количество столбцов: {len(dataframe.columns)}")

    # Проверка наличия необходимых полей
    required_columns = (
        ID_COLUMNS
        + FEATURE_COLUMNS
        + [TARGET_COLUMN]
    )

    missing_columns = [
        column
        for column in required_columns
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Отсутствуют столбцы: {missing_columns}"
        )

    # Исключение экспериментов без оценки риска
    dataset = dataframe[
        dataframe[TARGET_COLUMN].isin(
            ["LOW", "MEDIUM", "HIGH"]
        )
    ].copy()

    excluded = len(dataframe) - len(dataset)

    print("\n=== ОЧИСТКА ДАННЫХ ===")
    print(f"Исключено экспериментов: {excluded}")

    # Выбор необходимых столбцов
    dataset = dataset[required_columns].copy()

    # Преобразование числовых признаков
    for column in NUMERICAL_FEATURES:

        dataset[column] = pd.to_numeric(
            dataset[column],
            errors="raise"
        )

    # Проверка идентификаторов
    if dataset["experiment_id"].duplicated().any():
        raise ValueError(
            "Обнаружены повторяющиеся ID экспериментов"
        )

    # Проверка пропущенных значений
    print("\n=== ПРОПУЩЕННЫЕ ЗНАЧЕНИЯ ===")

    missing = dataset.isna().sum()

    print(
        missing[missing > 0].to_string()
    )

    # Проверка согласованности признаков
    valid_dependencies = (
        dataset["direct_count"]
        + dataset["indirect_count"]
        == dataset["total_dependencies"]
    )

    if not valid_dependencies.all():
        raise ValueError(
            "Обнаружены противоречия "
            "в количестве зависимостей"
        )

    # Сохранение подготовленной выборки
    dataset.to_csv(
        OUTPUT_PATH,
        index=False,
        encoding="utf-8-sig"
    )

    print("\n=== ГОТОВАЯ ВЫБОРКА ===")

    print(f"Количество наблюдений: {len(dataset)}")

    print(
        f'Количество схем: '
        f'{dataset["schema_id"].nunique()}'
    )

    print(
        f"Входных признаков: "
        f"{len(FEATURE_COLUMNS)}"
    )

    print(
        f"Категориальных признаков: "
        f"{len(CATEGORICAL_FEATURES)}"
    )

    print(
        f"Числовых признаков: "
        f"{len(NUMERICAL_FEATURES)}"
    )

    print("\n=== РАСПРЕДЕЛЕНИЕ КЛАССОВ ===")

    print(
        dataset[TARGET_COLUMN]
        .value_counts()
        .to_string()
    )

    print("\n=== ОПИСАТЕЛЬНАЯ СТАТИСТИКА ===")

    print(
        dataset[NUMERICAL_FEATURES]
        .describe()
        .round(2)
        .to_string()
    )

    print(f"\nВыборка сохранена: {OUTPUT_PATH}")

    return dataset


if __name__ == "__main__":

    generate_dataset()