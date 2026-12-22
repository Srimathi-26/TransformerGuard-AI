"""Schema-agnostic data preprocessing pipeline for TransformerGuard AI.

- Never assumes hardcoded dataset column names.
- Detects numeric, categorical, datetime, and ID columns dynamically.
- Detects candidate binary failure targets explicitly — NEVER fabricates labels.
- Prevents target leakage by stripping IDs, future-outcome columns, and target aliases.
- Keeps the exact fitted sklearn ColumnTransformer consistent between training and prediction.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

TARGET_CANDIDATE_KEYWORDS = (
    "fail",
    "failure",
    "failed",
    "breakdown",
    "outage",
    "fault_flag",
    "is_fault",
    "target",
    "label",
    "y",
)

ID_KEYWORDS = ("id", "code", "serial", "uuid", "index", "number")

DATE_KEYWORDS = ("date", "time", "timestamp", "month", "year_month", "dt")

LEAKAGE_KEYWORDS = (
    "risk_score",
    "risk_category",
    "failure_prob",
    "predicted",
    "prediction",
    "post_failure",
    "downtime_after",
    "repair_cost",
    "restoration_time",
)


@dataclass
class SchemaAnalysis:
    row_count: int
    column_count: int
    numeric_columns: list[str] = field(default_factory=list)
    categorical_columns: list[str] = field(default_factory=list)
    datetime_columns: list[str] = field(default_factory=list)
    id_columns: list[str] = field(default_factory=list)
    candidate_targets: list[dict[str, Any]] = field(default_factory=list)
    duplicate_count: int = 0
    missing_summary: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "row_count": self.row_count,
            "column_count": self.column_count,
            "numeric_columns": self.numeric_columns,
            "categorical_columns": self.categorical_columns,
            "datetime_columns": self.datetime_columns,
            "id_columns": self.id_columns,
            "candidate_targets": self.candidate_targets,
            "duplicate_count": self.duplicate_count,
            "missing_summary": self.missing_summary,
        }


def analyze_schema(df: pd.DataFrame) -> SchemaAnalysis:
    """Inspect real columns of a dataframe without assuming a fixed schema."""
    analysis = SchemaAnalysis(
        row_count=int(df.shape[0]),
        column_count=int(df.shape[1]),
        duplicate_count=int(df.duplicated().sum()),
    )

    for col in df.columns:
        col_str = str(col)
        col_low = col_str.lower().strip()
        series = df[col]
        analysis.missing_summary[col_str] = int(series.isna().sum())

        # Check datetime columns
        if pd.api.types.is_datetime64_any_dtype(series):
            analysis.datetime_columns.append(col_str)
            continue
        if any(k in col_low for k in DATE_KEYWORDS) and (
            pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)
        ):
            parsed = pd.to_datetime(series.dropna().head(50), errors="coerce")
            if len(parsed) > 0 and parsed.notna().mean() >= 0.7:
                analysis.datetime_columns.append(col_str)
                continue

        # Check ID-like columns
        non_null_count = max(1, int(series.notna().sum()))
        uniqueness_ratio = series.nunique(dropna=True) / non_null_count
        if (any(col_low == k or col_low.endswith(f"_{k}") or col_low.endswith(k) for k in ID_KEYWORDS) and uniqueness_ratio > 0.7):
            analysis.id_columns.append(col_str)
            continue

        # Numeric vs categorical
        if pd.api.types.is_bool_dtype(series):
            analysis.categorical_columns.append(col_str)
        elif pd.api.types.is_numeric_dtype(series):
            analysis.numeric_columns.append(col_str)
        else:
            analysis.categorical_columns.append(col_str)

        # Evaluate candidate failure target columns
        unique_non_null = series.dropna().unique()
        n_unique = len(unique_non_null)
        keyword_match = any(k in col_low for k in TARGET_CANDIDATE_KEYWORDS)
        if keyword_match and n_unique == 2:
            vals = [str(v) for v in sorted(unique_non_null, key=lambda x: str(x))]
            analysis.candidate_targets.append(
                {
                    "column": col_str,
                    "unique_values": vals,
                    "reason": "Binary column matching failure/target naming pattern.",
                    "confidence": "high",
                }
            )
        elif keyword_match and n_unique > 2 and n_unique <= 5:
            analysis.candidate_targets.append(
                {
                    "column": col_str,
                    "unique_values": [str(v) for v in unique_non_null[:5]],
                    "reason": "Low-cardinality column matching failure/target keyword (verify label encoding).",
                    "confidence": "medium",
                }
            )

    # Rank strictly binary ("high" confidence) candidates before low-cardinality ("medium") candidates
    analysis.candidate_targets.sort(
        key=lambda c: (0 if c["confidence"] == "high" else 1, c["column"].lower())
    )
    return analysis


def coerce_binary_target(series: pd.Series) -> pd.Series:
    """Safely convert a binary column into integer 0/1 labels. Raises if not binary."""
    non_null = series.dropna()
    unique_vals = non_null.unique()
    if len(unique_vals) != 2:
        raise ValueError(
            f"Target column must contain exactly 2 distinct classes for binary failure prediction; found {len(unique_vals)}."
        )

    if pd.api.types.is_bool_dtype(non_null):
        return series.astype("float").map({1.0: 1, 0.0: 0})

    if pd.api.types.is_numeric_dtype(non_null):
        sorted_vals = sorted(float(v) for v in unique_vals)
        if sorted_vals == [0.0, 1.0]:
            return series.astype("float").round()
        mapping = {sorted_vals[0]: 0, sorted_vals[1]: 1}
        return series.astype("float").map(mapping)

    # String / object labels
    lowered = {str(v).strip().lower(): v for v in unique_vals}
    positive_tokens = {"1", "yes", "true", "fail", "failed", "failure", "breakdown", "high", "fault"}
    negative_tokens = {"0", "no", "false", "ok", "normal", "healthy", "pass", "none", "no_failure"}

    pos_val = None
    neg_val = None
    for low_str, orig in lowered.items():
        if low_str in positive_tokens:
            pos_val = orig
        elif low_str in negative_tokens:
            neg_val = orig

    if pos_val is not None and neg_val is not None:
        return series.map({neg_val: 0, pos_val: 1})

    sorted_raw = sorted(unique_vals, key=lambda x: str(x))
    return series.map({sorted_raw[0]: 0, sorted_raw[1]: 1})


def select_safe_features(
    df: pd.DataFrame,
    target_column: str,
    schema: SchemaAnalysis,
) -> tuple[list[str], list[str], list[str]]:
    """Select numeric and categorical feature columns while dropping IDs, dates, target & leakage columns."""
    dropped: list[str] = []
    excluded = {target_column} | set(schema.id_columns) | set(schema.datetime_columns)

    num_features: list[str] = []
    cat_features: list[str] = []

    for col in df.columns:
        col_str = str(col)
        col_low = col_str.lower()
        if col_str in excluded:
            dropped.append(col_str)
            continue
        if any(lk in col_low for lk in LEAKAGE_KEYWORDS):
            dropped.append(col_str)
            continue
        # Drop near-constant or all-null columns
        if df[col].dropna().nunique() <= 1:
            dropped.append(col_str)
            continue
        if col_str in schema.numeric_columns:
            num_features.append(col_str)
        elif col_str in schema.categorical_columns:
            # Guard against huge free-text cardinality blowing up OHE
            if df[col].nunique(dropna=True) <= 40:
                cat_features.append(col_str)
            else:
                dropped.append(col_str)

    return num_features, cat_features, dropped


def build_preprocessor(numeric_features: list[str], categorical_features: list[str]) -> ColumnTransformer:
    """Build consistent sklearn preprocessing pipeline for both training and inference."""
    transformers = []
    if numeric_features:
        num_pipe = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        transformers.append(("num", num_pipe, numeric_features))

    if categorical_features:
        cat_pipe = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
            ]
        )
        transformers.append(("cat", cat_pipe, categorical_features))

    if not transformers:
        raise ValueError("No valid numeric or categorical features available for model training.")

    return ColumnTransformer(transformers=transformers, remainder="drop")


def clean_dataframe_for_training(df: pd.DataFrame, target_column: str) -> pd.DataFrame:
    """Drop duplicate rows and rows missing the target label."""
    if target_column not in df.columns:
        raise ValueError(f"Target column '{target_column}' not found in dataset.")
    cleaned = df.drop_duplicates().copy()
    cleaned = cleaned[cleaned[target_column].notna()].reset_index(drop=True)
    return cleaned


def extract_feature_names(preprocessor: ColumnTransformer) -> list[str]:
    try:
        names = list(preprocessor.get_feature_names_out())
        return [n.replace("num__", "").replace("cat__", "") for n in names]
    except Exception:
        return []
