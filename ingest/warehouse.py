"""DuckDB warehouse connection shared by ingest, features and the app."""

from __future__ import annotations

import os
from pathlib import Path

import duckdb
from dotenv import load_dotenv

load_dotenv()


def connect(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    path = Path(os.getenv("WAREHOUSE_PATH", "data/warehouse.duckdb"))
    path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(path), read_only=read_only)
