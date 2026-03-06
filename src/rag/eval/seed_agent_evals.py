"""Seed data for agent-specific evaluation sets and golden answers.

Covers the RAG system's agent use cases:
- query_resolution: RAG retrieve + answer synthesis
- transfer_chain: multi-step knowledge transfer across collections
- outbound_campaign: CRM lookup + phone/voice tool chains
- document_intake: scheduler + qualification tools
- multi-turn: context retention across conversation turns
"""

# Eval set definitions for agent scenarios
AGENT_EVAL_SETS = [
    {
        "name": "Agent - Query Resolution",
        "description": "Single-turn agent queries requiring RAG retrieval and synthesis",
    },
    {
        "name": "Agent - Transfer Chain",
        "description": "Multi-step tool chains that retrieve from multiple collections",
    },
    {
        "name": "Agent - Outbound Campaign",
        "description": "CRM + phone tool chains for outbound campaign orchestration",
    },
    {
        "name": "Agent - Document Intake",
        "description": "Scheduler and qualification tool chains for intake workflows",
    },
    {
        "name": "Agent - Multi-Turn",
        "description": "Multi-turn conversations testing context retention and trajectory quality",
    },
    {
        "name": "Agent - Trajectory Quality",
        "description": "Focused evaluation of tool call ordering and data flow",
    },
]


