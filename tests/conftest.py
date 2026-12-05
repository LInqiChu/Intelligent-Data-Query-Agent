"""Shared pytest fixtures. Unit tests do not call the LLM."""

import sys
from pathlib import Path

import duckdb
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.dsl2sql.compiler import DSL2SQLCompiler
from src.dsl2sql.time_parser import TimeParser
from src.metric_store.loader import MetricStore
from src.nl2dsl.validator import DSLValidator


@pytest.fixture
def metric_store():
    return MetricStore(PROJECT_ROOT / "config" / "metrics.yaml")


@pytest.fixture
def dsl_validator():
    return DSLValidator()


@pytest.fixture
def compiler(metric_store):
    return DSL2SQLCompiler(metric_store)


@pytest.fixture
def time_parser():
    return TimeParser(data_range=("2024-01-01", "2025-06-30"))


@pytest.fixture
def duckdb_conn():
    conn = duckdb.connect(":memory:")
    conn.execute("""
        CREATE TABLE orders (
            order_id VARCHAR, order_date DATE, category_l1 VARCHAR,
            sales_amount DOUBLE, user_id VARCHAR, is_new_user BOOLEAN,
            province VARCHAR
        )
    """)
    yield conn
    conn.close()
