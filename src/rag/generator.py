import logging
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from rag.config import Settings, settings
from rag.models import Citation, Message, MessageRole, RetrievedChunk

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a helpful assistant that answers questions based on the provided context.
Use ONLY the context below to answer. If the context doesn't contain the answer, say "I don't have enough information in the provided sources to answer that question."
Cite your sources using [Source N] format corresponding to the numbered context chunks.
Be concise and accurate."""

LOW_CONFIDENCE_ADDENDUM = """
WARNING: The retrieved context may not be highly relevant to the question. If you are not confident the context answers the question, clearly state that you don't have sufficient information rather than guessing."""

REWRITE_PROMPT = """Given the conversation history and a follow-up question, rewrite the follow-up question to be a standalone question that captures the full context.

Conversation history:
{history}

Follow-up question: {question}

Rewrite the follow-up question as a standalone question. Output ONLY the rewritten question, nothing else."""


def build_system_prompt(low_confidence: bool = False) -> str:
    prompt = SYSTEM_PROMPT
    if low_confidence:
        prompt += LOW_CONFIDENCE_ADDENDUM
    return prompt


def build_context_block(chunks: list[RetrievedChunk]) -> str:
    parts = []
    for i, chunk in enumerate(chunks, 1):
        source = chunk.source_path.split("/")[-1] if "/" in chunk.source_path else chunk.source_path
        meta_parts = [f"Source: {source}"]
        if chunk.metadata.get("page"):
            meta_parts.append(f"Page: {chunk.metadata['page']}")
        if chunk.metadata.get("section"):
            meta_parts.append(f"Section: {chunk.metadata['section']}")
        meta_line = " | ".join(meta_parts)
        parts.append(f"[Source {i}] ({meta_line})\n{chunk.text}")
    return "\n\n---\n\n".join(parts)


def build_citations(chunks: list[RetrievedChunk]) -> list[Citation]:
    return [
        Citation(
            source_path=c.source_path,
            chunk_id=c.chunk_id,
            snippet=c.text[:200],
        )
        for c in chunks
    ]


def build_history_block(history: list[Message]) -> str:
    if not history:
        return ""
    lines = []
    for m in history:
        role_label = "User" if m.role == MessageRole.USER else "Assistant"
        lines.append(f"{role_label}: {m.content}")
    return "Previous conversation:\n" + "\n".join(lines)


def rewrite_query(llm: "BaseLLM", history: list[Message], query: str) -> str:
    if not history:
        return query
    history_text = "\n".join(f"{m.role.value}: {m.content}" for m in history)
    prompt = REWRITE_PROMPT.format(history=history_text, question=query)
    return llm.generate_raw(prompt).strip()


class BaseLLM(ABC):
    @abstractmethod
    def generate(self, query: str, context: str, system_prompt: str = "",
                 history_block: str = "") -> str: ...

    @abstractmethod
    def generate_raw(self, prompt: str) -> str: ...

    @abstractmethod
    async def stream(self, query: str, context: str, system_prompt: str = "",
                     history_block: str = "") -> AsyncIterator[str]: ...

    @abstractmethod
    async def stream_raw(self, prompt: str) -> AsyncIterator[str]:
        """Stream tokens from a raw prompt (no RAG context wrapping)."""
        ...


class OpenAILLM(BaseLLM):
    def __init__(self, cfg: Settings):
        from openai import AsyncOpenAI, OpenAI

        self.client = OpenAI(api_key=cfg.openai_api_key)
        self.async_client = AsyncOpenAI(api_key=cfg.openai_api_key)
        self.model = cfg.openai_chat_model
        self.temperature = cfg.llm_temperature
        self.max_tokens = cfg.llm_max_tokens

    def _messages(self, query: str, context: str, system_prompt: str = "",
                  history_block: str = "") -> list[dict]:
        sys_prompt = system_prompt or SYSTEM_PROMPT
        user_content = ""
        if history_block:
            user_content += f"{history_block}\n\n"
        user_content += f"Context:\n{context}\n\nQuestion: {query}"
        return [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_content},
        ]

    def generate(self, query: str, context: str, system_prompt: str = "",
                 history_block: str = "") -> str:
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=self._messages(query, context, system_prompt, history_block),
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )
        return resp.choices[0].message.content

    def generate_raw(self, prompt: str) -> str:
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=256,
        )
        return resp.choices[0].message.content

    async def stream(self, query: str, context: str, system_prompt: str = "",
                     history_block: str = "") -> AsyncIterator[str]:
        resp = await self.async_client.chat.completions.create(
            model=self.model,
            messages=self._messages(query, context, system_prompt, history_block),
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            stream=True,
        )
        async for chunk in resp:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta

    async def stream_raw(self, prompt: str) -> AsyncIterator[str]:
        resp = await self.async_client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            stream=True,
        )
        async for chunk in resp:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta


