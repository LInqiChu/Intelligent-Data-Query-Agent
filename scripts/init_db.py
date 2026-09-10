"""一键初始化：生成 Mock 数据；RAG 向量索引可选（会消耗 Embedding Token）"""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")


def main():
    parser = argparse.ArgumentParser(description="初始化 DuckDB；可选构建 RAG 向量索引")
    parser.add_argument(
        "--skip-rag",
        action="store_true",
        help="只生成 Mock 数据，不调用 Embedding API（推荐本地开发默认使用）",
    )
    args = parser.parse_args()

    print("=== Step 1: 生成 Mock 数据（不消耗 API Token）===")
    from data.mock.generate_mock_data import main as gen_data

    gen_data()

    if args.skip_rag:
        print("\n已跳过 RAG 向量索引。Agent 将使用本地关键词召回，零 Embedding Token。")
        print(f"数据库: {PROJECT_ROOT / 'data' / 'warehouse.duckdb'}")
        return

    print("\n=== Step 2: 构建 RAG 索引（会调用 Embedding API）===")
    from src.metric_store.loader import MetricStore
    from src.rag.indexer import MetadataIndexer

    store = MetricStore(PROJECT_ROOT / "config" / "metrics.yaml")
    indexer = MetadataIndexer(
        metric_store=store,
        tables_path=PROJECT_ROOT / "config" / "tables.yaml",
        persist_directory=str(PROJECT_ROOT / "data" / "chroma_db"),
    )
    indexer.index()
    print("RAG 索引构建完成。")
    print(f"数据库: {PROJECT_ROOT / 'data' / 'warehouse.duckdb'}")
    print(f"向量库: {PROJECT_ROOT / 'data' / 'chroma_db'}")


if __name__ == "__main__":
    main()
