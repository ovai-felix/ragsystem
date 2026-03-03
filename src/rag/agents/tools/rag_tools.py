"""RAG tool wrappers — expose retriever/generator as agent-callable tools."""

from __future__ import annotations

import logging
from typing import Any

from rag.agents.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


async def rag_retrieve(query: str, top_k: int = 5, filters: dict | None = None) -> dict[str, Any]:
    """Retrieve relevant chunks from the vector store."""
    from rag.server import retriever

    if not retriever:
        return {"error": "Retriever not initialized", "chunks": []}

    chunks = retriever.retrieve(query, top_k=top_k, filters=filters)
    return {
        "chunks": [
            {
                "chunk_id": c.chunk_id,
                "text": c.text,
                "source_path": c.source_path,
                "doc_type": c.doc_type,
                "score": c.score,
                "metadata": c.metadata,
            }
            for c in chunks
        ],
        "count": len(chunks),
    }


async def rag_query(query: str, top_k: int = 5, filters: dict | None = None) -> dict[str, Any]:
    """Retrieve chunks and generate an answer."""
    from rag.server import generator, retriever

    if not retriever or not generator:
        return {"error": "RAG components not initialized"}

    chunks = retriever.retrieve(query, top_k=top_k, filters=filters)
    answer, citations = generator.generate(query, chunks)
    return {
        "answer": answer,
        "citations": [c.model_dump() for c in citations],
        "chunk_count": len(chunks),
    }


async def collection_query(
    query: str,
    collection_name: str = "",
    doc_type: str = "",
    top_k: int = 5,
) -> dict[str, Any]:
    """Query a specific collection or doc_type filter."""
    filters = {}
    if doc_type:
        filters["doc_type"] = doc_type

    return await rag_retrieve(query, top_k=top_k, filters=filters or None)


def register_rag_tools(registry: ToolRegistry) -> None:
    """Register all RAG tools with the registry."""
    registry.register(
        name="rag_retrieve",
        description="Retrieve relevant document chunks from the knowledge base",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
                "top_k": {"type": "integer", "description": "Number of results (default: 5)"},
                "filters": {"type": "object", "description": "Optional metadata filters"},
            },
            "required": ["query"],
        },
        handler=rag_retrieve,
        read_only=True,
        use_cases=["query_resolution", "transfer_chain", "outbound_campaign"],
    )

    registry.register(
        name="rag_query",
        description="Retrieve chunks and generate an answer from the knowledge base",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Question to answer"},
                "top_k": {"type": "integer", "description": "Number of chunks (default: 5)"},
                "filters": {"type": "object", "description": "Optional metadata filters"},
            },
            "required": ["query"],
        },
        handler=rag_query,
        read_only=True,
        use_cases=["query_resolution"],
    )

    registry.register(
        name="collection_query",
        description="Query a specific document collection by doc_type",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
                "collection_name": {"type": "string", "description": "Collection name"},
                "doc_type": {"type": "string", "description": "Document type filter"},
                "top_k": {"type": "integer", "description": "Number of results (default: 5)"},
            },
            "required": ["query"],
        },
        handler=collection_query,
        read_only=True,
        use_cases=["transfer_chain"],
    )