class AnthropicLLM(BaseLLM):
    def __init__(self, cfg: Settings):
        import anthropic

        self.client = anthropic.Anthropic(api_key=cfg.anthropic_api_key)
        self.async_client = anthropic.AsyncAnthropic(api_key=cfg.anthropic_api_key)
        self.model = cfg.anthropic_chat_model
        self.temperature = cfg.llm_temperature
        self.max_tokens = cfg.llm_max_tokens

    def generate(self, query: str, context: str, system_prompt: str = "",
                 history_block: str = "") -> str:
        sys_prompt = system_prompt or SYSTEM_PROMPT
        user_content = ""
        if history_block:
            user_content += f"{history_block}\n\n"
        user_content += f"Context:\n{context}\n\nQuestion: {query}"
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=sys_prompt,
            messages=[{"role": "user", "content": user_content}],
            temperature=self.temperature,
        )
        return resp.content[0].text

    def generate_raw(self, prompt: str) -> str:
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=256,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
        )
        return resp.content[0].text

    async def stream(self, query: str, context: str, system_prompt: str = "",
                     history_block: str = "") -> AsyncIterator[str]:
        sys_prompt = system_prompt or SYSTEM_PROMPT
        user_content = ""
        if history_block:
            user_content += f"{history_block}\n\n"
        user_content += f"Context:\n{context}\n\nQuestion: {query}"
        async with self.async_client.messages.stream(
            model=self.model,
            max_tokens=self.max_tokens,
            system=sys_prompt,
            messages=[{"role": "user", "content": user_content}],
            temperature=self.temperature,
        ) as stream:
            async for text in stream.text_stream:
                yield text

    async def stream_raw(self, prompt: str) -> AsyncIterator[str]:
        async with self.async_client.messages.stream(
            model=self.model,
            max_tokens=self.max_tokens,
            messages=[{"role": "user", "content": prompt}],
            temperature=self.temperature,
        ) as stream:
            async for text in stream.text_stream:
                yield text


class Generator:
    def __init__(self, cfg: Settings | None = None):
        self.cfg = cfg or settings
        self.llm = self._init_llm()

    def _init_llm(self) -> BaseLLM:
        if self.cfg.llm_provider == "anthropic":
            return AnthropicLLM(self.cfg)
        return OpenAILLM(self.cfg)

    # --- Single-turn (existing /query endpoints) ---

    def generate(
        self, query: str, chunks: list[RetrievedChunk]
    ) -> tuple[str, list[Citation]]:
        context = build_context_block(chunks)
        citations = build_citations(chunks)
        answer = self.llm.generate(query, context)
        return answer, citations

    async def stream(
        self, query: str, chunks: list[RetrievedChunk]
    ) -> AsyncIterator[str]:
        context = build_context_block(chunks)
        async for token in self.llm.stream(query, context):
            yield token

    # --- Multi-turn (new /chat endpoints) ---

    def check_confidence(self, chunks: list[RetrievedChunk], threshold: float) -> bool:
        """Return True if confidence is LOW (top score below threshold)."""
        if not chunks:
            return True
        return chunks[0].score < threshold

    def rewrite_query(self, history: list[Message], query: str) -> str:
        return rewrite_query(self.llm, history, query)

    def generate_chat(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        history: list[Message] | None = None,
        low_confidence: bool = False,
    ) -> tuple[str, list[Citation]]:
        context = build_context_block(chunks)
        citations = build_citations(chunks)
        system_prompt = build_system_prompt(low_confidence)
        history_block = build_history_block(history or [])
        answer = self.llm.generate(query, context, system_prompt, history_block)
        return answer, citations

    async def stream_chat(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        history: list[Message] | None = None,
        low_confidence: bool = False,
    ) -> AsyncIterator[str]:
        context = build_context_block(chunks)
        system_prompt = build_system_prompt(low_confidence)
        history_block = build_history_block(history or [])
        async for token in self.llm.stream(query, context, system_prompt, history_block):
            yield token
