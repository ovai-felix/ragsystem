"""ElevenLabs Conversational AI phone service — agent management & outbound calls."""

import hashlib
import hmac
import logging

import httpx

from rag.voice.provider import VoiceProviderError

logger = logging.getLogger(__name__)


class PhoneService:
    """Client for ElevenLabs Conversational AI (phone calls)."""

    def __init__(self, api_key: str, base_url: str = "https://api.elevenlabs.io/v1/convai"):
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            headers={
                "xi-api-key": api_key,
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )

    async def create_agent(
        self,
        system_prompt: str,
        voice_id: str,
        webhook_url: str,
    ) -> str:
        """Create a Conversational AI agent with a webhook tool for RAG queries.

        Returns the agent_id.
        """
        payload = {
            "conversation_config": {
                "agent": {
                    "prompt": {
                        "prompt": system_prompt,
                    },
                    "first_message": "Hello, I'm your RAG assistant. How can I help you?",
                    "language": "en",
                },
                "tts": {
                    "voice_id": voice_id,
                },
            },
            "platform_settings": {
                "tools": [
                    {
                        "type": "webhook",
                        "name": "rag_query",
                        "description": "Query the RAG knowledge base for information",
                        "api_schema": {
                            "url": webhook_url,
                            "method": "POST",
                            "headers": {"Content-Type": "application/json"},
                            "request_body": {
                                "query": "{{query}}",
                            },
                        },
                    }
                ],
            },
        }

        resp = await self._client.post("/agents/create", json=payload)
        if resp.status_code != 200:
            raise VoiceProviderError(
                f"Failed to create agent: {resp.status_code} {resp.text}",
                provider="elevenlabs_phone",
            )

        data = resp.json()
        agent_id = data.get("agent_id", "")
        logger.info("Created ElevenLabs phone agent: %s", agent_id)
        return agent_id

    async def get_agent(self, agent_id: str) -> dict:
        """Get agent configuration."""
        resp = await self._client.get(f"/agents/{agent_id}")
        if resp.status_code != 200:
            raise VoiceProviderError(
                f"Failed to get agent: {resp.status_code} {resp.text}",
                provider="elevenlabs_phone",
            )
        return resp.json()

    async def initiate_call(
        self,
        agent_id: str,
        phone_number_id: str,
        to_number: str,
    ) -> dict:
        """Initiate an outbound call.

        Returns dict with conversation_id and success status.
        """
        payload = {
            "agent_id": agent_id,
            "agent_phone_number_id": phone_number_id,
            "to_number": to_number,
        }

        resp = await self._client.post("/twilio/outbound-call", json=payload)
        if resp.status_code != 200:
            raise VoiceProviderError(
                f"Failed to initiate call: {resp.status_code} {resp.text}",
                provider="elevenlabs_phone",
            )

        data = resp.json()
        if not data.get("success", False):
            raise VoiceProviderError(
                f"Call failed: {data.get('message', 'Unknown error')}",
                provider="elevenlabs_phone",
            )
        return {
            "conversation_id": data.get("conversation_id", ""),
            "success": True,
        }

    async def get_conversation(self, conversation_id: str) -> dict:
        """Get conversation status and transcript.

        Returns dict with status, transcript, duration, etc.
        """
        resp = await self._client.get(f"/conversations/{conversation_id}")
        if resp.status_code != 200:
            raise VoiceProviderError(
                f"Failed to get conversation: {resp.status_code} {resp.text}",
                provider="elevenlabs_phone",
            )

        data = resp.json()
        status = data.get("status", "unknown")
        transcript = data.get("transcript", [])
        duration = data.get("metadata", {}).get("call_duration_secs", 0.0)

        return {
            "status": status,
            "transcript": transcript,
            "duration_seconds": duration,
            "raw": data,
        }

    @staticmethod
    def validate_webhook(headers: dict, body: bytes, secret: str) -> bool:
        """Validate HMAC signature from ElevenLabs webhook."""
        signature = headers.get("x-elevenlabs-signature", "")
        if not signature or not secret:
            return False

        expected = hmac.new(
            secret.encode(),
            body,
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(signature, expected)

    async def close(self) -> None:
        """Close the httpx client."""
        await self._client.aclose()