# Golden answers for each eval set
AGENT_GOLDEN_ANSWERS = {
    "Agent - Query Resolution": [
        {
            "query": "What are the refund policies for enterprise customers?",
            "expected_output": "Enterprise customers are eligible for full refunds within 30 days of purchase.",
            "difficulty": "easy",
            "category": "query_resolution",
            "metadata": {
                "expected_tools": [
                    {"name": "rag_retrieve", "args": {"query": "refund policies enterprise customers"}},
                ],
            },
        },
        {
            "query": "Find documentation about API rate limits and summarize the key thresholds",
            "expected_output": "API rate limits are set at 1000 requests per minute for standard tier and 10000 for enterprise.",
            "difficulty": "medium",
            "category": "query_resolution",
            "metadata": {
                "expected_tools": [
                    {"name": "rag_query", "args": {"query": "API rate limits thresholds"}},
                ],
            },
        },
        {
            "query": "What are the SLA terms for our premium support tier?",
            "expected_output": "Premium support SLA guarantees 4-hour response time and 99.9% uptime.",
            "difficulty": "easy",
            "category": "query_resolution",
            "metadata": {
                "expected_tools": [
                    {"name": "rag_retrieve", "args": {"query": "SLA terms premium support"}},
                ],
            },
        },
        {
            "query": "Search for information about data retention policies and explain the compliance requirements",
            "expected_output": "Data retention follows GDPR requirements with 90-day default retention and user-configurable periods.",
            "difficulty": "hard",
            "category": "query_resolution",
            "metadata": {
                "expected_tools": [
                    {"name": "rag_query", "args": {"query": "data retention policies compliance requirements"}},
                ],
            },
        },
    ],
    "Agent - Transfer Chain": [
        {
            "query": "Find the healthcare compliance docs and cross-reference with our legal guidelines",
            "expected_output": "Healthcare compliance requires HIPAA certification. Legal guidelines mandate annual audits.",
            "difficulty": "hard",
            "category": "transfer_chain",
            "metadata": {
                "expected_tools": [
                    {"name": "collection_query", "args": {"query": "healthcare compliance", "doc_type": "healthcare"}},
                    {"name": "collection_query", "args": {"query": "legal guidelines compliance", "doc_type": "legal"}},
                ],
            },
        },
        {
            "query": "Look up property listings in the downtown area and check government zoning regulations",
            "expected_output": "Downtown properties range from $500K-$2M. Zoning allows mixed commercial-residential use.",
            "difficulty": "hard",
            "category": "transfer_chain",
            "metadata": {
                "expected_tools": [
                    {"name": "rag_retrieve", "args": {"query": "property listings downtown"}},
                    {"name": "collection_query", "args": {"query": "zoning regulations downtown", "doc_type": "government"}},
                ],
            },
        },
        {
            "query": "Find education program details and check available enrollment slots",
            "expected_output": "The certificate program has 30 seats remaining for the spring cohort.",
            "difficulty": "medium",
            "category": "transfer_chain",
            "metadata": {
                "expected_tools": [
                    {"name": "collection_query", "args": {"query": "education program details", "doc_type": "education"}},
                    {"name": "rag_retrieve", "args": {"query": "enrollment slots availability"}},
                ],
            },
        },
    ],
    "Agent - Outbound Campaign": [
        {
            "query": "Look up contact John Smith and prepare a call about the renewal offer",
            "expected_output": "Found John Smith (john@example.com). Ready to initiate call about contract renewal.",
            "difficulty": "medium",
            "category": "outbound_campaign",
            "metadata": {
                "expected_tools": [
                    {"name": "crm_read", "args": {"action": "search_contacts", "query": "John Smith"}},
                    {"name": "rag_retrieve", "args": {"query": "renewal offer details"}},
                ],
            },
        },
        {
            "query": "Search for all contacts tagged 'enterprise' and get their interaction history",
            "expected_output": "Found 5 enterprise contacts. Most recent interactions include renewal discussions.",
            "difficulty": "hard",
            "category": "outbound_campaign",
            "metadata": {
                "expected_tools": [
                    {"name": "crm_read", "args": {"action": "search_contacts", "query": "enterprise"}},
                    {"name": "crm_read", "args": {"action": "get_interactions"}},
                ],
            },
        },
    ],
    "Agent - Document Intake": [
        {
            "query": "Check available appointment slots for next week and list the morning options",
            "expected_output": "Available morning slots: Monday 9AM, Tuesday 10AM, Wednesday 9AM.",
            "difficulty": "easy",
            "category": "document_intake",
            "metadata": {
                "expected_tools": [
                    {"name": "schedule_check", "args": {"action": "list_slots"}},
                ],
            },
        },
        {
            "query": "Start an intake session for housing benefits and book the earliest slot",
            "expected_output": "Intake session started for housing benefits. Booked Monday 9AM slot.",
            "difficulty": "hard",
            "category": "document_intake",
            "metadata": {
                "expected_tools": [
                    {"name": "schedule_check", "args": {"action": "list_slots"}},
                    {"name": "schedule_create", "args": {}},
                ],
            },
        },
    ],
    "Agent - Multi-Turn": [
        {
            "query": "Search for healthcare compliance documentation",
            "expected_output": "Based on the HIPAA guidelines found, annual compliance training is mandatory for all staff.",
            "difficulty": "hard",
            "category": "multi_turn",
            "metadata": {
                "multi_turn": True,
                "scenario_name": "healthcare-research-and-compare",
                "turns": [
                    {
                        "query": "Search for healthcare compliance documentation",
                        "expected_tools": ["rag_retrieve"],
                    },
                    {
                        "query": "Now cross-reference that with our legal requirements",
                        "expected_tools": ["collection_query"],
                    },
                    {
                        "query": "Summarize the gaps between what we found",
                        "expected_tools": [],
                        "expected_output": "Based on the HIPAA guidelines found, annual compliance training is mandatory for all staff.",
                    },
                ],
                "expected_tools": [
                    {"name": "rag_retrieve"},
                    {"name": "collection_query"},
                ],
            },
        },
        {
            "query": "Find all contacts in the CRM tagged with 'renewal'",
            "expected_output": "Call completed with John Smith. Summary logged to CRM.",
            "difficulty": "hard",
            "category": "multi_turn",
            "metadata": {
                "multi_turn": True,
                "scenario_name": "crm-lookup-and-call",
                "turns": [
                    {
                        "query": "Find all contacts in the CRM tagged with 'renewal'",
                        "expected_tools": ["crm_read"],
                    },
                    {
                        "query": "Call the first contact about their renewal",
                        "expected_tools": ["phone_call"],
                    },
                    {
                        "query": "Log the call outcome and schedule a follow-up",
                        "expected_tools": ["crm_write"],
                        "expected_output": "Call completed with John Smith. Summary logged to CRM.",
                    },
                ],
                "expected_tools": [
                    {"name": "crm_read"},
                    {"name": "phone_call"},
                    {"name": "crm_write"},
                ],
            },
        },
        {
            "query": "What properties are available in the northwest district?",
            "expected_output": "Found 3 properties in northwest. Zoning allows residential. All within budget range.",
            "difficulty": "medium",
            "category": "multi_turn",
            "metadata": {
                "multi_turn": True,
                "scenario_name": "property-search-with-context",
                "turns": [
                    {
                        "query": "What properties are available in the northwest district?",
                        "expected_tools": ["rag_retrieve"],
                    },
                    {
                        "query": "Check zoning for those properties",
                        "expected_tools": ["collection_query"],
                    },
                ],
                "expected_tools": [
                    {"name": "rag_retrieve"},
                    {"name": "collection_query"},
                ],
            },
        },
        {
            "query": "Look up the education programs we offer",
            "expected_output": "3 certificate programs available. Spring cohort starts March 15. Morning slot booked.",
            "difficulty": "hard",
            "category": "multi_turn",
            "metadata": {
                "multi_turn": True,
                "scenario_name": "education-intake-flow",
                "turns": [
                    {
                        "query": "Look up the education programs we offer",
                        "expected_tools": ["rag_retrieve"],
                    },
                    {
                        "query": "Which ones have available enrollment?",
                        "expected_tools": ["collection_query"],
                    },
                    {
                        "query": "Book me into the earliest available slot for the certificate program",
                        "expected_tools": ["schedule_check", "schedule_create"],
                        "expected_output": "3 certificate programs available. Spring cohort starts March 15. Morning slot booked.",
                    },
                ],
                "expected_tools": [
                    {"name": "rag_retrieve"},
                    {"name": "collection_query"},
                    {"name": "schedule_check"},
                    {"name": "schedule_create"},
                ],
            },
        },
    ],
    "Agent - Trajectory Quality": [
        {
            "query": "First retrieve our refund policy, then search for the customer's account, and finally draft a refund response",
            "expected_output": "Based on the refund policy, the customer qualifies for a full refund. Response drafted.",
            "difficulty": "hard",
            "category": "trajectory",
            "metadata": {
                "expected_tools": [
                    {"name": "rag_retrieve", "args": {"query": "refund policy"}},
                    {"name": "crm_read", "args": {"action": "search_contacts"}},
                    {"name": "rag_query", "args": {"query": "draft refund response"}},
                ],
            },
        },
        {
            "query": "Look up our hospitality partners in the area and find any special rates we can offer",
            "expected_output": "Found 3 hospitality partners with corporate rates ranging from $120-$180/night.",
            "difficulty": "medium",
            "category": "trajectory",
            "metadata": {
                "expected_tools": [
                    {"name": "rag_retrieve", "args": {"query": "hospitality partners"}},
                    {"name": "collection_query", "args": {"doc_type": "hospitality"}},
                ],
            },
        },
        {
            "query": "Search collections debt documentation and then find the debtor's contact information",
            "expected_output": "Debt documentation found. Debtor contact: Jane Doe, outstanding balance $5,200.",
            "difficulty": "hard",
            "category": "trajectory",
            "metadata": {
                "expected_tools": [
                    {"name": "collection_query", "args": {"doc_type": "collections"}},
                    {"name": "crm_read", "args": {"action": "search_contacts"}},
                ],
            },
        },
    ],
}


# Suite definitions grouping agent eval sets
AGENT_SUITES = [
    {
        "name": "Agent - Core",
        "description": "Core agent evaluation suite covering single-turn tool accuracy and trajectory quality",
        "threshold": 0.65,
        "eval_set_names": [
            "Agent - Query Resolution",
            "Agent - Transfer Chain",
            "Agent - Trajectory Quality",
        ],
    },
    {
        "name": "Agent - Full",
        "description": "Complete agent evaluation covering all use cases including multi-turn",
        "threshold": 0.60,
        "eval_set_names": [
            "Agent - Query Resolution",
            "Agent - Transfer Chain",
            "Agent - Outbound Campaign",
            "Agent - Document Intake",
            "Agent - Multi-Turn",
            "Agent - Trajectory Quality",
        ],
    },
]
