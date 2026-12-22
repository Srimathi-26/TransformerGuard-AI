"""Remote Parquet Dataset Loader for TransformerGuard AI.

Preserves the exact core logic provided by the user:
- Fetches manifest JSON via `requests.get(MANIFEST, timeout=60).json()["files"]`
- Uses `fsspec.filesystem("https")`
- Uses `read(part="", columns=None)` reading Parquet files via `block_size=8 * 2**20`
  and `pq.read_table(fh, columns=columns)` concatenated with `pa.concat_tables(...)`.

IMPORTANT:
- `MANIFEST_URL` is loaded strictly from backend environment variables (`backend/.env`).
- No fake manifest URL is ever invented or hardcoded.
- Manifest URLs and tokens are never returned to the frontend.
"""
from __future__ import annotations

import logging
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fsspec
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import requests

from config import get_settings

logger = logging.getLogger(__name__)


class DatasetNotConfiguredError(RuntimeError):
    """Raised when MANIFEST_URL is not configured in backend environment."""


class RemoteDatasetError(RuntimeError):
    """Raised when remote manifest or Parquet loading fails."""


class RemoteDatasetManager:
    """Manages remote manifest connection, caching, inspection, and safe error reporting."""

    def __init__(self) -> None:
        self._files: list[dict[str, Any]] | None = None
        self._manifest_connected_at: str | None = None
        self._last_error: str | None = None
        self._last_status: str = "Not Connected"
        self._cache: dict[str, pd.DataFrame] = {}
        self._cache_timestamps: dict[str, str] = {}
        self._cache_columns: dict[str, list[str] | None] = {}
        self._http = fsspec.filesystem("https")

    def _get_manifest_url(self) -> str:
        settings = get_settings()
        settings.reload_env()
        return settings.manifest_url

    def _get_request_headers(self) -> dict[str, str]:
        settings = get_settings()
        headers = {"Accept": "application/json"}
        if settings.manifest_auth_token:
            headers["Authorization"] = f"Bearer {settings.manifest_auth_token}"
        return headers

    def connect(self, refresh: bool = False) -> dict[str, Any]:
        """Fetch and validate the remote manifest JSON without exposing its raw URL."""
        manifest_url = self._get_manifest_url()
        if not manifest_url:
            msg = "Remote dataset is not configured. Please configure MANIFEST_URL in the backend environment file."
            self._last_error = msg
            self._last_status = "Not Configured"
            raise DatasetNotConfiguredError(msg)

        if self._files is not None and not refresh:
            return self.get_status()

        try:
            response = requests.get(
                manifest_url,
                headers=self._get_request_headers(),
                timeout=60,
            )
            response.raise_for_status()
            payload = response.json()
        except requests.Timeout as exc:
            msg = "Remote manifest request timed out after 60 seconds."
            self._last_error = msg
            self._last_status = "Connection Timeout"
            raise RemoteDatasetError(msg) from exc
        except requests.RequestException as exc:
            msg = f"Failed to connect to remote manifest endpoint: {type(exc).__name__}."
            self._last_error = msg
            self._last_status = "Connection Failed"
            logger.error("Manifest fetch failed: %s", exc)
            raise RemoteDatasetError(msg) from exc
        except ValueError as exc:
            msg = "Remote manifest response is not valid JSON."
            self._last_error = msg
            self._last_status = "Invalid Manifest"
            raise RemoteDatasetError(msg) from exc

        if not isinstance(payload, dict) or "files" not in payload or not isinstance(payload["files"], list):
            msg = "Invalid manifest schema: expected a JSON object containing a 'files' list."
            self._last_error = msg
            self._last_status = "Invalid Manifest"
            raise RemoteDatasetError(msg)

        valid_files: list[dict[str, Any]] = []
        for entry in payload["files"]:
            if isinstance(entry, dict) and isinstance(entry.get("path"), str) and isinstance(entry.get("url"), str):
                valid_files.append(entry)

        if not valid_files:
            msg = "Remote manifest contains no valid file entries (each item must include 'path' and 'url')."
            self._last_error = msg
            self._last_status = "Empty Manifest"
            raise RemoteDatasetError(msg)

        self._files = valid_files
        self._manifest_connected_at = datetime.now(timezone.utc).isoformat()
        self._last_error = None
        self._last_status = "Connected"
        if refresh:
            self._cache.clear()
            self._cache_timestamps.clear()
            self._cache_columns.clear()

        logger.info("Connected to remote manifest: %d file entries.", len(valid_files))
        return self.get_status()

    def _ensure_connected(self) -> list[dict[str, Any]]:
        if self._files is None:
            self.connect(refresh=False)
        assert self._files is not None
        return self._files

    def read(self, part: str = "", columns: list[str] | None = None) -> pd.DataFrame:
        """Reads only the columns (and row groups) it needs, straight from storage."""
        files = self._ensure_connected()
        tables: list[pa.Table] = []

        matched_files = [
            f for f in files if f["path"].endswith(".parquet") and part in f["path"]
        ]
        if not matched_files:
            raise ValueError(f"No Parquet files found for partition: {part}")

        for f in matched_files:
            try:
                with self._http.open(f["url"], "rb", block_size=8 * 2**20) as fh:
                    tables.append(pq.read_table(fh, columns=columns))
            except Exception as exc:
                safe_name = Path(f["path"]).name
                logger.error("Failed reading Parquet file %s: %s", safe_name, exc)
                raise RemoteDatasetError(
                    f"Failed reading Parquet file '{safe_name}' in partition '{part}': {exc}"
                ) from exc

        if not tables:
            raise ValueError(f"No Parquet files found for partition: {part}")

        try:
            combined = pa.concat_tables(tables, promote_options="default")
        except (pa.ArrowInvalid, pa.ArrowTypeError, ValueError) as exc:
            raise RemoteDatasetError(
                f"Incompatible Parquet schemas found while concatenating partition '{part}': {exc}"
            ) from exc

        return combined.to_pandas()

    def load_partition(
        self,
        part: str,
        columns: list[str] | None = None,
        refresh: bool = False,
    ) -> pd.DataFrame:
        """Load a partition ('/train/' or '/test/') with caching and optional column selection."""
        normalized_cols = sorted(columns) if columns else None
        cache_hit = (
            part in self._cache
            and not refresh
            and self._cache_columns.get(part) == normalized_cols
        )
        if cache_hit:
            return self._cache[part]

        df = self.read(part=part, columns=columns)
        self._cache[part] = df
        self._cache_timestamps[part] = datetime.now(timezone.utc).isoformat()
        self._cache_columns[part] = normalized_cols
        return df

    def get_cached(self, part: str) -> pd.DataFrame | None:
        return self._cache.get(part)

    def get_partition_files(self, part: str) -> list[str]:
        if not self._files:
            return []
        return [
            f["path"]
            for f in self._files
            if f["path"].endswith(".parquet") and part in f["path"]
        ]

    def get_status(self) -> dict[str, Any]:
        configured = bool(self._get_manifest_url())
        train_files = self.get_partition_files("/train/")
        test_files = self.get_partition_files("/test/")
        return {
            "configured": configured,
            "connected": self._files is not None,
            "status": "Not Configured" if not configured else self._last_status,
            "message": (
                "Remote dataset is not configured. Please configure MANIFEST_URL in the backend environment file."
                if not configured
                else (
                    self._last_error
                    if self._last_error
                    else (
                        "Remote manifest connected and ready."
                        if self._files
                        else "Configured — click Connect Dataset to fetch manifest."
                    )
                )
            ),
            "last_connected_at": self._manifest_connected_at,
            "last_error": self._last_error,
            "total_parquet_files": len([f for f in (self._files or []) if f["path"].endswith(".parquet")]),
            "partitions": {
                "/train/": {
                    "file_count": len(train_files),
                    "loaded": "/train/" in self._cache,
                    "loaded_at": self._cache_timestamps.get("/train/"),
                    "row_count": int(self._cache["/train/"].shape[0]) if "/train/" in self._cache else 0,
                    "column_count": int(self._cache["/train/"].shape[1]) if "/train/" in self._cache else 0,
                },
                "/test/": {
                    "file_count": len(test_files),
                    "loaded": "/test/" in self._cache,
                    "loaded_at": self._cache_timestamps.get("/test/"),
                    "row_count": int(self._cache["/test/"].shape[0]) if "/test/" in self._cache else 0,
                    "column_count": int(self._cache["/test/"].shape[1]) if "/test/" in self._cache else 0,
                },
            },
        }


