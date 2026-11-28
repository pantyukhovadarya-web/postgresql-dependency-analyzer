from pathlib import Path

import joblib
import pandas as pd

from sklearn.base import clone

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline

from sklearn.preprocessing import (
    OneHotEncoder,
    StandardScaler
)

from sklearn.impute import SimpleImputer

from sklearn.model_selection import (
    GroupShuffleSplit,
    StratifiedGroupKFold,
    cross_validate
)

from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix,
    make_scorer
)


BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"
OUTPUT_DIR = BASE_DIR / "output"

MODELS_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

RANDOM_STATE = 42

CLASSES = ["LOW", "MEDIUM", "HIGH"]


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


def create_preprocessor():
    """Предобработка входных признаков."""

    numerical_pipeline = Pipeline([
        (
            "imputer",
            SimpleImputer(
                strategy="constant",
                fill_value=-1
            )
        ),
        (
            "scaler",
            StandardScaler()
        )
    ])

    categorical_pipeline = Pipeline([
        (
            "encoder",
            OneHotEncoder(
                handle_unknown="ignore"
            )
        )
    ])

    return ColumnTransformer([
        (
            "numerical",
            numerical_pipeline,
            NUMERICAL_FEATURES
        ),
        (
            "categorical",
            categorical_pipeline,
            CATEGORICAL_FEATURES
        )
    ])


def get_models():
    """Создание сравниваемых моделей."""

    return {
        "LR": LogisticRegression(
            max_iter=2000,
            class_weight="balanced",
            random_state=RANDOM_STATE
        ),

        "KNN": KNeighborsClassifier(
            n_neighbors=5,
            weights="distance"
        ),

        "DT": DecisionTreeClassifier(
            max_depth=8,
            class_weight="balanced",
            random_state=RANDOM_STATE
        ),

        "RF": RandomForestClassifier(
            n_estimators=200,
            max_depth=12,
            class_weight="balanced",
            random_state=RANDOM_STATE,
            n_jobs=-1
        )
    }


def evaluate_model(y_true, y_pred):
    """Расчёт метрик качества классификации."""

    return {
        "accuracy": accuracy_score(
            y_true, y_pred
        ),

        "precision_macro": precision_score(
            y_true,
            y_pred,
            labels=CLASSES,
            average="macro",
            zero_division=0
        ),

        "recall_macro": recall_score(
            y_true,
            y_pred,
            labels=CLASSES,
            average="macro",
            zero_division=0
        ),

        "f1_macro": f1_score(
            y_true,
            y_pred,
            labels=CLASSES,
            average="macro",
            zero_division=0
        ),

        "recall_high": recall_score(
            y_true,
            y_pred,
            labels=["HIGH"],
            average="macro",
            zero_division=0
        )
    }


