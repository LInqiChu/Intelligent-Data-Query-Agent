"""One-shot setup: generate mock data. The RAG vector index is optional and spends embedding tokens."""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")


def main():
    parser = argparse.ArgumentParser(
        description="Initialize DuckDB and optionally build the RAG vector index"
    )
    parser.add_argument(
        "--skip-rag",
        action="store_true",
        help="Generate mock data only and do not call the embedding API (recommended for local development)",
    )
    args = parser.parse_args()

    print("=== Step 1: generate mock data (no API tokens) ===")
    from data.mock.generate_mock_data import main as gen_data

    gen_data()

    if args.skip_rag:
        print("\nSkipped the RAG vector index. The agent will use local keyword recall and spend no embedding tokens.")
        print(f"Database: {PROJECT_ROOT / 'data' / 'warehouse.duckdb'}")
        return

    print("\n=== Step 2: build the RAG index (calls the embedding API) ===")
    from src.metric_store.loader import MetricStore
    from src.rag.indexer import MetadataIndexer

    store = MetricStore(PROJECT_ROOT / "config" / "metrics.yaml")
    indexer = MetadataIndexer(
        metric_store=store,
        tables_path=PROJECT_ROOT / "config" / "tables.yaml",
        persist_directory=str(PROJECT_ROOT / "data" / "chroma_db"),
    )
    indexer.index()
    print("RAG index built.")
    print(f"Database: {PROJECT_ROOT / 'data' / 'warehouse.duckdb'}")
    print(f"Vector store: {PROJECT_ROOT / 'data' / 'chroma_db'}")


if __name__ == "__main__":
    main()
