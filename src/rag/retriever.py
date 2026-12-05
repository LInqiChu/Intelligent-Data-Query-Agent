"""Metadata recall: vector RAG (uses the API) or keyword recall (zero tokens)."""

from pathlib import Path

from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document

from src.llm import get_embeddings
from src.metric_store.loader import MetricStore


class MetadataRetriever:
    def __init__(self, persist_directory: str = "data/chroma_db", top_k: int = 5):
        self.top_k = top_k
        self.embeddings = get_embeddings()
        self.vectorstore = Chroma(
            persist_directory=persist_directory,
            embedding_function=self.embeddings,
        )

    def recall(self, query: str, top_k: int | None = None) -> list[Document]:
        k = top_k or self.top_k
        results = self.vectorstore.similarity_search_with_score(query, k=k * 2)

        weighted = []
        for doc, score in results:
            weight = doc.metadata.get("weight", 1.0)
            adjusted_score = score / weight
            weighted.append((doc, adjusted_score))

        weighted.sort(key=lambda x: x[1])
        return [doc for doc, _ in weighted[:k]]

    def recall_metrics_only(self, query: str) -> list[Document]:
        all_docs = self.recall(query, top_k=10)
        return [d for d in all_docs if d.metadata.get("type") == "metric"]


class KeywordRetriever:
    """Local keyword and synonym recall. Does not call an embedding API."""

    def __init__(self, store: MetricStore, top_k: int = 5):
        self.store = store
        self.top_k = top_k

    def recall(self, query: str, top_k: int | None = None) -> list[Document]:
        k = top_k or self.top_k
        q = query.lower()
        scored: list[tuple[int, Document]] = []

        for metric in self.store.all_metrics:
            tokens = [metric.id, metric.name, *metric.synonyms, metric.description]
            score = sum(1 for t in tokens if t and t.lower() in q)
            if score == 0 and any(t.lower() in q for t in metric.synonyms):
                score = 1
            content = (
                f"{metric.name}({', '.join(metric.synonyms)}): "
                f"{metric.description}. Dimensions: {', '.join(metric.dimensions)}"
            )
            scored.append(
                (
                    score,
                    Document(
                        page_content=content,
                        metadata={"type": "metric", "metric_id": metric.id, "weight": 1.5},
                    ),
                )
            )

        scored.sort(key=lambda x: x[0], reverse=True)
        hits = [doc for s, doc in scored if s > 0][:k]
        if hits:
            return hits
        return [doc for _, doc in scored[:k]]

    def recall_metrics_only(self, query: str) -> list[Document]:
        return self.recall(query)


def chroma_index_exists(persist_directory: str) -> bool:
    path = Path(persist_directory)
    return path.exists() and any(path.iterdir())