def train_models():
    """Обучение и сравнение моделей."""

    dataframe = pd.read_csv(
        DATA_DIR / "dataset.csv"
    )

    X = dataframe[FEATURE_COLUMNS]
    y = dataframe["risk_level"]
    groups = dataframe["schema_id"]

    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=0.2,
        random_state=RANDOM_STATE
    )

    train_index, test_index = next(
        splitter.split(X, y, groups)
    )

    X_train = X.iloc[train_index]
    X_test = X.iloc[test_index]

    y_train = y.iloc[train_index]
    y_test = y.iloc[test_index]

    groups_train = groups.iloc[train_index]
    groups_test = groups.iloc[test_index]

    # Проверка отсутствия пересечения схем
    assert set(groups_train).isdisjoint(
        set(groups_test)
    )

    if (
        set(y_train) != set(CLASSES)
        or set(y_test) != set(CLASSES)
    ):
        raise ValueError(
            "Не все классы представлены в выборках"
        )

    print("\n=== РАЗДЕЛЕНИЕ ВЫБОРКИ ===")

    print(f"Всего наблюдений: {len(X)}")
    print(f"Обучающая выборка: {len(X_train)}")
    print(f"Тестовая выборка: {len(X_test)}")

    print(
        f"Обучающих схем: "
        f"{groups_train.nunique()}"
    )

    print(
        f"Тестовых схем: "
        f"{groups_test.nunique()}"
    )

    print("\nКлассы обучающей выборки:")
    print(y_train.value_counts().to_string())

    print("\nКлассы тестовой выборки:")
    print(y_test.value_counts().to_string())

    cv = StratifiedGroupKFold(
        n_splits=5,
        shuffle=True,
        random_state=RANDOM_STATE
    )

    scoring = {
        "f1_macro": make_scorer(
            f1_score,
            labels=CLASSES,
            average="macro",
            zero_division=0
        ),
        "recall_high": make_scorer(
            recall_score,
            labels=["HIGH"],
            average="macro",
            zero_division=0
        )
    }

    models = get_models()

    results = []
    trained_models = {}
    matrices = {}

    predictions = dataframe.iloc[test_index][[
        "experiment_id",
        "schema_id",
        "target",
        "risk_level"
    ]].copy()

    for name, model in models.items():

        print(f"\n=== МОДЕЛЬ {name} ===")

        pipeline = Pipeline([
            (
                "preprocessor",
                create_preprocessor()
            ),
            (
                "classifier",
                clone(model)
            )
        ])

        # Кросс-валидация только на обучающих схемах
        cv_results = cross_validate(
            pipeline,
            X_train,
            y_train,
            groups=groups_train,
            cv=cv,
            scoring=scoring,
            error_score="raise"
        )

        cv_f1 = cv_results["test_f1_macro"].mean()

        cv_std = cv_results["test_f1_macro"].std()

        cv_recall_high = (
            cv_results["test_recall_high"].mean()
        )

        print(f"CV Macro F1: {cv_f1:.4f}")
        print(f"CV F1 Std: {cv_std:.4f}")
        print(f"CV Recall HIGH: {cv_recall_high:.4f}")

        pipeline.fit(X_train, y_train)

        y_pred = pipeline.predict(X_test)

        predictions[f"prediction_{name}"] = y_pred

        metrics = evaluate_model(
            y_test, y_pred
        )

        results.append({
            "model": name,
            "cv_f1_macro": cv_f1,
            "cv_f1_std": cv_std,
            "cv_recall_high": cv_recall_high,
            **metrics
        })

        for metric, value in metrics.items():

            print(f"{metric}: {value:.4f}")

        print("\nОтчёт классификации:")

        print(classification_report(
            y_test,
            y_pred,
            labels=CLASSES,
            zero_division=0
        ))

        matrix = confusion_matrix(
            y_test,
            y_pred,
            labels=CLASSES
        )

        matrices[name] = matrix

        print("Матрица ошибок:")
        print(matrix)

        joblib.dump(
            pipeline,
            MODELS_DIR / f"{name.lower()}_model.joblib"
        )

        trained_models[name] = pipeline

    results_df = pd.DataFrame(results)

    # Выбор модели по кросс-валидации,
    # а не по результатам тестовой выборки
    results_df = results_df.sort_values(
        by=["cv_f1_macro", "cv_recall_high"],
        ascending=False
    )

    best_name = results_df.iloc[0]["model"]

    joblib.dump(
        trained_models[best_name],
        MODELS_DIR / "best_model.joblib"
    )

    results_df.to_csv(
        OUTPUT_DIR / "model_comparison.csv",
        index=False,
        encoding="utf-8-sig"
    )

    predictions.to_csv(
        OUTPUT_DIR / "test_predictions.csv",
        index=False,
        encoding="utf-8-sig"
    )

    for name, matrix in matrices.items():

        matrix_df = pd.DataFrame(
            matrix,
            index=CLASSES,
            columns=CLASSES
        )

        matrix_df.to_csv(
            OUTPUT_DIR / f"confusion_{name.lower()}.csv",
            encoding="utf-8-sig"
        )

    print("\n=== СРАВНЕНИЕ МОДЕЛЕЙ ===")

    print(
        results_df.round(4).to_string(index=False)
    )

    print("\n=== ЛУЧШАЯ МОДЕЛЬ ===")
    print(best_name)

    print(
        "\nМодель сохранена:",
        MODELS_DIR / "best_model.joblib"
    )


if __name__ == "__main__":

    train_models()