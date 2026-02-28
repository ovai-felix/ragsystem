"""Generate synthetic Q&A pairs from ingested document chunks.

Usage:
    python -m eval.dataset.generate_synthetic [--output eval/dataset/eval_dataset.json] [--max-chunks 40]

Reads chunks from ChromaDB, sends each to the LLM to generate Q&A pairs,
caches intermediate results for resumability, and merges with manual cases.
"""

import argparse
import hashlib
import json
import logging
from pathlib import Path

from rag.config import settings
from rag.generator import Generator
from rag.vectorstore import VectorStore

logger = logging.getLogger(__name__)

GENERATION_PROMPT = """Given this document chunk, generate exactly 3 question-answer pairs.

Requirements:
- Questions should be realistic ones a user would ask
- Answers must be based ONLY on the text provided
- Include the exact text span that supports each answer
- Keep answers concise (1-3 sentences)

Return ONLY a JSON object with this format:
{{"pairs": [
  {{"question": "...", "answer": "...", "evidence_span": "..."}},
  {{"question": "...", "answer": "...", "evidence_span": "..."}},
  {{"question": "...", "answer": "...", "evidence_span": "..."}}
]}}

Document chunk (source: {source_path}, type: {doc_type}):
---
{chunk_text}
---"""


def load_chunks_from_chromadb(max_chunks: int = 40) -> list[dict]:
    """Load chunks from ChromaDB for dataset generation."""
    store = VectorStore()
    result = store.collection.get(
        include=["documents", "metadatas"],
        limit=max_chunks,
    )
    chunks = []
    for i, cid in enumerate(result["ids"]):
        meta = result["metadatas"][i] if result["metadatas"] else {}
        chunks.append({
            "chunk_id": cid,
            "text": result["documents"][i],
            "source_path": meta.get("source_path", ""),
            "doc_type": meta.get("doc_type", "unknown"),
        })
    return chunks


def generate_pairs_for_chunk(
    chunk: dict, generator: Generator, cache_dir: Path
) -> list[dict]:
    """Generate Q&A pairs for a single chunk. Uses cache for resumability."""
    cache_file = cache_dir / f"{chunk['chunk_id']}.json"
    if cache_file.exists():
        logger.info("Using cached result for chunk %s", chunk["chunk_id"])
        return json.loads(cache_file.read_text())

    prompt = GENERATION_PROMPT.format(
        source_path=chunk["source_path"],
        doc_type=chunk["doc_type"],
        chunk_text=chunk["text"][:3000],
    )

    try:
        raw = generator.llm.generate_raw(prompt)
        text = raw.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()

        data = json.loads(text)
        pairs = []
        for j, pair in enumerate(data.get("pairs", [])):
            qid = hashlib.sha256(
                f"{chunk['chunk_id']}_{j}_{pair['question']}".encode()
            ).hexdigest()[:12]
            pairs.append({
                "id": f"syn_{qid}",
                "question": pair["question"],
                "ground_truth_answer": pair["answer"],
                "relevant_chunk_ids": [chunk["chunk_id"]],
                "relevant_source_paths": [chunk["source_path"]],
                "category": "synthetic",
                "doc_type": chunk["doc_type"],
                "tags": [],
            })

        cache_file.write_text(json.dumps(pairs, indent=2))
        logger.info("Generated %d pairs for chunk %s", len(pairs), chunk["chunk_id"])
        return pairs

    except (json.JSONDecodeError, KeyError, Exception) as e:
        logger.warning("Failed to generate pairs for chunk %s: %s", chunk["chunk_id"], e)
        return []


def deduplicate(pairs: list[dict]) -> list[dict]:
    """Remove duplicate questions (exact match after lowering)."""
    seen = set()
    unique = []
    for p in pairs:
        key = p["question"].lower().strip()
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic eval dataset")
    parser.add_argument(
        "--output", default="eval/dataset/eval_dataset.json", help="Output path"
    )
    parser.add_argument(
        "--max-chunks", type=int, default=40, help="Max chunks to process"
    )
    parser.add_argument("--verbose", is_flag=False, action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )

    cache_dir = Path("eval/dataset/.cache")
    cache_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Loading chunks from ChromaDB (max %d)...", args.max_chunks)
    chunks = load_chunks_from_chromadb(args.max_chunks)
    logger.info("Loaded %d chunks", len(chunks))

    if not chunks:
        logger.error("No chunks found in ChromaDB. Run ingestion first.")
        return

    generator = Generator()
    all_pairs = []

    for i, chunk in enumerate(chunks):
        logger.info("Processing chunk %d/%d: %s", i + 1, len(chunks), chunk["chunk_id"][:16])
        pairs = generate_pairs_for_chunk(chunk, generator, cache_dir)
        all_pairs.extend(pairs)

    # Deduplicate synthetic pairs
    all_pairs = deduplicate(all_pairs)
    logger.info("Generated %d unique synthetic pairs", len(all_pairs))

    # Merge with manual cases
    manual_path = Path("eval/dataset/manual_cases.json")
    if manual_path.exists():
        manual = json.loads(manual_path.read_text())
        all_pairs.extend(manual)
        logger.info("Added %d manual edge cases", len(manual))

    # Write final dataset
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(all_pairs, indent=2))
    logger.info("Wrote %d total Q&A pairs to %s", len(all_pairs), output_path)


if __name__ == "__main__":
    main()
