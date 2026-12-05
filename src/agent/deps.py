"""Agent dependency injection — lazy global singletons."""

from pathlib import Path

from src.dsl2sql.compiler import DSL2SQLCompiler
from src.executor.runner import QueryExecutor
from src.metric_store.loader import MetricStore
from src.nl2dsl.generator import NL2DSLGenerator
from src.nl2dsl.validator import DSLValidator
from src.rag.retriever import KeywordRetriever, MetadataRetriever, chroma_index_exists

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

_store: MetricStore | None = None
_retriever: MetadataRetriever | None = None
_generator: NL2DSLGenerator | None = None
_validator: DSLValidator | None = None
_compiler: DSL2SQLCompiler | None = None
_executor: QueryExecutor | None = None


def get_store() -> MetricStore:
    global _store
    if _store is None:
        _store = MetricStore(PROJECT_ROOT / "config" / "metrics.yaml")
    return _store


def get_retriever():
    """Prefer keyword recall (zero embedding tokens). Use vector RAG only when a Chroma index already exists."""
    global _retriever
    if _retriever is None:
        persist = str(PROJECT_ROOT / "data" / "chroma_db")
        if chroma_index_exists(persist):
            _retriever = MetadataRetriever(persist_directory=persist)
        else:
            _retriever = KeywordRetriever(get_store())
    return _retriever


def get_generator() -> NL2DSLGenerator:
    global _generator
    if _generator is None:
        _generator = NL2DSLGenerator()
    return _generator


def get_validator() -> DSLValidator:
    global _validator
    if _validator is None:
        _validator = DSLValidator()
    return _validator


def get_compiler() -> DSL2SQLCompiler:
    global _compiler
    if _compiler is None:
        _compiler = DSL2SQLCompiler(get_store())
    return _compiler


def get_executor() -> QueryExecutor:
    global _executor
    if _executor is None:
        _executor = QueryExecutor(PROJECT_ROOT / "data" / "warehouse.duckdb")
    return _executor
