"""Generation evaluation metrics: faithfulness, relevance, correctness, citation accuracy."""

import json
import logging

import numpy as np

logger = logging.getLogger(__name__)

FAITHFULNESS_PROMPT = """You are an evaluation judge. Score how faithful the answer is to the provided context.

A faithful answer only contains claims that are supported by the context. An unfaithful answer contains claims not found in or contradicted by the context.

Context:
---
{context}
---

Answer to evaluate:
---
{answer}
---

Return a JSON object with exactly this format:
{{"score": <float 0.0 to 1.0>, "reasoning": "<brief explanation>"}}

Where 1.0 means perfectly faithful (every claim is supported) and 0.0 means completely unfaithful.
Return ONLY the JSON object, no other text."""

RELEVANCE_PROMPT = """You are an evaluation judge. Score how relevant the answer is to the question.

A relevant answer directly addresses what was asked. An irrelevant answer is off-topic or fails to answer the question.

Question:
---
{question}
---

Answer to evaluate:
---
{answer}
---

Return a JSON object with exactly this format:
{{"score": <float 0.0 to 1.0>, "reasoning": "<brief explanation>"}}

Where 1.0 means perfectly relevant and 0.0 means completely irrelevant.
Return ONLY the JSON object, no other text."""


def evaluate_faithfulness(answer: str, context: str, llm) -> float | None:
    """LLM-as-judge: score 0-1 for whether the answer is faithful to context."""
    prompt = FAITHFULNESS_PROMPT.format(context=context, answer=answer)
    return _parse_llm_score(llm, prompt, "faithfulness")


def evaluate_relevance(answer: str, question: str, llm) -> float | None:
    """LLM-as-judge: score 0-1 for whether the answer addresses the question."""
    prompt = RELEVANCE_PROMPT.format(question=question, answer=answer)
    return _parse_llm_score(llm, prompt, "relevance")


def evaluate_correctness(answer: str, ground_truth: str, embedder) -> float:
    """Cosine similarity between embeddings of answer and ground truth."""
    emb_answer = np.array(embedder.embed_text(answer))
    emb_truth = np.array(embedder.embed_text(ground_truth))

    norm_a = np.linalg.norm(emb_answer)
    norm_b = np.linalg.norm(emb_truth)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(emb_answer, emb_truth) / (norm_a * norm_b))


def evaluate_citation_accuracy(
    citation_source_paths: list[str],
    expected_source_paths: list[str],
) -> float:
    """Fraction of citations that reference a correct source document."""
    if not citation_source_paths:
        return 0.0 if expected_source_paths else 1.0

    expected_set = set(expected_source_paths)
    correct = sum(1 for p in citation_source_paths if p in expected_set)
    return correct / len(citation_source_paths)


def _parse_llm_score(llm, prompt: str, metric_name: str) -> float | None:
    """Call LLM and parse JSON score response. Retries once on parse failure."""
    for attempt in range(2):
        try:
            raw = llm.generate_raw(prompt)
            # Strip markdown code fences if present
            text = raw.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[1] if "\n" in text else text[3:]
                if text.endswith("```"):
                    text = text[:-3]
                text = text.strip()
            data = json.loads(text)
            score = float(data["score"])
            return max(0.0, min(1.0, score))
        except (json.JSONDecodeError, KeyError, ValueError, TypeError) as e:
            logger.warning(
                "Failed to parse %s score (attempt %d): %s — raw: %s",
                metric_name, attempt + 1, e, raw[:200] if 'raw' in dir() else "N/A",
            )
    return None
