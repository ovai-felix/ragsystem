#!/usr/bin/env python3
"""Create ElevenLabs Conversational AI phone agents for all new verticals.

Usage:
    python scripts/create_phone_agents.py [--webhook-base URL]

Defaults webhook base to http://localhost:8002 (Docker API).
Outputs the updated ELEVENLABS_PHONE_AGENT_IDS JSON for .env.
"""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from rag.voice.phone import PhoneService  # noqa: E402
from rag.agents.verticals import VERTICALS  # noqa: E402

# Voice assignments per the plan
VOICE_MAP = {
    "collections":    ("cjVigY5qzO86Huf0OWal", "Adam"),        # deep, authoritative
    "insurance":      ("XrExE9yKIg1WjnnlVkGX", "Matilda"),     # warm, nurturing
    "legal":          ("onwK4e9ZLuTAKqWW03F9", "Daniel"),       # strong British, professional
    "hospitality":    ("EXAVITQu4vr4xnSDxMaL", "Sarah"),       # confident, warm
    "b2bsales":       ("29vD33N1CtxCmqQRPOHJ", "Drew"),        # steady, confident
    "fieldservices":  ("iP95p4xoKVk53GoZ742B", "Chris"),        # natural, down-to-earth
    "ecommerce":      ("Xb7hH8MSUJpSbSDYk0k2", "Alice"),       # clear, engaging
    "government":     ("21m00Tcm4TlvDq8ikWAM", "Rachel"),       # calm, clear
}


def build_system_prompt(v) -> str:
    """Build a phone agent system prompt from vertical config."""
    return (
        f"You are a phone assistant for {v.org_name}, specializing in {v.domain}.\n\n"
        f"TONE: {v.tone}\n"
        f"KEY TERMINOLOGY: {v.terminology}\n\n"
        f"SAFETY: {v.safety_note}\n\n"
        f"INSTRUCTIONS:\n"
        f"- Greet the caller warmly and identify yourself as the {v.display_name} assistant.\n"
        f"- Listen carefully to the caller's question or concern.\n"
        f"- Use the rag_query tool to search the knowledge base for relevant information.\n"
        f"- Provide clear, accurate answers based on the retrieved information.\n"
        f"- If you cannot find an answer, offer to take a message or transfer to a live agent.\n"
        f"- Always be professional and stay within your domain of {v.domain}.\n"
        f"- Never make up information. Only relay what you find in the knowledge base.\n"
    )


def build_first_message(v) -> str:
    """Build a vertical-specific greeting."""
    greetings = {
        "collections": f"Hello, this is the {v.org_name} payment assistance line. How can I help you today?",
        "insurance": f"Hello, thank you for calling {v.org_name}. I'm here to help with your policy or claim. How can I assist you?",
        "legal": f"Hello, thank you for calling {v.org_name}. How may I assist you with your legal inquiry today?",
        "hospitality": f"Welcome to {v.org_name}! I'd be happy to help with reservations, amenities, or any questions. How can I assist you?",
        "b2bsales": f"Hi there! Thanks for reaching out to {v.org_name}. I'd love to learn about your needs. How can I help?",
        "fieldservices": f"Hello, you've reached {v.org_name}. Whether it's HVAC, plumbing, or electrical, I'm here to help. What do you need?",
        "ecommerce": f"Hi! Welcome to {v.org_name} customer support. How can I help you with your order or shopping today?",
        "government": f"Hello, thank you for calling {v.org_name}. I can help with benefits, permits, or utility services. How may I assist you?",
    }
    return greetings.get(v.vertical_id, f"Hello, thank you for calling {v.display_name}. How can I help you?")


async def main():
    parser = argparse.ArgumentParser(description="Create ElevenLabs phone agents for new verticals")
    parser.add_argument("--webhook-base", default="http://localhost:8002",
                        help="Base URL for the API (default: http://localhost:8002)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print config without creating agents")
    args = parser.parse_args()

    api_key = os.environ.get("ELEVENLABS_API_KEY", "")
    if not api_key and not args.dry_run:
        print("ERROR: ELEVENLABS_API_KEY not set. Export it or use --dry-run.")
        sys.exit(1)

    # Load existing agent map
    existing_json = os.environ.get("ELEVENLABS_PHONE_AGENT_IDS", "{}")
    try:
        agent_map = json.loads(existing_json)
    except json.JSONDecodeError:
        agent_map = {}

    new_verticals = [vid for vid in VOICE_MAP if vid not in agent_map]
    if not new_verticals:
        print("All verticals already have agents configured.")
        print(f"ELEVENLABS_PHONE_AGENT_IDS={json.dumps(agent_map)}")
        return

    print(f"Creating agents for {len(new_verticals)} new verticals: {new_verticals}")

    if args.dry_run:
        for vid in new_verticals:
            v = VERTICALS[vid]
            voice_id, voice_name = VOICE_MAP[vid]
            webhook = f"{args.webhook_base}/voice/query-webhook/{vid}"
            print(f"\n--- {v.display_name} ---")
            print(f"  Voice: {voice_name} ({voice_id})")
            print(f"  Webhook: {webhook}")
            print(f"  Prompt preview: {build_system_prompt(v)[:120]}...")
            print(f"  First message: {build_first_message(v)}")
        print("\n(Dry run — no agents created)")
        return

    ps = PhoneService(api_key=api_key)
    try:
        for vid in new_verticals:
            v = VERTICALS[vid]
            voice_id, voice_name = VOICE_MAP[vid]
            webhook = f"{args.webhook_base}/voice/query-webhook/{vid}"
            system_prompt = build_system_prompt(v)
            first_message = build_first_message(v)

            print(f"Creating agent for {v.display_name} (voice={voice_name})...", end=" ", flush=True)

            # Patch first_message into the create_agent payload
            payload = {
                "conversation_config": {
                    "agent": {
                        "prompt": {"prompt": system_prompt},
                        "first_message": first_message,
                        "language": "en",
                    },
                    "tts": {"voice_id": voice_id},
                },
                "platform_settings": {
                    "tools": [
                        {
                            "type": "webhook",
                            "name": "rag_query",
                            "description": "Query the RAG knowledge base for information",
                            "api_schema": {
                                "url": webhook,
                                "method": "POST",
                                "headers": {"Content-Type": "application/json"},
                                "request_body": {"query": "{{query}}"},
                            },
                        }
                    ],
                },
            }

            resp = await ps._client.post("/agents/create", json=payload)
            if resp.status_code != 200:
                print(f"FAILED ({resp.status_code}: {resp.text[:200]})")
                continue

            agent_id = resp.json().get("agent_id", "")
            agent_map[vid] = agent_id
            print(f"OK -> {agent_id}")

    finally:
        await ps.close()

    # Output the final JSON map
    result = json.dumps(agent_map)
    print(f"\n{'='*60}")
    print(f"Update your .env with:")
    print(f"ELEVENLABS_PHONE_AGENT_IDS={result}")
    print(f"{'='*60}")


if __name__ == "__main__":
    asyncio.run(main())
