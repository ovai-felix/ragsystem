import logging

import chromadb

from rag.config import Settings, settings
from rag.models import Chunk

logger = logging.getLogger(__name__)


class VectorStore:
    def __init__(self, cfg: Settings | None = None):
        self.cfg = cfg or settings
        self.client = chromadb.HttpClient(
            host=self.cfg.chroma_host,
            port=self.cfg.chroma_port,
        )
        self.collection = self.client.get_or_create_collection(
            name=self.cfg.chroma_collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def health_check(self) -> bool:
        try:
            self.client.heartbeat()
            return True
        except Exception as e:
            logger.error("ChromaDB health check failed: %s", e)
            return False

    def upsert_chunks(self, chunks: list[Chunk], embeddings: list[list[float]]) -> int:
        if not chunks:
            return 0

        ids = [c.chunk_id for c in chunks]
        documents = [c.text for c in chunks]
        metadatas = [
            {
                "source_path": c.source_path,
                "doc_type": c.doc_type,
                **{k: str(v) if isinstance(v, list) else v for k, v in c.metadata.items()},
            }
            for c in chunks
        ]

        batch_size = 100
        total = 0
        for i in range(0, len(ids), batch_size):
            end = i + batch_size
            self.collection.upsert(
                ids=ids[i:end],
                documents=documents[i:end],
                embeddings=embeddings[i:end],
                metadatas=metadatas[i:end],
            )
            total += len(ids[i:end])

        logger.info("Upserted %d chunks to ChromaDB", total)
        return total

    def delete_by_source(self, source_path: str) -> None:
        self.collection.delete(where={"source_path": source_path})
        logger.info("Deleted chunks for source: %s", source_path)

    def list_sources(self, vertical: str | None = None) -> list[dict]:
        """Return unique source documents with metadata and chunk counts.

        When a vertical is specified, includes both sources tagged with that
        vertical and untagged sources (ingested before verticals were added).
        """
        sources: dict[str, dict] = {}
        offset = 0
        page_size = 5000
        while True:
            result = self.collection.get(
                include=["metadatas"],
                limit=page_size,
                offset=offset,
            )
            if not result["ids"]:
                break
            for meta in result["metadatas"]:
                if vertical:
                    src_vertical = meta.get("vertical", "")
                    if src_vertical and src_vertical != vertical:
                        continue
                sp = meta.get("source_path", "")
                if sp not in sources:
                    sources[sp] = {
                        "source_path": sp,
                        "doc_type": meta.get("doc_type", "unknown"),
                        "chunk_count": 0,
                    }
                sources[sp]["chunk_count"] += 1
            offset += len(result["ids"])
        return list(sources.values())

    def query(
        self,
        query_embedding: list[float],
        top_k: int = 20,
        where: dict | None = None,
    ) -> list[tuple[str, float, str, dict]]:
        """Query by embedding. Returns [(chunk_id, distance, text, metadata)]."""
        kwargs = {
            "query_embeddings": [query_embedding],
            "n_results": top_k,
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            kwargs["where"] = where
        results = self.collection.query(**kwargs)
        out = []
        for i in range(len(results["ids"][0])):
            out.append((
                results["ids"][0][i],
                results["distances"][0][i],
                results["documents"][0][i],
                results["metadatas"][0][i],
            ))
        return out

    def get_existing_ids(self, chunk_ids: list[str]) -> set[str]:
        """Check which chunk IDs already exist in ChromaDB."""
        existing: set[str] = set()
        unique_ids = list(set(chunk_ids))
        batch_size = 100
        for i in range(0, len(unique_ids), batch_size):
            batch = unique_ids[i : i + batch_size]
            result = self.collection.get(ids=batch, include=[])
            existing.update(result["ids"])
        return existing

    def count(self) -> int:
        return self.collection.count()