# Singleton manager used by API routes
dataset_manager = RemoteDatasetManager()


def read(part: str = "", columns: list[str] | None = None) -> pd.DataFrame:
    """Top-level helper preserving the original signature `read(part="", columns=None)`.

    Reads only the columns (and row groups) it needs, straight from storage.
    """
    return dataset_manager.read(part=part, columns=columns)


def _safe_json_value(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, (float, np.floating)):
        if math.isnan(val) or math.isinf(val):
            return None
        return round(float(val), 4)
    if isinstance(val, (int, np.integer)):
        return int(val)
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if isinstance(val, (pd.Timestamp, datetime)):
        return val.isoformat()
    return str(val)


def inspect_dataframe(df: pd.DataFrame, partition: str = "") -> dict[str, Any]:
    """Compute schema, missingness, duplicates, and statistical summary for any dataframe."""
    row_count, col_count = df.shape
    duplicate_count = int(df.duplicated().sum())
    total_cells = max(1, row_count * col_count)
    total_missing = int(df.isna().sum().sum())

    columns_info: list[dict[str, Any]] = []
    numeric_cols: list[str] = []
    categorical_cols: list[str] = []

    for col in df.columns:
        series = df[col]
        dtype_str = str(series.dtype)
        missing = int(series.isna().sum())
        missing_pct = round((missing / max(1, row_count)) * 100.0, 2)
        unique = int(series.nunique(dropna=True))

        is_num = pd.api.types.is_numeric_dtype(series)
        if is_num:
            numeric_cols.append(str(col))
        else:
            categorical_cols.append(str(col))

        entry: dict[str, Any] = {
            "name": str(col),
            "dtype": dtype_str,
            "kind": "numeric" if is_num else ("datetime" if pd.api.types.is_datetime64_any_dtype(series) else "categorical"),
            "missing_count": missing,
            "missing_pct": missing_pct,
            "unique_count": unique,
        }
        if is_num and row_count > 0 and missing < row_count:
            clean = series.dropna()
            entry["summary"] = {
                "min": _safe_json_value(clean.min()),
                "max": _safe_json_value(clean.max()),
                "mean": _safe_json_value(clean.mean()),
                "std": _safe_json_value(clean.std()),
                "median": _safe_json_value(clean.median()),
            }
        elif row_count > 0 and missing < row_count:
            top_vals = series.dropna().astype(str).value_counts().head(5).to_dict()
            entry["top_values"] = {str(k): int(v) for k, v in top_vals.items()}
        columns_info.append(entry)

    return {
        "partition": partition,
        "row_count": int(row_count),
        "column_count": int(col_count),
        "duplicate_count": duplicate_count,
        "missing_cells": total_missing,
        "missing_pct": round((total_missing / total_cells) * 100.0, 2),
        "numeric_column_count": len(numeric_cols),
        "categorical_column_count": len(categorical_cols),
        "numeric_columns": numeric_cols,
        "categorical_columns": categorical_cols,
        "columns": columns_info,
    }


def preview_dataframe(
    df: pd.DataFrame,
    limit: int = 20,
    search: str = "",
    columns: list[str] | None = None,
) -> dict[str, Any]:
    """Return a clean JSON-serializable preview of up to `limit` rows."""
    selected = [c for c in (columns or list(df.columns)) if c in df.columns]
    if not selected:
        selected = list(df.columns)

    view = df[selected]
    if search.strip():
        needle = search.strip().lower()
        match_mask = pd.Series(False, index=view.index)
        for col in selected:
            match_mask |= view[col].astype(str).str.lower().str.contains(needle, regex=False, na=False)
        view = view[match_mask]

    filtered_total = int(len(view))
    sample = view.head(max(1, min(limit, 100)))
    rows = [
        {str(col): _safe_json_value(row[col]) for col in selected}
        for _, row in sample.iterrows()
    ]
    return {
        "columns": [str(c) for c in selected],
        "available_columns": [str(c) for c in df.columns],
        "total_rows": int(len(df)),
        "filtered_rows": filtered_total,
        "returned_rows": len(rows),
        "rows": rows,
    }
