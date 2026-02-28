from unittest.mock import MagicMock, patch

from rag.generator import (
    build_citations,
    build_context_block,
    build_history_block,
    build_system_prompt,
    rewrite_query,
)
from rag.models import Message, MessageRole, RetrievedChunk


def _make_chunk(chunk_id: str, text: str, source: str = "/docs/test.txt",
                score: float = 0.9, metadata: dict | None = None) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        text=text,
        source_path=source,
        doc_type="manual",
        score=score,
        metadata=metadata or {},
    )


# --- Context block ---


def test_build_context_block():
    chunks = [
        _make_chunk("c1", "First chunk content", "/docs/a.txt"),
        _make_chunk("c2", "Second chunk content", "/docs/b.txt"),
    ]
    block = build_context_block(chunks)
    assert "[Source 1] (Source: a.txt)" in block
    assert "[Source 2] (Source: b.txt)" in block
    assert "First chunk content" in block
    assert "---" in block


def test_build_context_block_with_metadata():
    chunks = [
        _make_chunk("c1", "Content", "/docs/a.txt",
                     metadata={"page": "5", "section": "Installation"}),
    ]
    block = build_context_block(chunks)
    assert "Page: 5" in block
    assert "Section: Installation" in block


def test_build_context_block_no_metadata():
    chunks = [_make_chunk("c1", "Content", "/docs/a.txt")]
    block = build_context_block(chunks)
    assert "[Source 1] (Source: a.txt)" in block
    assert "Page:" not in block
    assert "Section:" not in block


# --- Citations ---


def test_build_citations():
    chunks = [_make_chunk("c1", "x" * 300, "/docs/a.txt")]
    citations = build_citations(chunks)
    assert len(citations) == 1
    assert citations[0].chunk_id == "c1"
    assert citations[0].source_path == "/docs/a.txt"
    assert len(citations[0].snippet) == 200


# --- System prompt ---


def test_build_system_prompt_normal():
    prompt = build_system_prompt(low_confidence=False)
    assert "WARNING" not in prompt
    assert "Source N" in prompt


def test_build_system_prompt_low_confidence():
    prompt = build_system_prompt(low_confidence=True)
    assert "WARNING" in prompt
    assert "not confident" in prompt


# --- History block ---


def test_build_history_block():
    history = [
        Message(role=MessageRole.USER, content="What is X?"),
        Message(role=MessageRole.ASSISTANT, content="X is a product."),
    ]
    block = build_history_block(history)
    assert "Previous conversation:" in block
    assert "User: What is X?" in block
    assert "Assistant: X is a product." in block


def test_build_history_block_empty():
    assert build_history_block([]) == ""


# --- Query rewriting ---


def test_rewrite_query_no_history():
    mock_llm = MagicMock()
    result = rewrite_query(mock_llm, [], "How do I install it?")
    assert result == "How do I install it?"
    mock_llm.generate_raw.assert_not_called()


def test_rewrite_query_with_history():
    mock_llm = MagicMock()
    mock_llm.generate_raw.return_value = "  How do I install product X?  "
    history = [
        Message(role=MessageRole.USER, content="What is product X?"),
        Message(role=MessageRole.ASSISTANT, content="Product X is a tool."),
    ]
    result = rewrite_query(mock_llm, history, "How do I install it?")
    assert result == "How do I install product X?"
    mock_llm.generate_raw.assert_called_once()
    call_arg = mock_llm.generate_raw.call_args[0][0]
    assert "product X" in call_arg
    assert "How do I install it?" in call_arg


# --- Confidence check ---


def test_check_confidence_above_threshold():
    with patch("openai.OpenAI"), patch("openai.AsyncOpenAI"):
        from rag.config import Settings
        from rag.generator import Generator

        gen = Generator(Settings(openai_api_key="test", llm_provider="openai"))
        chunks = [_make_chunk("c1", "text", score=0.8)]
        assert gen.check_confidence(chunks, threshold=0.3) is False


def test_check_confidence_below_threshold():
    with patch("openai.OpenAI"), patch("openai.AsyncOpenAI"):
        from rag.config import Settings
        from rag.generator import Generator

        gen = Generator(Settings(openai_api_key="test", llm_provider="openai"))
        chunks = [_make_chunk("c1", "text", score=0.1)]
        assert gen.check_confidence(chunks, threshold=0.3) is True


def test_check_confidence_no_chunks():
    with patch("openai.OpenAI"), patch("openai.AsyncOpenAI"):
        from rag.config import Settings
        from rag.generator import Generator

        gen = Generator(Settings(openai_api_key="test", llm_provider="openai"))
        assert gen.check_confidence([], threshold=0.3) is True


# --- LLM generation (mocked) ---


def test_openai_generate():
    mock_response = MagicMock()
    mock_response.choices = [MagicMock(message=MagicMock(content="The answer is 42."))]

    with patch("openai.OpenAI") as MockClient, \
         patch("openai.AsyncOpenAI"):
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        MockClient.return_value = mock_client

        from rag.config import Settings
        from rag.generator import Generator

        cfg = Settings(openai_api_key="test-key", llm_provider="openai")
        gen = Generator(cfg)
        answer, citations = gen.generate("What is the answer?", [_make_chunk("c1", "context")])

    assert answer == "The answer is 42."
    assert len(citations) == 1
    mock_client.chat.completions.create.assert_called_once()


def test_anthropic_generate():
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text="Anthropic answer.")]

    with patch("anthropic.Anthropic") as MockAnthropic, \
         patch("anthropic.AsyncAnthropic"):
        mock_client = MagicMock()
        mock_client.messages.create.return_value = mock_response
        MockAnthropic.return_value = mock_client

        from rag.config import Settings
        from rag.generator import Generator

        cfg = Settings(anthropic_api_key="test-key", llm_provider="anthropic")
        gen = Generator(cfg)
        answer, citations = gen.generate("question", [_make_chunk("c1", "context")])

    assert answer == "Anthropic answer."
    mock_client.messages.create.assert_called_once()


def test_generator_provider_switch():
    with patch("openai.OpenAI"), patch("openai.AsyncOpenAI"):
        from rag.config import Settings
        from rag.generator import Generator, OpenAILLM

        cfg = Settings(openai_api_key="test", llm_provider="openai")
        gen = Generator(cfg)
        assert isinstance(gen.llm, OpenAILLM)
