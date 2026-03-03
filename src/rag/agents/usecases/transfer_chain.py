"""UC2 — Transfer Chain Orchestration.

Routes queries to multiple collections, retrieves in parallel,
and synthesizes a unified answer with per-collection citations.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from rag.agents.llm import AgentLLM
from rag.agents.models import AgentState, AgentStatus
from rag.agents.prompts import MERGER_PROMPT, ROUTER_PROMPT
from rag.agents.verticals import build_prompt_context

logger = logging.getLogger(__name__)


class TransferChainUseCase:
    """UC2: Route → Parallel Retrieve → Merge/Synthesize."""

    def __init__(self, llm: AgentLLM | None = None) -> None:
        self.llm = llm or AgentLLM()

    async def run(
        self,
        query: str,
        session_id: str = "",
        history: list[dict[str, str]] | None = None,
        vertical: str = "",
    ) -> AgentState:
        state = AgentState(
            query=query,
            session_id=session_id,
            use_case="transfer_chain",
            vertical=vertical,
            history=history or [],
        )

        logger.info("UC2 starting (agent=%s, query=%s)", state.agent_id, query[:80])

        # Step 1: Discover available collections
        collections = await self._discover_collections()
        if not collections:
            state.final_answer = "No document collections available."
            state.set_status(AgentStatus.DONE)
            return state

        state.add_step(node="discover", collections=collections)

        # Step 2: Route query to relevant collections
        routing = await self._route_query(query, collections, vertical=vertical)
        state.add_step(
            node="router",
            selected_collections=routing["collections"],
            sub_queries=routing.get("sub_queries", {}),
            reasoning=routing.get("reasoning", ""),
        )

        # Step 3: Parallel retrieval from selected collections
        selected = routing["collections"]
        sub_queries = routing.get("sub_queries", {})

        results = await self._parallel_retrieve(selected, sub_queries, query)
        state.add_step(
            node="parallel_retrieve",
            collection_count=len(results),
            total_chunks=sum(len(r.get("chunks", [])) for r in results.values()),
        )

        state.structured_data["collection_results"] = results

        # Step 4: Merge and synthesize
        final_answer = await self._merge_results(query, results, vertical=vertical)
        state.final_answer = final_answer
        state.set_status(AgentStatus.DONE)

        state.add_step(node="synthesizer", answer_length=len(final_answer))

        logger.info(
            "UC2 finished (agent=%s, collections=%d, steps=%d)",
            state.agent_id,
            len(selected),
            state.step_count,
        )
        return state

    async def run_stream(self, query: str, session_id: str = "", history: list[dict[str, str]] | None = None, vertical: str = ""):
        """Stream step events for the transfer chain."""
        state = AgentState(
            query=query,
            session_id=session_id,
            use_case="transfer_chain",
            vertical=vertical,
            history=history or [],
        )

        # Step 1: Discover
        collections = await self._discover_collections()
        step_data = {"node": "discover", "collections": collections}
        state.add_step(**step_data)
        yield {"type": "step", "data": step_data}

        if not collections:
            state.final_answer = "No document collections available."
            state.set_status(AgentStatus.DONE)
            yield {"type": "done", "data": {"answer": state.final_answer, "steps": state.step_count}}
            return

        # Step 2: Route
        routing = await self._route_query(query, collections, vertical=vertical)
        step_data = {
            "node": "router",
            "selected_collections": routing["collections"],
            "sub_queries": routing.get("sub_queries", {}),
            "reasoning": routing.get("reasoning", ""),
        }
        state.add_step(**step_data)
        yield {"type": "step", "data": step_data}

        # Step 3: Parallel retrieve
        selected = routing["collections"]
        sub_queries = routing.get("sub_queries", {})
        results = await self._parallel_retrieve(selected, sub_queries, query)

        step_data = {
            "node": "parallel_retrieve",
            "collection_count": len(results),
            "total_chunks": sum(len(r.get("chunks", [])) for r in results.values()),
        }
        state.add_step(**step_data)
        yield {"type": "step", "data": step_data}

        # Step 4: Merge
        final_answer = await self._merge_results(query, results, vertical=vertical)
        state.final_answer = final_answer
        state.set_status(AgentStatus.DONE)
        yield {"type": "done", "data": {"answer": final_answer, "steps": state.step_count}}

    async def _discover_collections(self) -> list[str]:
        """Query ChromaDB metadata for distinct doc_types."""
        try:
            from rag.server import retriever

            if not retriever:
                return []

            collection = retriever.vectorstore.collection
            result = collection.get(limit=1000, include=["metadatas"])

            doc_types = set()
            for meta in (result.get("metadatas") or []):
                if meta and meta.get("doc_type"):
                    doc_types.add(meta["doc_type"])

            return sorted(doc_types) if doc_types else ["general"]
        except Exception as e:
            logger.warning("Collection discovery failed: %s", e)
            return ["general"]

    async def _route_query(self, query: str, collections: list[str], vertical: str = "") -> dict[str, Any]:
        """Use LLM to classify query into relevant collections."""
        prompt = ROUTER_PROMPT.format(
            vertical_context=build_prompt_context(vertical),
            collections="\n".join(f"- {c}" for c in collections),
            query=query,
        )

        response = await self.llm.generate_raw(prompt)

        try:
            cleaned = response.text.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            data = json.loads(cleaned)
            # Validate collections exist
            data["collections"] = [c for c in data.get("collections", []) if c in collections]
            if not data["collections"]:
                data["collections"] = collections[:1]
            return data
        except (json.JSONDecodeError, KeyError):
            return {"collections": collections[:1], "sub_queries": {}, "reasoning": "Parse error, using first collection"}

    async def _parallel_retrieve(
        self,
        collections: list[str],
        sub_queries: dict[str, str],
        fallback_query: str,
    ) -> dict[str, Any]:
        """Retrieve from multiple collections in parallel."""
        from rag.agents.tools.rag_tools import rag_retrieve

        async def _retrieve_one(collection: str) -> tuple[str, dict]:
            q = sub_queries.get(collection, fallback_query)
            result = await rag_retrieve(query=q, top_k=5, filters={"doc_type": collection})
            return collection, result

        tasks = [_retrieve_one(c) for c in collections]
        results_list = await asyncio.gather(*tasks, return_exceptions=True)

        results = {}
        for item in results_list:
            if isinstance(item, Exception):
                logger.warning("Parallel retrieve error: %s", item)
                continue
            collection, data = item
            results[collection] = data

        return results

    async def _merge_results(self, query: str, results: dict[str, Any], vertical: str = "") -> str:
        """Synthesize results from multiple collections into a unified answer."""
        # Format results for the merger prompt
        formatted = []
        for collection, data in results.items():
            chunks = data.get("chunks", [])
            if chunks:
                chunk_text = "\n".join(
                    f"  [{collection}: Source {i+1}] {c.get('text', '')[:300]}"
                    for i, c in enumerate(chunks[:5])
                )
                formatted.append(f"Collection '{collection}' ({len(chunks)} results):\n{chunk_text}")
            else:
                formatted.append(f"Collection '{collection}': (no results)")

        prompt = MERGER_PROMPT.format(
            vertical_context=build_prompt_context(vertical),
            query=query,
            collection_results="\n\n".join(formatted),
        )

        response = await self.llm.generate_raw(prompt)
        return response.text
