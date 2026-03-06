"""LLM-as-Judge service supporting OpenAI, Anthropic, and Gemini."""

import json
import logging

logger = logging.getLogger(__name__)


class JudgeLLM:
    """Thin wrapper that exposes `generate_raw(prompt) -> str` for any judge provider."""

    def __init__(self, provider: str = "openai", model: str = "gpt-4o"):
        self.provider = provider
        self.model = model
        self._client = None

    def _get_client(self):
        if self._client is not None:
            return self._client

        if self.provider == "openai":
            from openai import OpenAI
            from rag.config import settings
            self._client = OpenAI(api_key=settings.openai_api_key)
        elif self.provider == "anthropic":
            import anthropic
            from rag.config import settings
            self._client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        elif self.provider == "gemini":
            from google import genai
            from rag.config import settings
            self._client = genai.Client(api_key=settings.gemini_api_key)
        else:
            raise ValueError(f"Unknown judge provider: {self.provider}")
        return self._client

    def generate_raw(self, prompt: str) -> str:
        client = self._get_client()

        if self.provider == "openai":
            resp = client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=256,
            )
            return resp.choices[0].message.content

        elif self.provider == "anthropic":
            resp = client.messages.create(
                model=self.model,
                max_tokens=256,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
            )
            return resp.content[0].text

        elif self.provider == "gemini":
            resp = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config={"temperature": 0.0, "max_output_tokens": 256},
            )
            return resp.text

        raise ValueError(f"Unknown judge provider: {self.provider}")


def create_judge(provider: str = "openai", model: str = "gpt-4o") -> JudgeLLM:
    return JudgeLLM(provider=provider, model=model)
