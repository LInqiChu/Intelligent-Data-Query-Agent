"""Embed metadata and store it in the vector index."""

from pathlib import Path

import yaml
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document

from src.llm import get_embeddings

from src.metric_store.loader import MetricStore


class MetadataIndexer:
    def __init__(
        self,
        metric_store: MetricStore,
        tables_path: str | Path,
        persist_directory: str = "data/chroma_db",
    ):
        self.metric_store = metric_store
        self.tables_path = Path(tables_path)
        self.persist_directory = persist_directory
        self.embeddings = get_embeddings()

    def build_documents(self) -> list[Document]:
        docs: list[Document] = []

        for metric in self.metric_store.all_metrics:
            content = (
                f"{metric.name}({', '.join(metric.synonyms)}): "
                f"{metric.description}. "
                f"Dimensions: {', '.join(metric.dimensions)}. "
                f"Table: {metric.source_table}"
            )
            docs.append(
                Document(
                    page_content=content,
                    metadata={"type": "metric", "metric_id": metric.id, "weight": 1.5},
                )
            )

        with open(self.tables_path, encoding="utf-8") as f:
            tables_data = yaml.safe_load(f)

        for table in tables_data.get("tables", []):
            cols = ", ".join(
                f"{c['name']}({c['description']})" for c in table.get("columns", [])
            )
            docs.append(
                Document(
                    page_content=f"Table {table['name']}: {table['description']}. Columns: {cols}",
                    metadata={"type": "table", "table_name": table["name"], "weight": 1.0},
                )
            )

        return docs

    def index(self) -> Chroma:
        docs = self.build_documents()
        return Chroma.from_documents(
            documents=docs,
            embedding=self.embeddings,
            persist_directory=self.persist_directory,
        )
